"""SQLite connections shared by the application's persistent stores."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

# Smart notification timing: must match UserProfile.notify_lead_minutes in schema.sql.
# SQLite can add a NOT NULL column with a constant default and a CHECK in place, and it
# tests the CHECK against existing rows (they all get the default, which passes).
PROFILE_NOTIFY_LEAD_COLUMN = (
    "notify_lead_minutes INTEGER NOT NULL DEFAULT 10\n"
    "        CHECK (typeof(notify_lead_minutes) = 'integer' AND notify_lead_minutes BETWEEN 1 AND 60)"
)


def database_path() -> Path:
    return Path(os.environ.get(
        "QUEUESMART_DATABASE_PATH",
        str(Path(__file__).resolve().parent.parent / "data" / "queuesmart.sqlite3"),
    ))


def upgrade_schema(connection: sqlite3.Connection) -> bool:
    """Adds columns introduced after a database was first created. CREATE TABLE IF NOT EXISTS
    never changes an existing table, so this runs on every startup and is safe to repeat.
    Returns True if it changed anything."""
    # BEGIN IMMEDIATE: two processes starting together can't both add the column.
    connection.execute("BEGIN IMMEDIATE")
    columns = {row[1] for row in connection.execute("PRAGMA table_info(UserProfile)")}
    if "notify_lead_minutes" in columns:
        connection.commit()
        return False
    connection.execute(f"ALTER TABLE UserProfile ADD COLUMN {PROFILE_NOTIFY_LEAD_COLUMN}")
    connection.commit()
    return True


class Database:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
            upgrade_schema(connection)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        # Each operation owns its connection, including when FastAPI uses worker threads.
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()
