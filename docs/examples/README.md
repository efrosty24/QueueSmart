# Generated report example

[Open the example CSV](queuesmart-report-example.csv). This is an actual response from QueueSmart's existing `GET /api/reports/export?format=csv` endpoint, generated using fictional clinic activity in a separate temporary SQLite database. No personal data from the running application was used.

## How the report was generated

The included [generation script](generate_report_example.py) starts the existing FastAPI application in-process with `TestClient`, creates the application's standard demo services and waiting patients, and uses `app.demo_activity.add_demo_activity()` to add two weeks of fictional completed visits. It signs in as the seeded demo administrator and downloads the CSV through the authenticated export route. The same export route is called by the Reports page's **Download CSV** button.

The example uses these filters:

| Filter | Value |
| --- | --- |
| Date range | November 17–30, 2026, inclusive |
| Service | All services |
| Display time zone | UTC−06:00 (`tzOffset=360`) |
| Historical activity | 14 prior calendar days, weekdays only; random seed `2026` |

Dates filter visits by when the patient joined the queue. The CSV's Generated field records the export time, which is separate from the activity date range. The demo activity helper creates clinic-hour timestamps in the generating computer's local time zone; the export then displays them using the selected UTC−06:00 offset. Regenerating on a computer in another time zone can therefore shift displayed visit hours and the busiest-hour statistic.

To regenerate the file from the repository root after installing the backend development requirements:

```powershell
.\backend\.venv\Scripts\python.exe docs/examples/generate_report_example.py
```

For macOS/Linux, use `backend/.venv/bin/python docs/examples/generate_report_example.py`. The script selects a temporary database before importing the app and removes that database when finished. It overwrites only the example CSV; it does not change the running application's database.

To generate a report using the website, sign in as an administrator, open **Reports**, choose dates and an optional service, then select **Download CSV** or **Download PDF**. Your downloaded report reflects your application's saved data and selected filters, so it may differ from this fictional example.

## What the example includes

The CSV uses the application's existing four-section layout:

- **Summary:** total visits, patients served, patients who left, unique patients, served rate, average/longest served wait, busiest join hour and patients waiting now.
- **Services:** service names, availability, priority, expected duration, current waiting count and historical activity statistics.
- **Patients:** fictional names and emails, visit counts, outcomes, average served wait, first/last visit and services used.
- **Visits:** tickets, patient identity, service, join/finish timestamps, outcome and elapsed wait for every completed visit in the selected range.

The saved example contains **168 visits: 146 served and 22 left**, from **12 fictional patients** across **4 services**. The average served wait is **14.3 minutes**, the longest served wait is **35 minutes**, and the served rate is **86.9%**. Average and longest wait include served visits only. The **6 waiting now** are the separate seeded active patients at export time; this live count is not limited to the historical date range and is not part of the 168 finished visits.

The CSV can be opened in Excel or another spreadsheet application. It contains stacked report sections, rather than one flat table. The application writes a UTF-8 byte-order mark for Excel compatibility and escapes potentially formula-like user-entered text.

## Who can access it

The Reports page and both report API routes require an administrator session. Signed-out API requests receive `401`; authenticated student/patient accounts receive `403`. Administrators can view the report and download CSV or PDF. The repository example is intentionally shareable because every patient in it is fictional.

## Verification performed

The generation script checks successful administrator login and export, CSV response headers, and both access-denial cases. It parses the saved CSV and independently reconciles its total visits, served/left counts, unique patients and average served wait against its visit rows and the JSON report response. It also confirms all exported visit emails belong to the fictional `demo.*` accounts.
