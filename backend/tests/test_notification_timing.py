"""Smart notification timing: the "time to head over" notification is sent when a patient's
estimated wait drops to their heads-up time, once per queue entry."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.auth.store import UserStore, users
from app.notification_timing import HEADS_UP_EVENT_KEY, heads_up_due, heads_up_message
from app.queue_store import QueueStore, queues

START = datetime(2026, 12, 1, 9, tzinfo=UTC)


@pytest.fixture
def lead(queue_store):
    """lead(user_id, minutes) saves a patient's heads-up time."""
    accounts = UserStore(queue_store.database.path)

    def save(user_id: str, minutes: int) -> None:
        accounts.update_profile(user_id, accounts.get_profile(user_id).full_name, notify_lead_minutes=minutes)

    return save


def heads_ups(store, user_id):
    return [item for item in store.notifications.for_user(user_id) if item.kind == "almost-ready"]


def heads_up_rows(store, entry_id):
    with store.database.connect() as connection:
        return connection.execute(
            "SELECT event_key, message FROM Notification WHERE entry_id = ? AND kind = 'almost-ready'", (entry_id,),
        ).fetchall()


# --- The rule ---------------------------------------------------------------

@pytest.mark.parametrize(("estimate", "lead_minutes", "due"), [
    (0, 1, True), (9, 10, True), (10, 10, True), (11, 10, False), (60, 60, True), (61, 60, False),
])
def test_heads_up_is_due_at_or_below_the_heads_up_time(estimate, lead_minutes, due):
    assert heads_up_due(estimate, lead_minutes) is due


@pytest.mark.parametrize(("estimate", "message"), [
    (0, "You're next in line: time to head to the clinic."),
    (1, "About 1 minute left: time to head to the clinic."),
    (8, "About 8 minutes left: time to head to the clinic."),
])
def test_heads_up_message_includes_the_minutes(estimate, message):
    assert heads_up_message(estimate) == message


# --- Triggering on queue changes ----------------------------------------------

def test_estimate_equal_to_heads_up_time_triggers_on_join(queue_store, patient, lead):
    # Test services take 10 minutes, so position 3 is estimated at 20 minutes.
    for name in ("a", "b"):
        queue_store.join("svc", "Clinic", 10, patient(name), START)
    lead(patient("c"), 20)
    entry = queue_store.join("svc", "Clinic", 10, patient("c"), START)
    [item] = heads_ups(queue_store, patient("c"))
    assert item.message == "Clinic: About 20 minutes left: time to head to the clinic."
    assert item.title == "Almost ready" and item.entry_id == entry.id


def test_estimate_above_heads_up_time_waits_until_it_drops(queue_store, patient, lead):
    for name in ("a", "b"):
        queue_store.join("svc", "Clinic", 10, patient(name), START)
    lead(patient("c"), 19)
    queue_store.join("svc", "Clinic", 10, patient("c"), START)  # 20 minutes > 19
    assert heads_ups(queue_store, patient("c")) == []
    queue_store.leave(patient("a"), START + timedelta(minutes=1))  # now position 2: 10 minutes
    [item] = heads_ups(queue_store, patient("c"))
    assert item.message.endswith("About 10 minutes left: time to head to the clinic.")


def test_position_one_always_qualifies_even_with_the_shortest_heads_up_time(queue_store, patient, lead):
    lead(patient("a"), 1)
    lead(patient("b"), 1)
    queue_store.join("svc", "Clinic", 10, patient("a"), START)
    queue_store.join("svc", "Clinic", 10, patient("b"), START)
    assert heads_ups(queue_store, patient("a"))[0].message.endswith("You're next in line: time to head to the clinic.")
    assert heads_ups(queue_store, patient("b")) == []
    queue_store.serve_next("svc", START + timedelta(minutes=5))
    assert heads_ups(queue_store, patient("b"))[0].message.endswith("You're next in line: time to head to the clinic.")


def test_fixed_position_two_alert_is_replaced_by_the_patients_setting(queue_store, patient, lead):
    # Position 2 of a 10-minute service is 10 minutes away: too early for a 5-minute heads-up.
    lead(patient("b"), 5)
    queue_store.join("svc", "Clinic", 10, patient("a"), START)
    entry = queue_store.join("svc", "Clinic", 10, patient("b"), START)
    assert heads_ups(queue_store, patient("b")) == []
    assert all(update.kind != "almost-ready" for update in queue_store.get(entry.id).updates)


def test_longer_heads_up_time_is_notified_further_back_in_line(queue_store, patient, lead):
    for name in ("a", "b", "c"):
        queue_store.join("svc", "Clinic", 10, patient(name), START)
    lead(patient("d"), 30)
    queue_store.join("svc", "Clinic", 10, patient("d"), START)  # position 4: 30 minutes
    assert len(heads_ups(queue_store, patient("d"))) == 1
    assert heads_ups(queue_store, patient("c")) == []  # default 10 minutes; c is 20 away


def test_each_patient_uses_their_own_setting(queue_store, patient, lead):
    queue_store.join("svc", "Clinic", 10, patient("a"), START)
    lead(patient("b"), 9)
    lead(patient("c"), 25)
    queue_store.join("svc", "Clinic", 10, patient("b"), START)  # 10 minutes > 9
    queue_store.join("svc", "Clinic", 10, patient("c"), START)  # 20 minutes <= 25
    assert heads_ups(queue_store, patient("b")) == []
    assert len(heads_ups(queue_store, patient("c"))) == 1


def test_priority_change_triggers_the_heads_up(queue_store, patient):
    for name in ("a", "b", "c"):
        entry = queue_store.join("svc", "Clinic", 10, patient(name), START)
    assert heads_ups(queue_store, patient("c")) == []
    queue_store.set_priority("svc", entry.id, "urgent", START + timedelta(minutes=1))
    assert heads_ups(queue_store, patient("c"))[0].message.endswith("You're next in line: time to head to the clinic.")


def test_estimate_includes_history_like_the_api(queue_store, patient, lead):
    # One served visit that waited 50 minutes: position 2's blended estimate is
    # round(10 * 0.75 + 50 * 0.25) = 20, not the live 10.
    queue_store.join("svc", "Clinic", 10, patient("first"), START)
    queue_store.serve_next("svc", START + timedelta(minutes=50))
    queue_store.join("svc", "Clinic", 10, patient("a"), START)
    lead(patient("b"), 19)
    lead(patient("c"), 20)
    queue_store.join("svc", "Clinic", 10, patient("b"), START)
    assert heads_ups(queue_store, patient("b")) == []
    queue_store.leave(patient("b"), START)
    queue_store.join("svc", "Clinic", 10, patient("c"), START)
    assert heads_ups(queue_store, patient("c"))[0].message.endswith("About 20 minutes left: time to head to the clinic.")


def test_served_visit_counts_in_the_same_transaction(queue_store, patient, lead):
    # Serving a records a 70-minute wait, and b moves to position 2 in the same change.
    # Live, b would be 10 minutes away (inside 14); blended with the new visit it is
    # round(10 * 0.75 + 70 * 0.25) = 25, so no heads-up yet.
    queue_store.join("svc", "Clinic", 10, patient("a"), START)
    queue_store.join("svc", "Clinic", 10, patient("x"), START)
    lead(patient("b"), 14)
    queue_store.join("svc", "Clinic", 10, patient("b"), START)
    queue_store.serve_next("svc", START + timedelta(minutes=70))
    assert queue_store.current_for(patient("b")).position == 2
    assert heads_ups(queue_store, patient("b")) == []


def test_uses_the_services_current_duration(queue_store, patient, lead):
    queue_store.join("svc", "Clinic", 10, patient("a"), START)
    lead(patient("b"), 5)
    queue_store.join("svc", "Clinic", 10, patient("b"), START)
    assert heads_ups(queue_store, patient("b")) == []
    queue_store.services.update("svc", "Test svc", "Test service.", 5, "medium")
    queue_store.send_due_heads_ups("svc", START + timedelta(minutes=1))
    assert heads_ups(queue_store, patient("b"))[0].message.endswith("About 5 minutes left: time to head to the clinic.")


def test_falls_back_to_join_time_duration_when_the_service_is_archived(queue_store, patient):
    queue_store.join("svc", "Clinic", 10, patient("a"), START)
    queue_store.join("svc", "Clinic", 4, patient("b"), START)
    queue_store.join("svc", "Clinic", 4, patient("c"), START)
    queue_store.services.archive("svc")
    queue_store.leave(patient("a"), START + timedelta(minutes=1))
    # c is now position 2 and uses its join-time 4 minutes (inside the default 10).
    assert heads_ups(queue_store, patient("c"))[0].message.endswith("About 4 minutes left: time to head to the clinic.")


def test_missing_profile_uses_the_default_heads_up_time(queue_store, patient):
    queue_store.join("svc", "Clinic", 10, patient("a"), START)
    with queue_store.database.connect() as connection:
        connection.execute("DELETE FROM UserProfile WHERE email = 'b@x.edu'")
    queue_store.join("svc", "Clinic", 10, patient("b"), START)  # 10 minutes, default 10
    assert len(heads_ups(queue_store, patient("b"))) == 1


def test_changing_the_setting_rechecks_the_current_line(queue_store, patient, lead):
    for name in ("a", "b", "c"):
        queue_store.join("svc", "Clinic", 10, patient(name), START)
    queue_store.send_due_heads_ups("svc")
    assert heads_ups(queue_store, patient("c")) == []
    lead(patient("c"), 20)
    queue_store.send_due_heads_ups("svc")
    assert len(heads_ups(queue_store, patient("c"))) == 1


def test_recheck_ignores_services_without_a_queue_or_line(queue_store):
    queue_store.send_due_heads_ups("svc")  # no queue row yet
    queue_store.set_status("svc", "open")
    queue_store.send_due_heads_ups("svc")  # empty line
    with queue_store.database.connect() as connection:
        assert connection.execute("SELECT count(*) FROM Notification").fetchone()[0] == 0


# --- Once per entry -----------------------------------------------------------

def test_heads_up_is_sent_once_per_entry_through_later_changes(queue_store, patient):
    for name in ("a", "b", "c"):
        queue_store.join("svc", "Clinic", 10, patient(name), START)
    b = queue_store.current_for(patient("b"))
    c = queue_store.current_for(patient("c"))
    queue_store.set_priority("svc", c.id, "urgent")   # c to the front, b back to 3
    queue_store.set_priority("svc", c.id, "normal")   # and back again
    queue_store.leave(patient("a"))
    queue_store.serve_next("svc")
    queue_store.send_due_heads_ups("svc")
    for entry in (b, c):
        assert [row["event_key"] for row in heads_up_rows(queue_store, entry.id)] == [HEADS_UP_EVENT_KEY]


def test_restart_and_backfill_never_duplicate_the_heads_up(queue_store, patient, lead):
    queue_store.join("svc", "Clinic", 10, patient("a"), START)
    lead(patient("b"), 5)
    queue_store.join("svc", "Clinic", 10, patient("b"), START)  # joined at position 2, not yet due
    before = {name: queue_store.notifications.for_user(patient(name)) for name in ("a", "b")}
    for _ in range(2):
        reopened = QueueStore(queue_store.database.path)
        for name in ("a", "b"):
            assert reopened.notifications.for_user(patient(name)) == before[name]
    reopened.serve_next("svc")
    reopened.send_due_heads_ups("svc")
    assert len(heads_ups(QueueStore(queue_store.database.path), patient("b"))) == 1


def test_database_rejects_a_second_heads_up_for_the_same_entry(queue_store, patient):
    entry = queue_store.join("svc", "Clinic", 10, patient("a"), START)
    first = heads_ups(queue_store, patient("a"))[0]
    again = queue_store.notifications.add(
        user_id=entry.user_id, entry_id=entry.id, ticket=entry.ticket, service_id="svc", service_name="Clinic",
        kind="almost-ready", message="Duplicate", at=START, event_key=HEADS_UP_EVENT_KEY,
    )
    assert again == first
    assert len(heads_ups(queue_store, patient("a"))) == 1


def test_entry_alerted_by_the_old_position_rule_is_not_alerted_again(queue_store, patient):
    for name in ("a", "b", "c"):
        queue_store.join("svc", "Clinic", 10, patient(name), START)
    c = queue_store.current_for(patient("c"))
    # Saved before this feature: the fixed rule already told c to head over.
    queue_store.notifications.add(
        user_id=c.user_id, entry_id=c.id, ticket=c.ticket, service_id="svc", service_name="Clinic",
        kind="almost-ready", message="You're almost up. Head to the clinic now.", at=START,
        event_key=f"update:{uuid4()}",
    )
    queue_store.serve_next("svc")
    queue_store.serve_next("svc")
    assert [row["event_key"] for row in heads_up_rows(queue_store, c.id)] != [HEADS_UP_EVENT_KEY]
    assert len(heads_ups(queue_store, patient("c"))) == 1


def test_heads_up_rolls_back_with_a_failed_queue_change(queue_store, patient):
    queue_store.join("svc", "Clinic", 10, patient("a"), START)
    with queue_store.database.connect() as connection:
        connection.execute("CREATE TRIGGER reject_heads_up BEFORE INSERT ON Notification "
                           "WHEN NEW.event_key = 'heads-up' BEGIN SELECT RAISE(ABORT, 'Heads-up failed'); END")
    with pytest.raises(Exception, match="Heads-up failed"):
        queue_store.join("svc", "Clinic", 10, patient("b"), START)
    assert queue_store.current_for(patient("b")) is None
    assert queue_store.notifications.for_user(patient("b")) == []


# --- Matches what the patient sees --------------------------------------------

def test_heads_up_minutes_match_the_api_estimate(client):
    # Seeded Sick Visit: 4 waiting, 12 minutes each, so a new patient is 48 minutes away.
    student = users.get_by_email("student@university.edu")
    users.update_profile(student.id, "Demo Student", notify_lead_minutes=50)
    token = client.post("/api/auth/login", json={"email": student.email, "password": "Queue$mart1"}).json()["token"]
    joined = client.post("/api/queues/sick-visit/join", headers={"Authorization": f"Bearer {token}"}).json()
    [item] = heads_ups(queues, student.id)
    assert item.message == f"Sick Visit: About {joined['estimatedWaitMinutes']} minutes left: time to head to the clinic."
    assert joined["estimatedWaitMinutes"] == 48
