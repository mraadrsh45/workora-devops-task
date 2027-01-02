# Incident Review: Notes App — 12 November 2026

> **DevOps | Task 7: Logs, Monitoring and an Incident Review**  
> All timestamps are **IST (`+0530`)**. Every figure and timeline entry cites its source. Written blamelessly about systems and decisions, not individuals.

| Field | Value |
| --- | --- |
| **Author** | Aadarsh (`mraadrsh45`) |
| **Review Date** | 13 November 2026 |
| **Incident Window** | Thursday, 12 November 2026, `14:02–14:46` IST (**44 min**) |
| **Severity / Impact** | High — **36.9%** 5xx errors, **218 / 365** estimated users affected (**59.7%**) |
| **Resolution** | Rollback from `v2.4.0` to `v2.3.2` (`14:41–14:44` IST) |
| **Analysis Script** | [`log_analysis.py`](log_analysis.py) · Reproduction steps: [`README.md`](README.md) |

## At a Glance

| Duration | Error Rate (Incident vs Baseline) | Median Latency | p95 Latency | Estimated Users Affected | Time to Recover |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **44 min** | **36.9%** *(vs 0.5%)* | **956.5 ms** *(16.2×)* | **6,159 ms** *(31.0×)* | **218 / 365** *(59.7%)* | **8 min** *(after decision)* |

**Contents:** [1. Summary](#1-summary) · [2. Impact on users](#2-impact-on-users) · [3. Timeline](#3-timeline) · [4. Trigger and root cause](#4-trigger-and-root-cause) · [5. Detection](#5-detection) · [6. What went well](#6-what-went-well) · [7. What went badly](#7-what-went-badly) · [8. Where we got lucky](#8-where-we-got-lucky) · [9. Action items](#9-action-items) · [10. Alert rules](#10-alert-rules) · [11. Evidence](#11-evidence)

---

## 1. Summary

> [!IMPORTANT]
> On Thursday, 12 November 2026, between **14:02 and 14:46 IST** (44 minutes), **36.9%** of user requests to the notes app failed with HTTP 5xx errors (**316 of 856** requests) and p95 latency spiked from **199 ms to 6,159 ms**. Release **`v2.4.0`** (deploy started `13:58` IST) introduced a slow text search across notes while shrinking the database connection pool from **20 to 5**, exhausting the pool and forcing `/api/notes`, `/api/notes/ID`, and `/login` to fail at ~3 seconds while `/api/search` timed out at 10 seconds. Service recovered immediately after rolling back to **`v2.3.2`** (`14:41–14:44` IST; last incident error at `14:45:49` IST).

---

## 2. Impact on users

### Baseline vs. Incident Comparison

| Measure | Baseline (`13:02–14:02` IST) | Incident (`14:02–14:46` IST) | Change |
| --- | ---: | ---: | ---: |
| **Window duration** | 60 min | 44 min | — |
| **Requests** | 970 | 856 | — |
| **Errors (5xx)** | 5 | 316 | **63.2×** |
| **Error rate** | 0.5% | **36.9%** | **+36.4 pp** |
| **Median response time** | 59.0 ms | **956.5 ms** | **16.2×** |
| **95th percentile (p95)** | 199 ms | **6,159 ms** | **31.0×** |

*Source: `access.log`, excluding uptime monitor `192.0.2.10` (`2,880` requests over the day, all HTTP `200`).*

> [!NOTE]
> **Why median and p95 instead of average?** Median jumped **16.2×** (`59.0` → `956.5 ms`), showing most users were affected, while p95 jumped **31.0×** (`199` → `6,159 ms`), capturing the 10-second timeouts on search. Averages would hide the sharp clustering at ~3 s (pool wait timeout) and 10 s (load balancer timeout).

### User Experience & Scope

| Dimension | Detail |
| --- | --- |
| **How long users were affected** | **44 minutes** (`14:02–14:46` IST). Latency jumped first at `14:02` (p95 `205.2 ms` → `1,985.9 ms`); first HTTP `500` at `14:04:37`; final incident error at `14:45:49`; `0.0%` errors at `14:46`. |
| **Estimated users affected** | **218 of 365** unique non-monitor IP addresses (**59.7%**) saw at least one 5xx error, generating **590** of the 856 incident requests. *(1 IP = 1 estimated user per `README.txt`; shared networks/NAT can shift the exact headcount.)* |
| **What users saw** | The home page and static assets loaded normally, so the site appeared up. Signing in, loading/editing/deleting notes, and searching spun for ~3 s then failed (`500`), or hung for 10 s and timed out (`504`). **41 support tickets** arrived by `14:31` IST (`chat-timeline.txt`). |

### Failing vs. Working Paths (`14:02–14:46` IST)

#### Paths That Failed

| Route | Requests | 5xx Errors | Primary Status Codes | Median (ms) | p95 (ms) | Dependency |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| `/api/notes` | 324 | **192** | 192 × `500` | 2,955.5 | 3,178 | Database |
| `/api/notes/ID` | 132 | **73** | 72 × `500`, 1 × `502` | 2,925.0 | 3,167 | Database |
| `/login` | 57 | **37** | 35 × `500`, 2 × `502` | 2,964.0 | 3,179 | Database |
| `/api/search` | 110 | **14** | 11 × `504`, 2 × `502`, 1 × `500` | 5,521.0 | **10,000** | Database |

#### Paths That Kept Working

| Route | Requests | 5xx Errors | Status Codes | p95 (ms) | Dependency |
| --- | ---: | ---: | --- | ---: | --- |
| `/` | 90 | 0 | 90 × `200` | 45 | Static / template |
| `/static/app.js` | 62 | 0 | 27 × `200`, 35 × `304` | 8 | Static asset |
| `/static/style.css` | 62 | 0 | 28 × `200`, 34 × `304` | 7 | Static asset |
| `/favicon.ico` | 15 | 0 | 15 × `200` | 5 | Static asset |

*Unrelated scanner traffic: `/wp-login.php` returned `4 × HTTP 404`.*

### Failed Request Latency Clustering

| Route | Status | Count | Min (ms) | Median (ms) | p95 (ms) | Max (ms) | Interpretation |
| --- | :---: | ---: | ---: | ---: | ---: | ---: | --- |
| `/api/notes` | `500` | 192 | 2,901 | 3,053.5 | 3,186 | 3,199 | App error after ~3 s DB pool wait timeout |
| `/api/notes/ID` | `500` | 72 | 2,901 | 3,028.0 | 3,180 | 3,194 | App error after ~3 s DB pool wait timeout |
| `/login` | `500` | 35 | 2,927 | 3,070.0 | 3,180 | 3,190 | App error after ~3 s DB pool wait timeout |
| `/api/search` | `500` | 1 | 2,432 | 2,432.0 | 2,432 | 2,432 | Internal server error |
| `/api/search` | `504` | 11 | **10,000** | **10,000.0** | **10,000** | **10,000** | Load balancer gateway timeout (10 s limit) |
| `/api/notes/ID`, `/api/search`, `/login` | `502` | 5 | 6 | 13.0 | 19 | 20 | Brief restarts during `14:41–14:43` rollback |

*`500` (Internal Server Error) originates from the application failing internally; `504` (Gateway Timeout) originates from the load balancer aborting after its 10-second timeout (`README.txt`).*

---

## 3. Timeline

```mermaid
flowchart LR
    A["13:58\nv2.4.0 deploy starts"] --> B["14:02\nFirst user impact"]
    B -.-> R2["14:04\nProposed Rule 2"]
    B -.-> R1["14:07\nProposed Rule 1"]
    B --> C["14:09\nSupport bot alert"]
    C --> D["14:14\nOn-call engages"]
    D --> E["14:38\nRollback decision"]
    E --> F["14:41-14:44\nRollback to v2.3.2"]
    F --> G["14:46\nErrors at 0.0%"]
```

### Key Incident Intervals

| Moment | Time (IST) | Since First Impact (`14:02`) | Interval |
| --- | :---: | :---: | --- |
| **Users first affected** | `14:02` | 0 min | — |
| **The team noticed** | `14:09` / `14:14` | 7 min / 12 min | **Time to notice:** 7 min (support bot) · 12 min (on-call) |
| **The team decided to act** | `14:38` | 36 min | **Time to decide:** 29 min after bot · 24 min after on-call |
| **Users stopped seeing errors** | `14:46` | 44 min | **Time to recover:** 8 min after decision |
| **Total user impact** | `14:02–14:46` | **44 min** | **42 min** if measured from first HTTP `500` (`14:04`) |

### Chronological Event Log (All Sources, IST)

| Time | Event | Source |
| :---: | --- | --- |
| `13:58` | Deploy of `v2.4.0` starts (new note-text search; DB pool cut `20 → 5`). | `deploy-history.csv`, `chat-timeline.txt` |
| `13:59` | Brief `502` (`11 ms`) on `/api/notes/ID` at `13:59:57` during rollout restart. | `access.log` |
| `14:00` | Brief `502` (`7 ms`) on `/api/search` at `14:00:10` during rollout restart. | `access.log` |
| `14:02` | `v2.4.0` live on both servers; `/health` green. **First user impact:** `/api/search` slows (`1,457`, `3,220`, `864 ms`); minute p95 jumps `205.2 → 1,985.9 ms`. | `chat-timeline.txt`, `access.log` |
| `14:04` | First outage HTTP `500` on `/api/search` (`2,432 ms` at `14:04:37`). | `access.log` |
| `14:06` | Sustained `500`s start across DB-backed routes (`/api/notes`, `/api/notes/ID`, `/login`) at ~3 s. | `access.log` |
| `14:09` | Support bot flags 3 new tickets in 5 min: *"notes not loading"*. | `chat-timeline.txt` |
| `14:11` | Support reports users seeing the notes page spin and error. | `chat-timeline.txt` |
| `14:13` | Team checks `/` and `/health`; both report OK. | `chat-timeline.txt`, `access.log` |
| `14:14` | On-call begins investigating. | `chat-timeline.txt` |
| `14:16` | On-call sees elevated load balancer errors: `500`s on `/api/notes`, `504`s on `/api/search`. | `chat-timeline.txt` |
| `14:19` | DB CPU looks normal, but every connection in the app's pool is busy and queries wait. | `chat-timeline.txt` |
| `14:22` | Team checks hosting provider status page to rule out DB host outage. | `chat-timeline.txt` |
| `14:27` | Hosting provider status page confirmed clean. | `chat-timeline.txt` |
| `14:31` | Support reports **41 tickets**; minute p95 hits `10,000 ms` (`504` timeouts). | `chat-timeline.txt`, `access.log` |
| `14:32` | On-call approves public status page notice. | `chat-timeline.txt` |
| `14:33` | Release details confirmed in chat: `v2.4.0` cut pool `20 → 5` and search is slow for large note sets. | `chat-timeline.txt`, `deploy-history.csv` |
| `14:36` | On-call correlates `5–10 s` searches holding connections across the small pool. | `chat-timeline.txt`, `access.log` |
| `14:38` | Decision made to roll back to `v2.3.2` immediately and investigate afterwards. | `chat-timeline.txt` |
| `14:41` | Rollback `v2.4.0 → v2.3.2` starts. Brief `502` on `/api/notes/ID` (`14:41:32`). | `deploy-history.csv`, `chat-timeline.txt`, `access.log` |
| `14:42–14:43` | Four brief `502`s (`6–20 ms`) on `/login` and `/api/search` during restart. | `access.log` |
| `14:44` | Rollback finishes; `v2.3.2` live on both servers. | `chat-timeline.txt` |
| `14:45` | Final incident error (`500`, `2,975 ms`) on `/api/notes` at `14:45:49`. | `access.log` |
| `14:46` | Errors drop to **`0.0%`**, p95 returns to `213.1 ms`. **Users stop seeing errors.** | `access.log` |
| `14:47` | On-call confirms normal error rate and begins 15-min watch window. | `chat-timeline.txt` |
| `14:52` | Support confirms new tickets stopped; updates status page. | `chat-timeline.txt` |
| `15:05` | Incident closed; follow-up review scheduled; `v2.4.0` placed on hold. | `chat-timeline.txt` |

---

## 4. Trigger and root cause

```mermaid
flowchart TD
    T["Trigger: v2.4.0 deployed (13:58)"] --> C1["New note-text search\n(5-10 s slow queries)"]
    T --> C2["DB pool cut from 20 to 5"]
    C1 --> E["All 5 DB connections held"]
    C2 --> E
    E --> S1["/api/search hits 10 s LB timeout (504)"]
    E --> S2["/api/notes, /api/notes/ID, /login\nfail at ~3 s pool wait (500)"]
    H["/health skips DB check"] --> B["Uptime monitor stays 200 OK\nNo alert fires"]
```

| Item | Detail |
| --- | --- |
| **Trigger** *(what changed)* | Deployment of **`v2.4.0`** at `13:58` IST (`deploy-history.csv`), which bundled two unrelated changes: (1) new search across note text, and (2) reducing the DB connection pool from **20 to 5** to save memory. |
| **Root cause** *(why it hurt users)* | Slow search queries held DB connections for `5–10 s` (median `/api/search` jumped `140.5 → 5,521.0 ms`; 11 requests hit the `10,000 ms` `504` limit). With only 5 connections available, a handful of concurrent searches saturated the pool. Other DB-backed endpoints (`/api/notes`, `/api/notes/ID`, `/login`) queued, hit the ~3 s wait timeout (`299/300` HTTP `500`s fell in `2,901–3,199 ms`), and failed. Non-DB routes (`/`, `/static/*`, `/favicon.ico`, `/health`) stayed healthy (`3–46 ms`). |
| **Contributing factors** | 1. **Shallow `/health` check** — never acquired a DB connection.<br>2. **No symptom-based alerting** — relied on user tickets (`14:09–14:11`).<br>3. **Bundled changes** — search feature and pool reduction shipped together.<br>4. **No explicit rollback threshold** — decision took 24 min after on-call engaged. |
| **Why not caught pre-release** | No CI/staging performance test checked `/api/search` against a large notes dataset, and post-deploy verification relied on `/health` returning `200` within `4 ms`. |

### Five Whys

1. **Why did users see errors loading notes and signing in?** `/api/notes`, `/api/notes/ID`, and `/login` timed out waiting for a DB connection and returned `500` after ~3 s.
2. **Why were DB connections unavailable?** All 5 connections in the app's pool were occupied by slow `/api/search` queries taking `5–10 s`.
3. **Why did ~5 concurrent searches exhaust the app?** `v2.4.0` cut the pool from 20 to 5 while adding an unoptimized text search across notes.
4. **Why did both changes ship together without catching saturation?** Feature and infrastructure changes were bundled in one release with no large-dataset search test or pool-saturation metric.
5. **Why did the outage last 44 minutes?** There were no error-rate or p95 latency alerts, `/health` bypassed the database, and there was no pre-agreed rollback rule.

---

## 5. Detection

| Item | Detail |
| --- | --- |
| **How the team found out** | No automated alert fired. Users filed support tickets after `14:02–14:04`, the **support bot** alerted `#notes-app-ops` at **`14:09` IST** (3 tickets in 5 min), support escalated at `14:11`, and on-call engaged at `14:14` (`14:16` LB check confirmed `500`/`504` spike). |
| **What the uptime monitor saw** | Over 24 hours, `192.0.2.10` sent **`2,880`** `/health` checks (every 30 s): **`2,880` HTTP `200`**, **`0` errors**, median **`3.0 ms`**, max **`4 ms`**. During the `14:02–14:46` outage: **`88` requests**, all **`200`**, max **`4 ms`**. |
| **Why it missed the outage** | `/health` only checked process liveness and never acquired a DB connection or executed a query, leaving it blind to pool exhaustion. |

---

## 6. What went well

- **Fast rollback execution:** `14:38` decision → `14:41` start → `14:44` complete → `14:46` recovery (**8 min** decision-to-recovery).
- **Known-good version ready:** `v2.3.2` remained cleanly deployable for rollback (`deploy-history.csv`).
- **Clear incident communication:** `#notes-app-ops` tracked checks, ticket volume (41 by `14:31`), status page update (`14:32`), and recovery verification (`14:47–14:52`).
- **Support bot grouping:** Flagged the spike at `14:09`, 7 minutes after first user impact.

## 7. What went badly

- **No automated symptom alerts:** Detection depended on user tickets and manual dashboard inspection.
- **Misleading health check:** `/health` remained `200` (`≤4 ms`) throughout a 36.9% error-rate outage.
- **Bundled release changes:** New search logic and a 75% DB pool cut (`20 → 5`) shipped together.
- **Delayed rollback decision:** Rollback was decided 36 min after first impact (`14:02 → 14:38`), despite clear `500`/`504` evidence at `14:16`.

## 8. Where we got lucky

- **Non-DB routes stayed up:** `/`, `/static/app.js`, `/static/style.css`, and `/favicon.ico` kept returning `200`/`304`.
- **Business-hours incident:** On-call, support, and the release author were online during `14:00–15:00` IST.
- **Healthy database host:** DB CPU remained normal (`chat-timeline.txt` `14:19`); rolling back restored service with no data loss.

---

## 9. Action items

| # | Action | Type | Owner | By |
| :---: | --- | :---: | --- | :---: |
| 1 | Restore DB connection pool to `20` (or benchmark safe minimum) and add a statement timeout on `/api/search` so slow queries cannot hold connections indefinitely. | `prevent` | Backend / Meera | 18 Nov 2026 |
| 2 | Add automated regression and load tests for `/api/search` against a large notes dataset in CI/staging, gating releases on `p95 < 500 ms`. | `prevent` | Backend / Rohan | 20 Nov 2026 |
| 3 | Separate application features and DB/infra configuration changes into independent releases so each can roll back on its own. | `prevent` | Release eng / Rohan | 20 Nov 2026 |
| 4 | Deploy symptom-based alert Rules 1 and 2 (below), routing pages to `#notes-app-ops`. | `detect` | On-call & SRE / Meera | 19 Nov 2026 |
| 5 | Expose DB pool utilization metrics (active/idle/waiting) and add a `/ready` check that validates DB connectivity within a short timeout. | `detect` | Backend & SRE / Kunal | 25 Nov 2026 |
| 6 | Document an explicit rollback threshold (e.g. `>5%` 5xx for 5 min post-deploy) and rehearse the rollback runbook. | `respond` | On-call / Meera | 24 Nov 2026 |
| 7 | Set a status-page trigger: publish an initial update within 10 min of the first confirmed alert or ticket spike. | `respond` | Support / Aditi | 27 Nov 2026 |

---

## 10. Alert rules

Tested across the full 24-hour user log (`14,639` requests, monitor `192.0.2.10` excluded) in [`log_analysis.py`](log_analysis.py).

| Rule | Condition (Signal, Threshold & Window) | First Fire | Earlier Than Team? | False Positives? | Sent To |
| :---: | --- | :---: | --- | :---: | --- |
| **1** | **5xx error rate `> 5%`** over a **5-min rolling window**, with **`≥ 30` requests** *(filters quiet night blips like 1/4 errors at `01:45`)* | **`14:07` IST** *(last: `14:49`, 43 min active)* | **2 min** before bot (`14:09`) · **7 min** before on-call (`14:14`) | **No** (`None` before `13:58` & after `14:55`) | On-call (`#notes-app-ops`) |
| **2** | **1-min p95 latency `> 1,000 ms`**, held for **3 consecutive minutes** (`held_for`) | **`14:04` IST** *(last: `14:45`, 42 min active)* | **5 min** before bot (`14:09`) · **10 min** before on-call (`14:14`) | **No** (max non-incident p95: `811.6 ms` at `06:43`) | On-call (`#notes-app-ops`) |

---

## 11. Evidence

| Artifact | Location |
| --- | --- |
| **Charts** | [`chart-day.png`](chart-day.png) (full day, IST, monitor excluded) · [`chart-incident.png`](chart-incident.png) (`13:30–15:30` IST with deploy markers) |
| **Reproducible analysis** | [`log_analysis.py`](log_analysis.py) · [`requirements.txt`](requirements.txt) · [`README.md`](README.md) |
| **Primary sources (Task 7 kit)** | `incident-pack/access.log` (17,519 lines, 0 unreadable), `incident-pack/deploy-history.csv`, `incident-pack/chat-timeline.txt`, `incident-pack/README.txt` |

### Full-Day Traffic, Errors & p95 Latency (IST, Monitor Excluded)

![Full day chart](chart-day.png)

### Incident Window (`13:30–15:30` IST) with Deploy Markers

![Incident window chart](chart-incident.png)
