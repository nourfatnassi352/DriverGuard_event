import os
import tempfile

# Must be set BEFORE importing the app (the engine is created at import time).
DB_FILE = os.path.join(tempfile.mkdtemp(), "test_events.db")
# TEST_DATABASE_URL lets the CI run the same tests on PostgreSQL (use an empty test database: it is wiped).
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{DB_FILE}"
os.environ["API_KEY"] = "test-key"
os.environ["TRACING"] = "off"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app, engine, events  # noqa: E402


@pytest.fixture()
def client():
    with TestClient(app) as c:  # the context manager runs the lifespan (table creation)
        with engine.begin() as conn:
            conn.execute(events.delete())  # clean table before each test
        yield c


@pytest.fixture()
def headers():
    return {"X-API-Key": "test-key"}