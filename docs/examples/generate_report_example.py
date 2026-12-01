"""Generate and verify the assignment's CSV example without touching local app data.

From the repository root:
    backend/.venv/Scripts/python docs/examples/generate_report_example.py
"""

import csv
import io
import json
import os
from datetime import UTC, datetime
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "backend"))
    with TemporaryDirectory(prefix="queuesmart-report-example-") as directory:
        # Set before importing the app, whose stores initialize on import.
        os.environ["QUEUESMART_DATABASE_PATH"] = str(Path(directory) / "example.sqlite3")
        from fastapi.testclient import TestClient
        from app.demo_activity import add_demo_activity
        from app.main import app
        from app.queue_store import queues

        count = add_demo_activity(queues, days=14, now=datetime(2026, 12, 1, 18, tzinfo=UTC), seed=2026)
        filters = {"start": "2026-11-17", "end": "2026-11-30", "tzOffset": 360}
        with TestClient(app) as client:
            login = client.post("/api/auth/login", json={"email": "admin@university.edu", "password": "Queue$mart1"})
            assert login.status_code == 200
            headers = {"Authorization": f"Bearer {login.json()['token']}"}
            result = client.get("/api/reports", params=filters, headers=headers)
            assert result.status_code == 200
            report = result.json()
            response = client.get("/api/reports/export", params={**filters, "format": "csv"}, headers=headers)
            assert response.status_code == 200
            assert response.headers["content-type"].startswith("text/csv")
            assert "attachment" in response.headers["content-disposition"]
            assert client.get("/api/reports/export", params={"format": "csv"}).status_code == 401
            student = client.post("/api/auth/login", json={"email": "student@university.edu", "password": "Queue$mart1"})
            assert student.status_code == 200
            assert client.get("/api/reports/export", params={"format": "csv"}, headers={
                "Authorization": f"Bearer {student.json()['token']}"
            }).status_code == 403

        rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
        assert rows[0] == ["QueueSmart report"]
        sections = {name: rows.index([name]) for name in ("Summary", "Services", "Patients", "Visits")}
        summary = dict(row for row in rows[sections["Summary"] + 2:sections["Services"] - 1])
        visits = [
            dict(zip(rows[sections["Visits"] + 1], row)) for row in rows[sections["Visits"] + 2:] if row
        ]
        served = [visit for visit in visits if visit["Outcome"] == "Served"]
        assert len(visits) == count == report["summary"]["totalVisits"] == int(summary["Total visits"])
        assert len(served) == report["summary"]["served"] == int(summary["Patients served"])
        assert len(visits) - len(served) == int(summary["Left the queue"])
        assert len({visit["Email"] for visit in visits}) == int(summary["Unique patients"])
        assert round(sum(int(visit["Waited (min)"]) for visit in served) / len(served), 1) == float(summary["Average wait, served (min)"])
        assert all(visit["Email"].startswith("demo.") for visit in visits)
        output = Path(__file__).with_name("queuesmart-report-example.csv")
        output.write_bytes(response.content)
        assert list(csv.reader(io.StringIO(output.read_text(encoding="utf-8-sig")))) == rows
        print(json.dumps({"file": str(output), "summary": report["summary"], "services": len(report["services"]), "patients": len(report["patients"]), "checks": "CSV totals and admin-only access passed"}, indent=2))


if __name__ == "__main__":
    main()
