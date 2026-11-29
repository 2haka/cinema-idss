"""
SQLite-backed storage for the Cinema IDSS prototype.

Tables:
  decision_log       — price approvals, overrides, mode switches
  rule_history       — knowledge-base edits
  bookings           — customer seat bookings (demo window)
  seat_locks         — 10-min price lock during checkout
  showtime_prices    — computed price per showtime (live, updated after bookings)
  pricing_mode       — global "idss" | "fixed" switch
  demo_state         — single-row table for reset / seed tracking

Uses SQLAlchemy Core (no ORM) to stay lightweight.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    event,
)
from sqlalchemy.engine import Engine

_DB_PATH = Path(__file__).parent.parent.parent.parent / "data" / "cinema_idss.db"
_engine: Engine | None = None
_metadata = MetaData()

# ── Decision log ─────────────────────────────────────────────────────────────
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
    Column("action", String(20)),       # approved | overridden | pending | mode_switch
    Column("recommended_price", Float),
    Column("final_price", Float),
    Column("override_reason", Text, nullable=True),
    Column("expected_tickets", Float),
    Column("expected_occupancy", Float),
    Column("expected_revenue", Float),
    Column("user_id", String(100), nullable=True),
)

# ── Knowledge-base rule history ──────────────────────────────────────────────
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

# ── Customer bookings ────────────────────────────────────────────────────────
bookings = Table(
    "bookings",
    _metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("booking_ref", String(20), unique=True),
    Column("showtime_id", String(100)),
    Column("seat_id", String(10)),       # e.g. "C7"
    Column("seat_zone", String(20)),
    Column("price_paid", Float),
    Column("booked_at", DateTime, default=datetime.utcnow),
    Column("is_seed", Boolean, default=False),  # True = seeded, not real customer
    Column("session_id", String(100), nullable=True),
)

# ── Checkout price locks ──────────────────────────────────────────────────────
seat_locks = Table(
    "seat_locks",
    _metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("showtime_id", String(100)),
    Column("seat_id", String(10)),
    Column("locked_price", Float),
    Column("locked_at", DateTime, default=datetime.utcnow),
    Column("expires_at", DateTime),
    Column("session_id", String(100)),
)

# ── Live showtime prices ──────────────────────────────────────────────────────
showtime_prices = Table(
    "showtime_prices",
    _metadata,
    Column("showtime_id", String(100), primary_key=True),
    Column("approved_price", Float),
    Column("recommended_price", Float),
    Column("list_price", Float),
    Column("status", String(20), default="approved"),  # approved | pending | overridden
    Column("override_reason", Text, nullable=True),
    Column("remaining_seats", Integer),
    Column("booked_seats", Integer, default=0),
    Column("updated_at", DateTime, default=datetime.utcnow),
)

# ── Pricing mode ──────────────────────────────────────────────────────────────
pricing_mode_table = Table(
    "pricing_mode",
    _metadata,
    Column("id", Integer, primary_key=True, default=1),
    Column("mode", String(20), default="idss"),   # "idss" | "fixed"
    Column("changed_at", DateTime, default=datetime.utcnow),
)

# ── Demo state ────────────────────────────────────────────────────────────────
demo_state = Table(
    "demo_state",
    _metadata,
    Column("id", Integer, primary_key=True, default=1),
    Column("seed_hash", String(64)),    # hash of seed parameters, for change detection
    Column("seeded_at", DateTime, default=datetime.utcnow),
    Column("demo_today", String(20)),
)


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(f"sqlite:///{_DB_PATH}", future=True)

        @event.listens_for(_engine, "connect")
        def _set_wal(dbapi_conn, _rec):
            dbapi_conn.execute("PRAGMA journal_mode=WAL")
            dbapi_conn.execute("PRAGMA foreign_keys=ON")

        _metadata.create_all(_engine)
    return _engine


def get_pricing_mode() -> str:
    engine = get_engine()
    with engine.connect() as conn:
        row = conn.execute(pricing_mode_table.select()).first()
        if row is None:
            conn.execute(pricing_mode_table.insert().values(id=1, mode="idss",
                                                             changed_at=datetime.utcnow()))
            conn.commit()
            return "idss"
        return row.mode


def set_pricing_mode(mode: str) -> None:
    engine = get_engine()
    with engine.connect() as conn:
        exists = conn.execute(pricing_mode_table.select()).first()
        if exists:
            conn.execute(pricing_mode_table.update().values(
                mode=mode, changed_at=datetime.utcnow()))
        else:
            conn.execute(pricing_mode_table.insert().values(
                id=1, mode=mode, changed_at=datetime.utcnow()))
        conn.commit()


def log_decision(row: dict) -> None:
    engine = get_engine()
    with engine.connect() as conn:
        conn.execute(decision_log.insert().values(**row))
        conn.commit()


def get_decision_log(limit: int = 100) -> list[dict]:
    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(
            decision_log.select().order_by(decision_log.c.created_at.desc()).limit(limit)
        ).fetchall()
        return [dict(r._mapping) for r in rows]


def log_rule_change(rule_key: str, old_value: object, new_value: object, reason: str = "") -> None:
    engine = get_engine()
    import json as _json
    with engine.connect() as conn:
        conn.execute(rule_history.insert().values(
            rule_key=rule_key,
            old_value=_json.dumps(old_value),
            new_value=_json.dumps(new_value),
            reason=reason,
            changed_at=datetime.utcnow(),
        ))
        conn.commit()


def get_rule_history(limit: int = 50) -> list[dict]:
    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(
            rule_history.select().order_by(rule_history.c.changed_at.desc()).limit(limit)
        ).fetchall()
        return [dict(r._mapping) for r in rows]


def get_booked_seats(showtime_id: str) -> list[str]:
    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(
            bookings.select()
            .where(bookings.c.showtime_id == showtime_id)
        ).fetchall()
        return [r.seat_id for r in rows]


def get_showtime_price(showtime_id: str) -> dict | None:
    engine = get_engine()
    with engine.connect() as conn:
        row = conn.execute(
            showtime_prices.select()
            .where(showtime_prices.c.showtime_id == showtime_id)
        ).first()
        return dict(row._mapping) if row else None


def upsert_showtime_price(showtime_id: str, data: dict) -> None:
    engine = get_engine()
    with engine.connect() as conn:
        exists = conn.execute(
            showtime_prices.select()
            .where(showtime_prices.c.showtime_id == showtime_id)
        ).first()
        data["updated_at"] = datetime.utcnow()
        if exists:
            conn.execute(
                showtime_prices.update()
                .where(showtime_prices.c.showtime_id == showtime_id)
                .values(**data)
            )
        else:
            conn.execute(showtime_prices.insert().values(showtime_id=showtime_id, **data))
        conn.commit()
