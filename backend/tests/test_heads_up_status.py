"""headsUpSent on queue entries: the patient screens show "Almost ready" exactly when the
"time to head to the clinic" notification has been sent (smart notification timing)."""

from app.auth.store import users
from app.queue_store import queues


def sign_in(client, email):
    response = client.post("/api/auth/login", json={"email": email, "password": "Queue$mart1"})
    return {"Authorization": f"Bearer {response.json()['token']}"}


def was_notified(user_id):
    return any(item.kind == "almost-ready" for item in queues.notifications.for_user(user_id))


def test_heads_up_sent_matches_the_notification_at_every_step(client):
    # Seeded Sick Visit: 4 waiting at 12 minutes each, so the student joins about 48 minutes away.
    student = users.get_by_email("student@university.edu")
    users.update_profile(student.id, "Demo Student", notify_lead_minutes=30)
    patient, admin = sign_in(client, student.email), sign_in(client, "admin@university.edu")
    entry = client.post("/api/queues/sick-visit/join", headers=patient).json()
    seen = [entry["headsUpSent"]]

    while entry["position"] != 1:
        client.post("/api/queues/sick-visit/serve-next", headers=admin)
        entry = client.get("/api/queues/me", headers=patient).json()
        # The flag is never ahead of or behind the notification itself.
        assert entry["headsUpSent"] is was_notified(student.id)
        seen.append(entry["headsUpSent"])

    # Off while the estimate is above 30 minutes, then on once the heads-up is sent, and it stays on.
    assert seen[0] is False
    assert seen[-1] is True
    assert seen == sorted(seen)


def test_admin_queue_view_flags_each_waiting_patient(client):
    admin = sign_in(client, "admin@university.edu")

    line = client.get("/api/queues/sick-visit", headers=admin).json()

    # With the default 10-minute heads-up, only the patient at the front (estimate 0) qualifies.
    assert [patient["headsUpSent"] for patient in line] == [True, False, False, False]
    assert all(patient["headsUpSent"] is was_notified(queues.get(patient["id"]).user_id) for patient in line)


def test_served_entry_keeps_its_flag(client):
    admin = sign_in(client, "admin@university.edu")

    served = client.post("/api/queues/sick-visit/serve-next", headers=admin).json()["served"]

    assert served["status"] == "served"
    assert served["headsUpSent"] is True


def test_heads_up_sent_lookup_handles_empty_and_unknown_ids():
    assert queues.heads_up_sent([]) == set()
    assert queues.heads_up_sent(["not-an-entry", "' OR 1=1 --"]) == set()
