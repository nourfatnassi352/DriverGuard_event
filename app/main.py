import os
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI
from pydantic import BaseModel, Field
from sqlalchemy import (Column, DateTime, Float, Integer, MetaData, String, Table,
                        UniqueConstraint, create_engine)
from sqlalchemy.dialects import postgresql, sqlite

engine = create_engine(os.getenv("DATABASE_URL", "sqlite:///./events.db"), pool_pre_ping=True)
metadata = MetaData()
events = Table(
    "events", metadata,
    Column("id", Integer, primary_key=True),
    Column("driver_id", String(64), nullable=False, index=True),
    Column("local_id", Integer, nullable=False),
    Column("ts", DateTime(timezone=True), nullable=False),
    Column("state", String(32), nullable=False),
    Column("level_from", Integer, nullable=False), Column("level_to", Integer, nullable=False),
    Column("lat", Float, nullable=False), Column("lon", Float, nullable=False),
    UniqueConstraint("driver_id", "local_id", name="uq_driver_local"),
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    metadata.create_all(engine)   # creates the table if it does not exist
    yield


app = FastAPI(title="DriverGuard Events API", lifespan=lifespan)


class Event(BaseModel):
    driver_id: str = Field(min_length=1, max_length=64)
    local_id: int = Field(ge=0)
    ts: datetime
    state: str = Field(min_length=1, max_length=32)
    level_from: int = Field(ge=0, le=4)
    level_to: int = Field(ge=0, le=4)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class Batch(BaseModel):
    events: list[Event] = Field(min_length=1, max_length=500)


@app.post("/events")
def post_events(batch: Batch):
    insert = (postgresql if engine.dialect.name == "postgresql" else sqlite).insert
    inserted = 0
    with engine.begin() as conn:
        for e in batch.events:
            stmt = insert(events).values(**e.model_dump()).on_conflict_do_nothing(
                index_elements=["driver_id", "local_id"]).returning(events.c.id)
            if conn.execute(stmt).first():  # a row comes back only if it was really inserted
                inserted += 1
    return {"received": len(batch.events), "inserted": inserted, "duplicates": len(batch.events) - inserted}