"""Persistent queues and queue entries in SQLite (Assignment 4).

Each service has one queue. Urgent entries go ahead of normal ones; within the same
priority, whoever arrived first is served first. Notifications and history commit
in the same SQLite transaction as the queue change that produces them.
"""

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal
from uuid import uuid4

from .auth.store import SEED_PASSWORD, EmailTakenError, UserStore
from .database import Database, database_path
from .history_store import HistoryStore
from .auth.schemas import DEFAULT_NOTIFY_LEAD_MINUTES
from .notification_store import NotificationKind, NotificationStore
from .notification_timing import HEADS_UP_EVENT_KEY, heads_up_due, heads_up_message
from .service_store import ServiceStore
from .wait_time import estimate_smart_wait

EntryPriority = Literal["normal", "urgent"]
EntryStatus = Literal["waiting", "served", "left"]
QueueStatus = Literal["open", "closed"]
# "almost-ready" updates come from databases saved before smart notification timing.
UpdateKind = Literal["joined", "moved", "delayed", "almost-ready", "served"]


class AlreadyQueuedError(Exception):
    pass


class NotQueuedError(Exception):
    pass


@dataclass(frozen=True)
class QueueUpdate:
    id: int
    kind: UpdateKind
    message: str
    at: datetime


@dataclass(frozen=True)
class QueueEntry:
    """A snapshot of one QueueEntry row. Fetch it again to see later changes."""

    id: str
    queue_id: str
    service_id: str
    # Kept so an entry still has a name and duration if its service is deleted.
    service_name: str
    duration_minutes: int
    user_id: str
    email: str
    ticket: str
    arrival: int
    joined_at: datetime
    priority: EntryPriority = "normal"
    status: EntryStatus = "waiting"
    # 1 is next in line. None once the entry stops waiting.
    position: int | None = None
    finished_at: datetime | None = None
    # Oldest first.
    updates: list[QueueUpdate] = field(default_factory=list)


# Queue availability for the seeded services (see service_store.SEED_SERVICES).
_SEED_STATUSES: dict[str, QueueStatus] = {
    "sick-visit": "open", "flu-shot": "open", "prescription-refill": "open", "lab-work": "closed",
}
# Demo patients waiting on a new database, so the seeded wait estimates are 48 and 10 minutes.
_SEED_PATIENTS = {
    "sick-visit": ("Sick Visit", 12, ["jordan.lee", "casey.kim", "morgan.diaz", "riley.chen"]),
    "flu-shot": ("Flu Shot", 5, ["avery.patel", "taylor.brooks"]),
}

_ENTRY_QUERY = """
    SELECT e.*, q.service_id, c.email
    FROM QueueEntry AS e
    JOIN Queue AS q ON q.queue_id = e.queue_id
    JOIN UserCredentials AS c ON c.user_id = e.user_id
"""
# Urgent before normal, then arrival order.
_LINE_ORDER = "ORDER BY e.priority = 'normal', e.arrival"

def _time(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value is not None else None


def _load(connection: sqlite3.Connection, rows: list[sqlite3.Row]) -> list[QueueEntry]:
    """Builds entries from rows, fetching every entry's updates in one query."""
    updates: dict[str, list[QueueUpdate]] = {row["entry_id"]: [] for row in rows}
    if updates:
        placeholders = ", ".join("?" * len(updates))
        for row in connection.execute(
            f"SELECT * FROM QueueEntryUpdate WHERE entry_id IN ({placeholders}) ORDER BY update_id",
            tuple(updates),
        ):
            updates[row["entry_id"]].append(QueueUpdate(row["update_id"], row["kind"], row["message"], _time(row["at"])))
    return [
        QueueEntry(
            id=row["entry_id"], queue_id=row["queue_id"], service_id=row["service_id"],
            service_name=row["service_name"], duration_minutes=row["duration_minutes"],
            user_id=row["user_id"], email=row["email"], ticket=row["ticket"], arrival=row["arrival"],
            joined_at=_time(row["joined_at"]), priority=row["priority"], status=row["status"],
            position=row["position"], finished_at=_time(row["finished_at"]), updates=updates[row["entry_id"]],
        )
        for row in rows
    ]


def _alerted_entries(connection: sqlite3.Connection, entry_ids: list[str]) -> set[str]:
    """Entries with a "time to head to the clinic" (almost-ready) notification."""
    placeholders = ", ".join("?" * len(entry_ids))
    return {row[0] for row in connection.execute(
        f"SELECT DISTINCT entry_id FROM Notification WHERE kind = 'almost-ready' AND entry_id IN ({placeholders})",
        tuple(entry_ids),
    )}


class QueueStore:
    def __init__(self, path: str | Path | None = None) -> None:
        self.database = Database(path if path is not None else database_path())
        # Queues reference services; databases from before the Service table get the foreign key here.
        self.services = ServiceStore(self.database.path)
        self.services.upgrade_queue_table()
        # FastAPI runs sync endpoints in a thread pool; BEGIN IMMEDIATE also guards other processes.
        self._lock = threading.Lock()
        self.notifications = NotificationStore(self.database.path)
        self.history = HistoryStore(self.database.path)
        self._backfill_activity()

    # --- Reads ---------------------------------------------------------------

    def status(self, service_id: str) -> QueueStatus:
        """The service's queue availability. A service without a queue is closed."""
        with self.database.connect() as connection:
            row = connection.execute("SELECT status FROM Queue WHERE service_id = ?", (service_id,)).fetchone()
        return row["status"] if row else "closed"

    def get(self, entry_id: str) -> QueueEntry | None:
        with self.database.connect() as connection:
            return self._get(connection, entry_id)

    def waiting(self, service_id: str) -> list[QueueEntry]:
        """The service's line, front first."""
        with self.database.connect() as connection:
            return self._line(connection, "q.service_id = ?", service_id)

    def waiting_count(self, service_id: str) -> int:
        with self.database.connect() as connection:
            return connection.execute(
                "SELECT count(*) FROM QueueEntry AS e JOIN Queue AS q ON q.queue_id = e.queue_id "
                "WHERE q.service_id = ? AND e.status = 'waiting'",
                (service_id,),
            ).fetchone()[0]

    def current_for(self, user_id: str) -> QueueEntry | None:
        """The user's latest entry. A served one stays visible until they join again."""
        with self.database.connect() as connection:
            return self._current(connection, user_id)

    # --- Changes -------------------------------------------------------------

    def set_status(self, service_id: str, status: QueueStatus, now: datetime | None = None) -> None:
        """Opens or closes the service's queue, creating the queue if it has none yet."""
        with self._write() as connection:
            self._save_queue(connection, service_id, status, now or datetime.now(UTC), replace=True)

    def join(self, service_id: str, service_name: str, duration_minutes: int, user_id: str,
             now: datetime | None = None) -> QueueEntry:
        now = now or datetime.now(UTC)
        entry_id = str(uuid4())
        with self._write() as connection:
            current = self._current(connection, user_id)
            if current and current.status == "waiting":
                raise AlreadyQueuedError(current.id)
            # Joining a service that has no queue row yet opens one for it.
            queue_id = self._save_queue(connection, service_id, "open", now, replace=False)
            arrival = connection.execute("SELECT coalesce(max(arrival), 0) + 1 FROM QueueEntry").fetchone()[0]
            # New entries are normal priority with the latest arrival, so they always join at the back.
            position = connection.execute(
                "SELECT count(*) + 1 FROM QueueEntry WHERE queue_id = ? AND status = 'waiting'", (queue_id,),
            ).fetchone()[0]
            connection.execute(
                "INSERT INTO QueueEntry (entry_id, queue_id, user_id, arrival, ticket, position, joined_at, "
                "service_name, duration_minutes) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (entry_id, queue_id, user_id, arrival, f"{service_name[:1].upper()}-{arrival:03d}", position,
                 now.isoformat(), service_name, duration_minutes),
            )
            entry = self._get(connection, entry_id)
            self._add_update(connection, entry, "joined",
                             f"You joined the {service_name} queue at position {position}.", now)
            self._send_heads_ups(connection, queue_id, now)
            return self._get(connection, entry_id)

    def leave(self, user_id: str, now: datetime | None = None) -> QueueEntry:
        now = now or datetime.now(UTC)
        with self._write() as connection:
            entry = self._current(connection, user_id)
            if entry is None or entry.status != "waiting":
                raise NotQueuedError(user_id)
            self._finish(connection, entry, "left", now)
            self._reposition(connection, entry.queue_id, now)
            return self._get(connection, entry.id)

    def serve_next(self, service_id: str, now: datetime | None = None) -> QueueEntry | None:
        """Calls in the person at the front of the line. None if nobody is waiting."""
        now = now or datetime.now(UTC)
        with self._write() as connection:
            line = self._line(connection, "q.service_id = ?", service_id)
            if not line:
                return None
            entry = line[0]
            self._finish(connection, entry, "served", now)
            self._add_update(connection, entry, "served", "You have been served. Thanks for visiting!", now)
            self._reposition(connection, entry.queue_id, now)
            return self._get(connection, entry.id)

    def set_priority(self, service_id: str, entry_id: str, priority: EntryPriority,
                     now: datetime | None = None) -> QueueEntry:
        """Raises KeyError unless the entry is waiting in this service's line."""
        now = now or datetime.now(UTC)
        with self._write() as connection:
            entry = self._get(connection, entry_id)
            if entry is None or entry.service_id != service_id or entry.status != "waiting":
                raise KeyError(entry_id)
            connection.execute("UPDATE QueueEntry SET priority = ? WHERE entry_id = ?", (priority, entry_id))
            self._reposition(connection, entry.queue_id, now)
            return self._get(connection, entry_id)

    def heads_up_sent(self, entry_ids: list[str]) -> set[str]:
        """The entries (of those given) that have been told to head to the clinic. The patient
        screens show "Almost ready" for exactly these, so the status matches the notification."""
        if not entry_ids:
            return set()
        with self.database.connect() as connection:
            return _alerted_entries(connection, entry_ids)

    def send_due_heads_ups(self, service_id: str, now: datetime | None = None) -> None:
        """Re-checks the service's line for heads-ups that are now due, for changes that
        don't move anyone: a patient changing their heads-up time, or a new service duration."""
        now = now or datetime.now(UTC)
        with self._write() as connection:
            row = connection.execute("SELECT queue_id FROM Queue WHERE service_id = ?", (service_id,)).fetchone()
            if row is not None:
                self._send_heads_ups(connection, row["queue_id"], now)

    def remove_service(self, service_id: str, now: datetime | None = None) -> None:
        """A deleted service can't serve anyone: everyone waiting leaves and its queue closes.
        The queue row stays so past entries keep their service."""
        now = now or datetime.now(UTC)
        with self._write() as connection:
            for entry in self._line(connection, "q.service_id = ?", service_id):
                self._finish(connection, entry, "left", now)
            connection.execute("UPDATE Queue SET status = 'closed' WHERE service_id = ?", (service_id,))

    def seed(self, now: datetime | None = None) -> None:
        """Adds missing seeded services and queues, plus demo patients on a database with no
        entries yet. Saved services, queues and entries are never overwritten."""
        now = now or datetime.now(UTC)
        self.services.seed(now)
        with self._write() as connection:
            for service_id, status in _SEED_STATUSES.items():
                self._save_queue(connection, service_id, status, now, replace=False)
            if connection.execute("SELECT 1 FROM QueueEntry LIMIT 1").fetchone():
                return
        accounts = UserStore(self.database.path)
        for service_id, (name, duration, people) in _SEED_PATIENTS.items():
            for index, person in enumerate(people):
                email = f"{person}@university.edu"
                try:
                    user = accounts.create(email, SEED_PASSWORD, person.replace(".", " ").title())
                except EmailTakenError:
                    user = accounts.get_by_email(email)
                self.join(service_id, name, duration, user.id, now - timedelta(minutes=(len(people) - index) * 6))

    def reset(self) -> None:
        """Test helper: deletes every queue (cascading to entries), then seeds again."""
        with self._write() as connection:
            connection.execute("DELETE FROM Queue")
        self.notifications.reset()
        self.history.reset()
        self.seed()

    # --- Helpers -------------------------------------------------------------

    @contextmanager
    def _write(self) -> Iterator[sqlite3.Connection]:
        """Queue, update feed, notification and history writes succeed or roll back together."""
        with self._lock, self.database.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            yield connection

    def _get(self, connection: sqlite3.Connection, entry_id: str) -> QueueEntry | None:
        rows = connection.execute(f"{_ENTRY_QUERY} WHERE e.entry_id = ?", (entry_id,)).fetchall()
        return _load(connection, rows)[0] if rows else None

    def _line(self, connection: sqlite3.Connection, condition: str, value: str) -> list[QueueEntry]:
        rows = connection.execute(
            f"{_ENTRY_QUERY} WHERE {condition} AND e.status = 'waiting' {_LINE_ORDER}", (value,),
        ).fetchall()
        return _load(connection, rows)

    def _current(self, connection: sqlite3.Connection, user_id: str) -> QueueEntry | None:
        rows = connection.execute(
            f"{_ENTRY_QUERY} WHERE e.user_id = ? ORDER BY e.arrival DESC LIMIT 1", (user_id,),
        ).fetchall()
        latest = _load(connection, rows)[0] if rows else None
        return None if latest is None or latest.status == "left" else latest

    def _save_queue(self, connection: sqlite3.Connection, service_id: str, status: QueueStatus,
                    now: datetime, *, replace: bool) -> str:
        """Creates the service's queue if missing (or updates its status when replace=True); returns its ID."""
        connection.execute(
            "INSERT INTO Queue (queue_id, service_id, status, created_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (service_id) DO " + ("UPDATE SET status = excluded.status" if replace else "NOTHING"),
            (str(uuid4()), service_id, status, now.isoformat()),
        )
        return connection.execute("SELECT queue_id FROM Queue WHERE service_id = ?", (service_id,)).fetchone()[0]

    def _finish(self, connection: sqlite3.Connection, entry: QueueEntry,
                status: Literal["served", "left"], now: datetime) -> None:
        connection.execute(
            "UPDATE QueueEntry SET status = ?, position = NULL, finished_at = ? WHERE entry_id = ?",
            (status, now.isoformat(), entry.id),
        )
        self.history.record(
            entry_id=entry.id, user_id=entry.user_id, ticket=entry.ticket,
            service_id=entry.service_id, service_name=entry.service_name,
            joined_at=entry.joined_at, finished_at=now, outcome=status, connection=connection,
        )
        if status == "left":
            self._notify(connection, entry, "left", "You left the queue. Your visit is saved to History.", now,
                         event_key="left")

    def _notify(self, connection: sqlite3.Connection, entry: QueueEntry, kind: NotificationKind, message: str,
                at: datetime, *, event_key: str) -> None:
        self.notifications.add(
            user_id=entry.user_id, entry_id=entry.id, ticket=entry.ticket,
            service_id=entry.service_id, service_name=entry.service_name, kind=kind, message=message, at=at,
            event_key=event_key, connection=connection,
        )

    def _add_update(self, connection: sqlite3.Connection, entry: QueueEntry,
                    kind: UpdateKind, message: str, at: datetime) -> int:
        update_id = connection.execute(
            "INSERT INTO QueueEntryUpdate (entry_id, update_id, kind, message, at) "
            "SELECT ?, coalesce(max(update_id), 0) + 1, ?, ?, ? FROM QueueEntryUpdate WHERE entry_id = ? RETURNING update_id",
            (entry.id, kind, message, at.isoformat(), entry.id),
        ).fetchone()[0]
        self._notify(connection, entry, kind, message, at, event_key=f"update:{update_id}")
        return update_id

    def _reposition(self, connection: sqlite3.Connection, queue_id: str, now: datetime) -> None:
        """Renumbers the line, tells everyone whose place changed, then sends any heads-ups now due."""
        for position, entry in enumerate(self._line(connection, "e.queue_id = ?", queue_id), start=1):
            previous = entry.position
            if position == previous:
                continue
            connection.execute("UPDATE QueueEntry SET position = ? WHERE entry_id = ?", (position, entry.id))
            if position > previous:
                self._add_update(connection, entry, "delayed",
                                 f"The queue order changed, so you moved back to position {position}.", now)
            elif position == 1:
                self._add_update(connection, entry, "moved", "You're next in line.", now)
            else:
                self._add_update(connection, entry, "moved", f"You moved up to position {position}.", now)
        self._send_heads_ups(connection, queue_id, now)

    def _send_heads_ups(self, connection: sqlite3.Connection, queue_id: str, now: datetime) -> None:
        """Smart notification timing: sends the "time to head over" notification to each waiting
        patient whose estimated wait is at or below their heads-up time, once per entry.

        The estimate is the one the API shows (queues._view): the service's current duration
        (or the join-time copy), blended with recent served history. Reads use this
        transaction, so a visit just served or a position just changed is already counted."""
        line = self._line(connection, "e.queue_id = ?", queue_id)
        if not line:
            return
        service_id = line[0].service_id
        service = connection.execute(
            "SELECT expected_duration_minutes FROM Service WHERE service_id = ? AND deleted_at IS NULL", (service_id,),
        ).fetchone()
        average = self.history.average_wait_for_service(service_id, connection=connection)
        placeholders = ", ".join("?" * len(line))
        leads = dict(connection.execute(
            "SELECT c.user_id, p.notify_lead_minutes FROM UserCredentials AS c "
            f"JOIN UserProfile AS p ON p.email = c.email WHERE c.user_id IN ({placeholders})",
            tuple(entry.user_id for entry in line),
        ).fetchall())
        # Entries already told to head over, including by the fixed position-2 rule in
        # databases saved before this feature, aren't told again.
        alerted = _alerted_entries(connection, [entry.id for entry in line])
        for entry in line:
            if entry.id in alerted:
                continue
            duration = service["expected_duration_minutes"] if service else entry.duration_minutes
            estimate = estimate_smart_wait(entry.position - 1, duration, average)
            if heads_up_due(estimate, leads.get(entry.user_id, DEFAULT_NOTIFY_LEAD_MINUTES)):
                self._notify(connection, entry, "almost-ready", heads_up_message(estimate), now,
                             event_key=HEADS_UP_EVENT_KEY)

    def _backfill_activity(self) -> None:
        """Upgrade existing A4 queue data; event keys and entry IDs make this safe to repeat."""
        with self._write() as connection:
            entries = _load(connection, connection.execute(_ENTRY_QUERY).fetchall())
            # An entry with no notifications at all was saved before notifications existed, when
            # joining at position 1 or 2 sent "almost ready". Newer entries already have theirs,
            # and a heads-up (smart notification timing) is never rebuilt here.
            notified = {row[0] for row in connection.execute("SELECT DISTINCT entry_id FROM Notification")}
            for entry in entries:
                legacy = entry.id not in notified
                for update in entry.updates:
                    self._notify(connection, entry, update.kind, update.message, update.at,
                                 event_key=f"update:{update.id}")
                    if (legacy and update.kind == "joined"
                            and update.message.endswith((" position 1.", " position 2."))):
                        self._notify(connection, entry, "almost-ready", "You're almost up. Head to the clinic now.",
                                     update.at, event_key="joined-ready")
                if entry.status != "waiting":
                    self.history.record(
                        entry_id=entry.id, user_id=entry.user_id, ticket=entry.ticket,
                        service_id=entry.service_id, service_name=entry.service_name,
                        joined_at=entry.joined_at, finished_at=entry.finished_at,
                        outcome=entry.status, connection=connection,
                    )
                    if entry.status == "left":
                        self._notify(connection, entry, "left", "You left the queue. Your visit is saved to History.",
                                     entry.finished_at, event_key="left")


queues = QueueStore()
queues.seed()
