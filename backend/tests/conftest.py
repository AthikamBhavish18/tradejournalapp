import datetime as dt
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.db import Base, get_db
from app.main import app
from app.models.instrument import Instrument

FUTURES_ROLL = dt.time(18, 0)
FOREX_ROLL = dt.time(17, 0)

# Mirrors migrations/versions/df8b520ef5d7_seed_instruments.py — duplicated here
# rather than imported, since the migrations directory isn't set up as an
# importable package (it's driven by the alembic CLI, not application code).
SEED_INSTRUMENTS = [
    dict(root_symbol="GC", name="Gold Futures", kind="futures", exchange="COMEX", currency="USD",
         point_value=Decimal(100), tick_size=Decimal("0.10"), qty_unit="contract",
         session_tz="America/New_York", day_roll_time=FUTURES_ROLL, correlation_group="GOLD"),
    dict(root_symbol="MGC", name="Micro Gold Futures", kind="futures", exchange="COMEX", currency="USD",
         point_value=Decimal(10), tick_size=Decimal("0.10"), qty_unit="contract",
         session_tz="America/New_York", day_roll_time=FUTURES_ROLL, correlation_group="GOLD"),
    dict(root_symbol="NQ", name="E-mini Nasdaq-100 Futures", kind="futures", exchange="CME", currency="USD",
         point_value=Decimal(20), tick_size=Decimal("0.25"), qty_unit="contract",
         session_tz="America/New_York", day_roll_time=FUTURES_ROLL, correlation_group="NASDAQ100"),
    dict(root_symbol="MNQ", name="Micro E-mini Nasdaq-100 Futures", kind="futures", exchange="CME", currency="USD",
         point_value=Decimal(2), tick_size=Decimal("0.25"), qty_unit="contract",
         session_tz="America/New_York", day_roll_time=FUTURES_ROLL, correlation_group="NASDAQ100"),
    dict(root_symbol="EURUSD", name="Euro / U.S. Dollar", kind="forex", exchange="OTC", currency="USD",
         point_value=Decimal(100_000), tick_size=Decimal("0.00001"), qty_unit="lot",
         session_tz="America/New_York", day_roll_time=FOREX_ROLL, correlation_group=None),
    dict(root_symbol="USDJPY", name="U.S. Dollar / Japanese Yen", kind="forex", exchange="OTC", currency="JPY",
         point_value=Decimal(100_000), tick_size=Decimal("0.001"), qty_unit="lot",
         session_tz="America/New_York", day_roll_time=FOREX_ROLL, correlation_group=None),
]


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def _enable_fk_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    # expire_on_commit=False: SQLite's DateTime(timezone=True) doesn't truly
    # round-trip tzinfo the way Postgres's timestamptz does (PRD §2.6 targets
    # Postgres in production). Without this, a post-commit reload of an
    # already-loaded row would silently drop tzinfo from executed_at and trip
    # grouping.py's naive-datetime guard — a test-fixture limitation, not an
    # application bug.
    testing_session_local = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, future=True, expire_on_commit=False
    )
    session = testing_session_local()
    for row in SEED_INSTRUMENTS:
        session.add(Instrument(**row))
    session.commit()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def instrument_id(db_session, root_symbol: str) -> int:
    inst = db_session.query(Instrument).filter_by(root_symbol=root_symbol).one()
    return inst.id
