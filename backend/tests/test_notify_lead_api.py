"""Smart notification timing through the profile API: GET/PUT /api/auth/profile and register."""

import pytest

from app.auth.store import users
from app.queue_store import queues


def sign_in(client, email="student@university.edu"):
    response = client.post("/api/auth/login", json={"email": email, "password": "Queue$mart1"})
    return {"Authorization": f"Bearer {response.json()['token']}"}


def heads_ups(user_id):
    return [item for item in queues.notifications.for_user(user_id) if item.kind == "almost-ready"]


def test_profile_shows_the_default_heads_up_time(client):
    assert client.get("/api/auth/profile", headers=sign_in(client)).json()["notify_lead_minutes"] == 10


def test_profile_update_saves_the_setting_across_sessions(client):
    response = client.put("/api/auth/profile", headers=sign_in(client),
                          json={"full_name": "Demo Student", "notify_lead_minutes": 25})
    assert response.status_code == 200
    assert response.json()["notify_lead_minutes"] == 25
    assert client.get("/api/auth/profile", headers=sign_in(client)).json()["notify_lead_minutes"] == 25


def test_omitting_the_setting_keeps_the_saved_value(client):
    headers = sign_in(client)
    client.put("/api/auth/profile", headers=headers, json={"full_name": "Demo Student", "notify_lead_minutes": 5})
    response = client.put("/api/auth/profile", headers=headers, json={"full_name": "Renamed"})
    assert response.json()["notify_lead_minutes"] == 5


def test_setting_is_per_user(client):
    client.put("/api/auth/profile", headers=sign_in(client),
               json={"full_name": "Demo Student", "notify_lead_minutes": 45})
    admin = client.get("/api/auth/profile", headers=sign_in(client, "admin@university.edu")).json()
    assert admin["notify_lead_minutes"] == 10


def test_registration_accepts_a_heads_up_time(client):
    response = client.post("/api/auth/register", json={
        "email": "walker@university.edu", "password": "Queue$mart1", "full_name": "Walker",
        "notify_lead_minutes": 15,
    })
    assert response.status_code == 201
    headers = {"Authorization": f"Bearer {response.json()['token']}"}
    assert client.get("/api/auth/profile", headers=headers).json()["notify_lead_minutes"] == 15


@pytest.mark.parametrize("path", ["/api/auth/profile", "/api/auth/register"])
@pytest.mark.parametrize(("value", "message"), [
    (0, "Choose a heads-up time between 1 and 60 minutes."),
    (61, "Choose a heads-up time between 1 and 60 minutes."),
    (-10, "Choose a heads-up time between 1 and 60 minutes."),
    (None, "Choose a heads-up time between 1 and 60 minutes."),
    ("10", "Must be a whole number."),
    (10.5, "Must be a whole number."),
    (10.0, "Must be a whole number."),
    (True, "Must be a whole number."),
    ([10], "Must be a whole number."),
])
def test_invalid_settings_are_rejected_with_field_errors(client, path, value, message):
    headers = sign_in(client)
    before = client.get("/api/auth/profile", headers=headers).json()
    body = {"full_name": "Demo Student", "notify_lead_minutes": value}
    if path.endswith("register"):
        body.update(email="invalid.lead@university.edu", password="Queue$mart1")
        response = client.post(path, json=body)
        assert users.get_by_email(body["email"]) is None
    else:
        response = client.put(path, headers=headers, json=body)
    assert response.status_code == 422
    assert response.json() == {"detail": "Please fix the highlighted fields.",
                               "errors": {"notify_lead_minutes": message}}
    assert client.get("/api/auth/profile", headers=headers).json() == before


@pytest.mark.parametrize("value", [1, 60])
def test_range_boundaries_are_accepted(client, value):
    response = client.put("/api/auth/profile", headers=sign_in(client),
                          json={"full_name": "Demo Student", "notify_lead_minutes": value})
    assert response.status_code == 200
    assert response.json()["notify_lead_minutes"] == value


def test_raising_the_setting_while_waiting_sends_a_due_heads_up(client):
    # Seeded Sick Visit has 4 patients at 12 minutes each: the student is 48 minutes away.
    headers = sign_in(client)
    student = users.get_by_email("student@university.edu").id
    client.post("/api/queues/sick-visit/join", headers=headers)
    assert heads_ups(student) == []
    client.put("/api/auth/profile", headers=headers, json={"full_name": "Demo Student", "notify_lead_minutes": 50})
    [item] = heads_ups(student)
    assert item.message == "Sick Visit: About 48 minutes left: time to head to the clinic."
    # Saving again doesn't send a second one.
    client.put("/api/auth/profile", headers=headers, json={"full_name": "Demo Student", "notify_lead_minutes": 60})
    assert len(heads_ups(student)) == 1


def test_profile_update_without_a_waiting_entry_sends_nothing(client):
    headers = sign_in(client)
    student = users.get_by_email("student@university.edu").id
    client.post("/api/queues/sick-visit/join", headers=headers)  # 48 minutes away
    client.delete("/api/queues/me", headers=headers)
    client.put("/api/auth/profile", headers=headers, json={"full_name": "Demo Student", "notify_lead_minutes": 60})
    assert heads_ups(student) == []


def test_shorter_service_duration_sends_due_heads_ups(client):
    # Seeded Sick Visit: casey.kim is position 2 (12 minutes), outside the default 10.
    casey = users.get_by_email("casey.kim@university.edu").id
    assert heads_ups(casey) == []
    response = client.put("/api/services/sick-visit", headers=sign_in(client, "admin@university.edu"), json={
        "name": "Sick Visit", "description": "Meet with clinic staff about a new health concern.",
        "expectedDurationMinutes": 8, "priority": "high",
    })
    assert response.status_code == 200
    assert heads_ups(casey)[0].message == "Sick Visit: About 8 minutes left: time to head to the clinic."
