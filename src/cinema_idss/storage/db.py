"""
SQLite-backed storage for decision log and rule change history.

Uses SQLAlchemy Core (no ORM) to stay lightweight.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import (
    Column, DateTime, Float, Integer, MetaData, String, Table, Text, create_engine, event
)
from sqlalchemy.engine import Engine

_DB_PATH = Path(__file__).parent.parent.parent.parent / "data" / "cinema_idss.db"
_engine: Engine | None = None
_metadata = MetaData()

decision_log = Table(
    "decision_log",
    _metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("created_at", DateTime, default=datetime.utcnow),
    Column("showtime_id", String(100)),
    Column("film_title", String(200)),
    Column("hall_id", String(50)),
    Column("slot", String(10)),
    Column("date", String(20)),
    Column("action", String(20)),       # approved | overridden | pending
    Column("recommended_price", Float),
    Column("final_price", Float),
    Column("override_reason", Text, nullable=True),
    Column("expected_tickets", Float),
    Column("expected_occupancy", Float),
    Column("expected_revenue", Float),
    Column("user_id", String(100), nullable=True),
)

rule_history = Table(
    "rule_history",
    _metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("changed_at", DateTime, default=datetime.utcnow),
    Column("rule_key", String(200)),
    Column("old_value", Text),
    Column("new_value", Text),
    Column("changed_by", String(100), nullable=True),
    Column("reason", Text, nullable=True),
)


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(f"sqlite:///{_DB_PATH}", future=True)
        # Enable WAL mode for concurrent reads
        @event.listens_for(_engine, "connect")
        def set_wal(conn, _):
            conn.execute("PRAGMA journal_mode=WAL")
        _metadata.create_all(_engine)
    return _engine


def log_decision(
    showtime_id: str,
    film_title: str,
    hall_id: str,
    slot: str,
    date: str,
    action: str,
    recommended_price: float,
    final_price: float,
    expected_tickets: float,
    expected_occupancy: float,
    expected_revenue: float,
    override_reason: str | None = None,
    user_id: str | None = None,
) -> int:
    """Insert a decision log entry and return its id."""
    with get_engine().begin() as conn:
        result = conn.execute(
            decision_log.insert().values(
                created_at=datetime.utcnow(),
                showtime_id=showtime_id,
                film_title=film_title,
                hall_id=hall_id,
                slot=slot,
                date=date,
                action=action,
                recommended_price=recommended_price,
                final_price=final_price,
                expected_tickets=expected_tickets,
                expected_occupancy=expected_occupancy,
                expected_revenue=expected_revenue,
                override_reason=override_reason,
                user_id=user_id,
            )
        )
        return int(result.inserted_primary_key[0])


def log_rule_change(
    rule_key: str,
    old_value,
    new_value,
    changed_by: str | None = None,
    reason: str | None = None,
) -> int:
    """Log a rule change and return its id."""
    with get_engine().begin() as conn:
        result = conn.execute(
            rule_history.insert().values(
                changed_at=datetime.utcnow(),
                rule_key=rule_key,
                old_value=json.dumps(old_value),
                new_value=json.dumps(new_value),
                changed_by=changed_by,
                reason=reason,
            )
        )
        return int(result.inserted_primary_key[0])


def get_decision_log(limit: int = 200) -> list[dict]:
    with get_engine().connect() as conn:
        rows = conn.execute(
            decision_log.select().order_by(decision_log.c.created_at.desc()).limit(limit)
        ).fetchall()
    return [dict(r._mapping) for r in rows]


def get_rule_history(limit: int = 100) -> list[dict]:
    with get_engine().connect() as conn:
        rows = conn.execute(
            rule_history.select().order_by(rule_history.c.changed_at.desc()).limit(limit)
        ).fetchall()
    return [dict(r._mapping) for r in rows]
