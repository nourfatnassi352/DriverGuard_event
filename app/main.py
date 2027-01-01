import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import (Column, DateTime, Float, Integer, MetaData, String, Table,
                        UniqueConstraint, create_engine, select, text)
from sqlalchemy.dialects import postgresql, sqlite

from app.observability import EVENTS, setup_observability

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
    with engine.begin() as conn:  # the lock makes the replicas create the table one after the other
        if engine.dialect.name == "postgresql":
            conn.execute(text("SELECT pg_advisory_xact_lock(4217)"))
        metadata.create_all(conn)
    yield


app = FastAPI(title="DriverGuard Events API", lifespan=lifespan)
setup_observability(app)
TEXT = r"^[\w.-]+$"  # letters, digits, "_", "." and "-" only


class Event(BaseModel):
    driver_id: str = Field(max_length=64, pattern=TEXT)
    local_id: int = Field(ge=0, le=2_147_483_647)
    ts: datetime
    state: str = Field(max_length=32, pattern=TEXT)
    level_from: int = Field(ge=0, le=4)
    level_to: int = Field(ge=0, le=4)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class Batch(BaseModel):
    events: list[Event] = Field(min_length=1, max_length=500)


# --- issue 4 : authentication (defined before the routes that use it) ---
def require_key(x_api_key: str | None = Header(default=None)) -> None:
    expected = os.getenv("API_KEY", "")  # fail closed if the variable is missing
    if not expected or not x_api_key or not secrets.compare_digest(x_api_key.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="invalid or missing API key")


# --- issue 2 : POST /events ---
@app.post("/events", dependencies=[Depends(require_key)])
def post_events(batch: Batch):
    insert = (postgresql if engine.dialect.name == "postgresql" else sqlite).insert
    inserted = 0
    with engine.begin() as conn:
        for e in batch.events:
            stmt = insert(events).values(**e.model_dump()).on_conflict_do_nothing(
                index_elements=["driver_id", "local_id"]).returning(events.c.id)
            if conn.execute(stmt).first():  # a row comes back only if it was really inserted
                inserted += 1
    duplicates = len(batch.events) - inserted
    EVENTS.labels("inserted").inc(inserted)
    EVENTS.labels("duplicate").inc(duplicates)
    return {"received": len(batch.events), "inserted": inserted, "duplicates": duplicates}


# --- issue 3 : GET /events ---
@app.get("/events", dependencies=[Depends(require_key)])
def list_events(limit: int = Query(50, ge=1, le=500), driver_id: str | None = Query(None, pattern=TEXT)):
    query = select(events).order_by(events.c.ts.desc(), events.c.id.desc()).limit(limit)
    if driver_id:
        query = query.where(events.c.driver_id == driver_id)
    with engine.connect() as conn:
        return [dict(row._mapping) for row in conn.execute(query)]


# --- issue 4 : GET /health (public) ---
@app.get("/health")
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail="database unavailable")
    return {"status": "ok"}