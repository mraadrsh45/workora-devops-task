# Incident Review & Monitoring Analysis (Task 7)

This directory contains the reproducible log analysis, generated charts, and blameless incident review for the **12 November 2026** notes app outage (Workora DevOps Internship, Task 7 of 7).

## Contents

| File | Description |
| --- | --- |
| [`log_analysis.py`](log_analysis.py) | Completed Python analysis script (all 7 TODOs implemented). |
| [`requirements.txt`](requirements.txt) | Python dependencies (`pandas>=2.2`, `matplotlib>=3.8`). |
| [`chart-day.png`](chart-day.png) | Full-day requests/min, 5xx error rate, and p95 latency (IST, monitor excluded). |
| [`chart-incident.png`](chart-incident.png) | Zoomed `13:30`–`15:30` IST chart with `v2.4.0` and `v2.3.2` deploy markers. |
| [`review.md`](review.md) | Full blameless incident review following `2-incident-review-template.docx`. |

## Evidence Sources

All analysis is derived strictly from the supplied Task 7 incident pack (not committed to keep the repo lightweight):

- `incident-pack/access.log` — 17,519 HTTP requests on Thursday, 12 November 2026 (`+0530` IST).
- `incident-pack/deploy-history.csv` — deployments from 9–12 November 2026.
- `incident-pack/chat-timeline.txt` — `#notes-app-ops` team chat (`13:58`–`15:05` IST).
- `incident-pack/README.txt` — Combined Log Format spec, 10 s LB timeout, monitor IP `192.0.2.10`.

## Setup & Reproduction

```powershell
python -m venv .venv
# Windows PowerShell (if script execution is blocked):
Set-ExecutionPolicy -Scope Process Bypass
.venv\Scripts\activate
python -m pip install -r requirements.txt
python log_analysis.py <path-to-incident-pack>/access.log
```

Place `deploy-history.csv` in the same folder as `access.log` so deploy markers are overlaid on `chart-incident.png`.

## Key Results Summary

- **Lines parsed:** `17,519` read; `0` unreadable.
- **Uptime monitor (`192.0.2.10`, `/health`):** `2,880` requests, `2,880` HTTP `200`, `0` errors, slowest `4 ms` (excluded from user metrics).
- **Real user requests:** `14,639`.
- **Baseline window (`13:02`–`14:02` IST):** `970` requests, `5` errors (`0.5%`), median `59.0 ms`, p95 `199 ms`.
- **Incident window (`14:02`–`14:46` IST, 44 min):** `856` requests, `316` errors (`36.9%`), median `956.5 ms`, p95 `6,159 ms`.
- **Estimated affected users:** `218` of `365` unique non-monitor IPs (`59.7%`), generating `590` requests.
- **Trigger:** Release `v2.4.0` deployed at `13:58` IST (new note-text search + DB pool cut from 20 to 5).
- **Root cause:** Slow search queries (`5–10 s`) exhausted the reduced 5-connection DB pool, causing `/api/notes`, `/api/notes/ID`, and `/login` to fail with HTTP `500` at ~3 s and `/api/search` to hit the `10 s` LB timeout (`504`).
- **Recovery:** Rolled back to `v2.3.2` (`14:41`–`14:44` IST); errors returned to `0.0%` at `14:46` IST.

## Tested Alert Rules

| Rule | Condition | First fire (IST) | False positives |
| --- | --- | --- | --- |
| Rule 1 | 5xx error rate > 5% over 5-min rolling window (min 30 reqs) | `14:07` | 0 (none before `13:58` or after `14:55`) |
| Rule 2 | 1-min p95 > 1,000 ms held for 3 consecutive minutes | `14:04` | 0 (none before `13:58` or after `14:55`) |
