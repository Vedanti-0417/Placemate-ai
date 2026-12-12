"""Adds columns that exist in the models but are missing from an ALREADY-CREATED database.

Why this exists: `create_all()` creates missing TABLES but never adds missing COLUMNS. If you deployed an
earlier version of the app and later added a column (e.g. chat_messages.mode), the live database keeps
the old shape and every query touching that column fails with a 500 error.

Scope (deliberately small; a real project would use Alembic migrations):
- only ADDS columns; never drops, renames or changes anything
- a NOT NULL column is added only if it has a simple default; otherwise it is skipped and logged
- foreign-key / unique constraints are not added
"""
import logging

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from .database import Base

log = logging.getLogger("placemate.schema")


def _default_sql(column, dialect: str) -> str | None:
    default = column.default
    if default is None or not getattr(default, "is_scalar", False):
        return None
    value = default.arg
    if isinstance(value, bool):
        if dialect == "postgresql":
            return "TRUE" if value else "FALSE"
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    return None


def sync_missing_columns(engine: Engine) -> list[str]:
    """Returns the list of 'table.column' names that were added (empty when the schema is current)."""
    added: list[str] = []
    inspector = inspect(engine)
    quote = engine.dialect.identifier_preparer.quote

    for table in Base.metadata.sorted_tables:
        if not inspector.has_table(table.name):
            continue
        existing = {c["name"] for c in inspector.get_columns(table.name)}
        for column in table.columns:
            if column.name in existing:
                continue
            default_sql = _default_sql(column, engine.dialect.name)
            if not column.nullable and default_sql is None:
                log.error("Cannot auto-add NOT NULL column %s.%s (no simple default); add it manually",
                          table.name, column.name)
                continue
            ddl = (
                f"ALTER TABLE {quote(table.name)} ADD COLUMN {quote(column.name)} "
                f"{column.type.compile(dialect=engine.dialect)}"
            )
            if default_sql is not None:
                ddl += f" DEFAULT {default_sql}"
            if not column.nullable:
                ddl += " NOT NULL"
            with engine.begin() as conn:
                conn.execute(text(ddl))
            added.append(f"{table.name}.{column.name}")
            log.warning("Schema sync: added missing column %s.%s", table.name, column.name)
    return added
