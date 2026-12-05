"""Smart notification timing: the per-user heads-up time stored in UserProfile."""

import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.auth.passwords import hash_password
from app.auth.schemas import ProfileDetails
from app.auth.store import UserStore
from app.database import PROFILE_NOTIFY_LEAD_COLUMN, Database, upgrade_schema
from app.queue_store import QueueStore

SCHEMA = (Path(__file__).resolve().parents[1] / "app" / "schema.sql").read_text(encoding="utf-8")
USER_ID = "00000000-0000-4000-8000-000000000001"


@pytest.fixture
def store(tmp_path):
    return UserStore(tmp_path / "accounts.sqlite3")


def old_database(path: Path) -> Path:
    """A database from before smart notification timing: UserProfile has no notify_lead_minutes."""
    old_schema, count = re.subn(r",\n(\s*--[^\n]*\n)*\s*notify_lead_minutes .*?BETWEEN 1 AND 60\)\n\);", "\n);",
                                SCHEMA, flags=re.DOTALL)
    assert count == 1 and "notify_lead_minutes" not in old_schema
    connection = sqlite3.connect(path)
    with connection:
        connection.executescript(old_schema)
        connection.execute(
            "INSERT INTO UserCredentials VALUES (?, 'old@x.edu', ?, 'patient', '2026-11-01T09:00:00+00:00')",
            (USER_ID, hash_password("Queue$mart1")),
        )
        connection.execute("INSERT INTO UserProfile VALUES ('old@x.edu', 'Old Patient', '555-0100', 'Phone')")
    connection.close()
    return path


def profile_columns(path: Path) -> list[tuple]:
    connection = sqlite3.connect(path)
    try:
        return [tuple(row) for row in connection.execute("PRAGMA table_info(UserProfile)")]
    finally:
        connection.close()


# --- Storage and validation in the store ------------------------------------

def test_new_accounts_get_the_default_and_can_choose_another(store):
    default = store.create("a@x.edu", "Queue$mart1", "A")
    chosen = store.create("b@x.edu", "Queue$mart1", "B", notify_lead_minutes=25)
    assert store.get_profile(default.id).notify_lead_minutes == 10
    assert store.get_profile(chosen.id).notify_lead_minutes == 25


def test_update_saves_the_setting_and_none_keeps_it(store):
    user = store.create("a@x.edu", "Queue$mart1", "A")
    assert store.update_profile(user.id, "A", notify_lead_minutes=30).notify_lead_minutes == 30
    # Other profile edits that don't mention the setting leave it alone.
    assert store.update_profile(user.id, "Renamed").notify_lead_minutes == 30


def test_setting_is_per_user(store):
    a = store.create("a@x.edu", "Queue$mart1", "A")
    b = store.create("b@x.edu", "Queue$mart1", "B")
    store.update_profile(a.id, "A", notify_lead_minutes=5)
    assert store.get_profile(a.id).notify_lead_minutes == 5
    assert store.get_profile(b.id).notify_lead_minutes == 10


def test_setting_survives_reopening_the_database(store):
    user = store.create("a@x.edu", "Queue$mart1", "A")
    store.update_profile(user.id, "A", notify_lead_minutes=45)
    for _ in range(2):
        assert UserStore(store.database.path).get_profile(user.id).notify_lead_minutes == 45


@pytest.mark.parametrize("value", [0, 61, -5, 10.5, "10", True])
def test_store_rejects_invalid_settings_without_changes(store, value):
    user = store.create("a@x.edu", "Queue$mart1", "A", notify_lead_minutes=20)
    with pytest.raises(ValidationError):
        store.update_profile(user.id, "A", notify_lead_minutes=value)
    with pytest.raises(ValidationError):
        store.create("c@x.edu", "Queue$mart1", "C", notify_lead_minutes=value)
    assert store.get_profile(user.id).notify_lead_minutes == 20
    assert store.get_by_email("c@x.edu") is None


def test_explicit_null_is_rejected_but_omitting_the_field_is_allowed():
    assert ProfileDetails(full_name="A").notify_lead_minutes is None
    with pytest.raises(ValidationError, match="between 1 and 60 minutes"):
        ProfileDetails(full_name="A", notify_lead_minutes=None)


@pytest.mark.parametrize("value", [1, 60])
def test_store_accepts_range_boundaries(store, value):
    user = store.create("a@x.edu", "Queue$mart1", "A", notify_lead_minutes=value)
    assert store.get_profile(user.id).notify_lead_minutes == value


# --- Database-level validation -----------------------------------------------

@pytest.mark.parametrize("value", [0, 61, -1, None, 10.5, "ten", "", sqlite3.Binary(b"\x0a")])
def test_database_check_rejects_bad_values(store, value):
    user = store.create("a@x.edu", "Queue$mart1", "A")
    with pytest.raises(sqlite3.IntegrityError):
        with store.database.connect() as connection:
            connection.execute("UPDATE UserProfile SET notify_lead_minutes = ? WHERE email = 'a@x.edu'", (value,))
    assert store.get_profile(user.id).notify_lead_minutes == 10


@pytest.mark.parametrize("value", [1, 60, "30"])
def test_database_accepts_whole_minutes_in_range(store, value):
    # UserProfile isn't STRICT: integer affinity stores the text "30" as the integer 30.
    user = store.create("a@x.edu", "Queue$mart1", "A")
    with store.database.connect() as connection:
        connection.execute("UPDATE UserProfile SET notify_lead_minutes = ? WHERE email = 'a@x.edu'", (value,))
    assert store.get_profile(user.id).notify_lead_minutes == int(value)


def test_database_fills_the_default_when_a_profile_omits_it(store):
    store.create("a@x.edu", "Queue$mart1", "A")
    with store.database.connect() as connection:
        connection.execute(
            "INSERT INTO UserCredentials VALUES (?, 'raw@x.edu', ?, 'patient', '2026-11-01T09:00:00+00:00')",
            (USER_ID, hash_password("Queue$mart1")),
        )
        connection.execute("INSERT INTO UserProfile (email, full_name) VALUES ('raw@x.edu', 'Raw')")
    assert store.get_profile(USER_ID).notify_lead_minutes == 10


# --- Upgrading an existing database ------------------------------------------

def test_old_database_is_upgraded_on_startup_and_keeps_its_data(tmp_path):
    path = old_database(tmp_path / "old.sqlite3")
    store = UserStore(path)
    profile = store.get_profile(USER_ID)
    assert (profile.full_name, profile.contact_info, profile.preferences) == ("Old Patient", "555-0100", "Phone")
    assert profile.notify_lead_minutes == 10
    # The upgraded table behaves like a new one: same columns, same CHECK.
    assert profile_columns(path) == profile_columns(Database(tmp_path / "new.sqlite3").path)
    with pytest.raises(sqlite3.IntegrityError):
        with store.database.connect() as connection:
            connection.execute("UPDATE UserProfile SET notify_lead_minutes = 0")
    assert store.update_profile(USER_ID, "Old Patient", notify_lead_minutes=15).notify_lead_minutes == 15


def test_upgrade_is_idempotent_and_reopening_keeps_saved_settings(tmp_path):
    path = old_database(tmp_path / "old.sqlite3")
    connection = sqlite3.connect(path)
    try:
        assert upgrade_schema(connection) is True
        assert upgrade_schema(connection) is False
    finally:
        connection.close()
    UserStore(path).update_profile(USER_ID, "Old Patient", notify_lead_minutes=40)
    for _ in range(2):
        assert UserStore(path).get_profile(USER_ID).notify_lead_minutes == 40
        assert QueueStore(path).database.path == path
    assert [column[1] for column in profile_columns(path)].count("notify_lead_minutes") == 1


def test_concurrent_startups_upgrade_an_old_database_once(tmp_path):
    path = old_database(tmp_path / "old.sqlite3")
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda _: Database(path), range(4)))
    assert [column[1] for column in profile_columns(path)].count("notify_lead_minutes") == 1


def test_upgrade_column_matches_the_schema_definition():
    assert PROFILE_NOTIFY_LEAD_COLUMN in SCHEMA
