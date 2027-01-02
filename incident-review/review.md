# Incident review: notes app, 12 November 2026

DevOps | Task 7: Logs, Monitoring and an Incident Review  
*All times are IST (`+0530`). Every number and timeline line cites its evidence source. Written blamelessly about systems and decisions, not people.*

| Item | Entry |
| --- | --- |
| Author | Aadarsh (`mraadrsh45`) |
| Date of this review | 13 November 2026 |
| Link to analysis | [`incident-review/log_analysis.py`](log_analysis.py) (see [`README.md`](README.md) to reproduce) |

---

## 1. Summary

On Thursday, 12 November 2026, between **14:02 and 14:46 IST** (44 minutes), **36.9%** of user requests to the notes app failed with HTTP 5xx errors (316 of 856 requests) and p95 latency spiked from **199 ms to 6,159 ms**. Release **v2.4.0** (deployed starting at 13:58 IST) introduced a slow text search across notes while shrinking the database connection pool from 20 to 5, causing search queries to saturate the pool and force `/api/notes`, `/api/notes/ID`, and `/login` to fail at ~3 seconds while `/api/search` timed out at 10 seconds. Service recovered immediately after rolling back to **v2.3.2** (rollback started at 14:41 IST, finished at 14:44 IST; last incident error at 14:45:49 IST).

---

## 2. Impact on users

| Measure | Baseline | Incident |
| --- | --- | --- |
| Window (from, to) | 13:02–14:02 IST (60 min) | 14:02–14:46 IST (44 min) |
| Requests | 970 | 856 |
| Errors (5xx) | 5 | 316 |
| Error rate | 0.5% | 36.9% |
| Median response time | 59.0 ms | 956.5 ms |
| 95th percentile response time | 199 ms | 6,159 ms |

*Source: `access.log`, excluding uptime monitor `192.0.2.10` (2,880 requests over the day, all HTTP 200).*

| Item | Entry |
| --- | --- |
| How long users were affected | **44 minutes** (`14:02`–`14:46` IST). Latency jumped first at `14:02` (p95 from `205.2 ms` at `14:01` to `1,985.9 ms` at `14:02`); the first HTTP 500 occurred at `14:04:37`; the final incident error occurred at `14:45:49`. Error rate returned to `0.0%` at `14:46`. |
| IP addresses affected, out of how many | **218 of 365** unique non-monitor IP addresses (**59.7%**) experienced at least one 5xx error. Those 218 affected IPs made **590** of the 856 incident requests. *(Estimate: each unique IP is counted as one user per `README.txt`; shared networks/NAT can make the true number of individuals higher or lower.)* |
| Paths that failed, with their status codes | `/api/notes` (192 × HTTP `500`, out of 324 requests; median `2,955.5 ms`, p95 `3,178 ms`), `/api/notes/ID` (72 × HTTP `500` and 1 × HTTP `502`, out of 132; median `2,925.0 ms`, p95 `3,167 ms`), `/login` (35 × HTTP `500` and 2 × HTTP `502`, out of 57; median `2,964.0 ms`, p95 `3,179 ms`), `/api/search` (11 × HTTP `504`, 2 × HTTP `502`, and 1 × HTTP `500`, out of 110; median `5,521.0 ms`, p95 `10,000 ms`). |
| Paths that kept working | `/` (90 requests, 0 errors, p95 `45 ms`), `/static/app.js` (62 requests, 0 errors, p95 `8 ms`), `/static/style.css` (62 requests, 0 errors, p95 `7 ms`), `/favicon.ico` (15 requests, 0 errors, p95 `5 ms`). (`/wp-login.php` returned 4 × HTTP `404` scanner traffic, unrelated to the app.) |
| What users saw | Static assets and the home page loaded normally, so the site appeared online. Once users tried to sign in, load notes, open/edit/delete a note, or search, pages spun for ~3 seconds and returned server errors (`500`), or hung for 10 seconds on search and timed out (`504`). Support received 41 tickets by `14:31` IST (`chat-timeline.txt`). |

### Why median and p95 matter

During the incident, median latency jumped **16.2×** (`59.0 ms` → `956.5 ms`), showing that over half of all requests were severely degraded. Meanwhile p95 latency jumped **31.0×** (`199 ms` → `6,159 ms`), showing the severe tail latency and 10-second timeouts felt by users searching notes. Relying on averages alone would mask the sharp clustering at 3 seconds (pool wait timeout) and 10 seconds (load balancer timeout).

### Failed request latency breakdown (14:02–14:46 IST)

| Route | Status | Count | Min (ms) | Median (ms) | p95 (ms) | Max (ms) | Meaning |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `/api/notes` | 500 | 192 | 2,901 | 3,053.5 | 3,186 | 3,199 | Internal server error after ~3 s pool wait |
| `/api/notes/ID` | 500 | 72 | 2,901 | 3,028.0 | 3,180 | 3,194 | Internal server error after ~3 s pool wait |
| `/login` | 500 | 35 | 2,927 | 3,070.0 | 3,180 | 3,190 | Internal server error after ~3 s pool wait |
| `/api/search` | 500 | 1 | 2,432 | 2,432.0 | 2,432 | 2,432 | Internal server error |
| `/api/search` | 504 | 11 | 10,000 | 10,000.0 | 10,000 | 10,000 | Load balancer gateway timeout at 10 s |
| `/api/notes/ID`, `/api/search`, `/login` | 502 | 5 | 6 | 13.0 | 19 | 20 | Brief restarts during `14:41`–`14:43` rollback |

HTTP `500` (Internal Server Error) means the application itself returned a failure — here, waiting ~3 seconds for a database connection before giving up. HTTP `504` (Gateway Timeout) means the load balancer gave up waiting for the application after its 10-second timeout (`README.txt`), which happened exclusively on `/api/search`.

---

## 3. Timeline

All times are IST (`+0530`) on Thursday, 12 November 2026.

| Time | What happened | Source |
| --- | --- | --- |
| 13:58 | Deployment of `v2.4.0` starts (new note-text search; DB connection pool changed from 20 to 5). | `deploy-history.csv`, `chat-timeline.txt` |
| 13:59 | Brief `502` (11 ms) on `/api/notes/ID` at `13:59:57` during rollout restart. | `access.log` |
| 14:00 | Brief `502` (7 ms) on `/api/search` at `14:00:10` during rollout restart. | `access.log` |
| 14:02 | `v2.4.0` is live on both servers; `/health` checks are green. **First user impact:** `/api/search` slows sharply (`1,457 ms`, `3,220 ms`, `864 ms`), pushing minute p95 from `205.2 ms` (`14:01`) to `1,985.9 ms`. | `chat-timeline.txt`, `access.log` |
| 14:04 | First HTTP `500` error during the outage on `/api/search` (`2,432 ms` at `14:04:37`). | `access.log` |
| 14:06 | Sustained `500` errors begin across database-backed routes (`/api/notes`, `/api/notes/ID`, `/login`) at ~3,000 ms. | `access.log` |
| 14:09 | Support bot posts: 3 new tickets in 5 minutes with subject "notes not loading". | `chat-timeline.txt` |
| 14:11 | Support reports multiple users seeing the notes page spin and fail. | `chat-timeline.txt` |
| 14:13 | Team checks home page (`/`) and `/health`; both report OK. | `chat-timeline.txt`, `access.log` |
| 14:14 | On-call begins investigating. | `chat-timeline.txt` |
| 14:16 | On-call confirms elevated load balancer errors: mostly `500`s on `/api/notes` and `504`s on `/api/search`. | `chat-timeline.txt` |
| 14:19 | On-call observes normal DB CPU, but every connection in the app's pool is busy and queries are waiting. | `chat-timeline.txt` |
| 14:22 | Team checks the hosting provider's status page to rule out a DB host issue. | `chat-timeline.txt` |
| 14:27 | Hosting provider status page confirmed clean (no provider outage). | `chat-timeline.txt` |
| 14:31 | Support reports 41 tickets and asks whether to update the status page. p95 hits `10,000 ms` (`504` timeouts). | `chat-timeline.txt`, `access.log` |
| 14:32 | On-call approves public status page update. | `chat-timeline.txt` |
| 14:33 | Release context shared in chat: `v2.4.0` cut the DB connection pool from 20 to 5, and the new search query is slow for users with many notes. | `chat-timeline.txt`, `deploy-history.csv` |
| 14:36 | On-call correlates slow `5–10 s` search requests holding connections across the small pool. | `chat-timeline.txt`, `access.log` |
| 14:38 | Decision made to roll back to `v2.3.2` immediately and investigate afterwards. | `chat-timeline.txt` |
| 14:41 | Rollback from `v2.4.0` to `v2.3.2` starts. Brief `502` on `/api/notes/ID` (`14:41:32`). | `deploy-history.csv`, `chat-timeline.txt`, `access.log` |
| 14:42–14:43 | Four brief `502`s (`6–20 ms`) on `/login` and `/api/search` as servers switch back to `v2.3.2`. | `access.log` |
| 14:44 | Rollback finishes; `v2.3.2` is live on both servers. | `chat-timeline.txt` |
| 14:45 | Final incident error (`500`, `2,975 ms`) on `/api/notes` at `14:45:49`. | `access.log` |
| 14:46 | Error rate drops to `0.0%` and p95 latency returns to `213.1 ms`. **Users stop seeing errors.** | `access.log` |
| 14:47 | On-call confirms error rate is back to normal and continues watching for 15 minutes. | `chat-timeline.txt` |
| 14:52 | Support confirms new tickets stopped and updates status page. | `chat-timeline.txt` |
| 15:05 | Incident closed; follow-up review scheduled. `v2.4.0` hold placed. | `chat-timeline.txt` |

### Key incident intervals

| Moment | Time (IST) | Minutes since users first affected (`14:02`) | Interval |
| --- | --- | --- | --- |
| **Users first affected** | `14:02` | 0 min | — |
| **The team noticed** | `14:09` (support bot) / `14:14` (on-call engaged) | 7 min (bot) / 12 min (on-call) | **Time to notice:** 7 min to support bot, 12 min to on-call |
| **The team decided to act** | `14:38` (rollback decision) | 36 min | **Time to decide:** 29 min after support bot (24 min after on-call engaged) |
| **Users stopped seeing errors** | `14:46` (`0.0%` errors, p95 `213 ms`) | 44 min | **Time to recover:** 8 min after rollback decision |
| **Total user impact** | `14:02`–`14:46` | 44 min | **Total user impact:** 44 minutes |

*Note: `14:02` is when `access.log` first shows abnormal latency (p95 jumps nearly 10× from `205.2 ms` to `1,985.9 ms` immediately as `v2.4.0` goes live). If measured from the first HTTP `500` (`14:04`), user impact spanned 42 minutes.*

---

## 4. Trigger and root cause

| Item | Entry |
| --- | --- |
| **Trigger: what changed** | Deployment of release **`v2.4.0`** at `13:58` IST (`deploy-history.csv`), which bundled two unrelated changes: (1) a new search across note text, and (2) reducing the database connection pool size from **20 to 5** to save memory. |
| **Root cause: why that change hurt users, with the evidence** | The new search query held database connections for 5–10 seconds (median `/api/search` jumped from `140.5 ms` to `5,521.0 ms`; 11 requests hit the `10,000 ms` load balancer `504` timeout). Because `v2.4.0` also reduced the pool from 20 to 5 connections, a few concurrent searches exhausted all available connections. Every other database-backed endpoint (`/api/notes`, `/api/notes/ID`, `/login`) queued for a connection, hit the app's ~3-second wait timeout (299 of 300 `500`s fell between `2,901 ms` and `3,199 ms`), and returned HTTP `500`. Non-DB routes (`/`, `/static/*`, `/favicon.ico`, `/health`) continued returning `200`/`304` in `3–46 ms`. |
| **Contributing factors** | 1. **Shallow health check:** `/health` did not check database pool availability or run a query, so the uptime monitor reported 100% green (`200`, max `4 ms`) throughout the entire outage.<br>2. **No symptom-based alerting:** Detection depended on users filing support tickets (`14:09`–`14:11`) rather than automated error-rate or p95 latency alerts.<br>3. **Bundled changes:** Shipping a new query and a DB pool reduction in the same release amplified the failure and delayed isolation.<br>4. **No explicit rollback threshold:** On-call waited until `14:38` (24 min after engaging) to decide on rollback, while confirming DB host health and release notes. |
| **Why it was not caught before the release** | The release process lacked both a realistic search performance test against a large dataset of notes and automated canary/synthetic checks on DB-backed API endpoints. Because `/health` returned `200` within `4 ms`, post-deploy checks reported the rollout as successful. |

### Five Whys

1. **Why did users see errors loading notes and signing in?** Because `/api/notes`, `/api/notes/ID`, and `/login` timed out waiting for a database connection and returned HTTP `500` after ~3 seconds.
2. **Why were database connections unavailable?** Because all 5 connections in the app's pool were occupied by slow `/api/search` queries taking 5–10 seconds each.
3. **Why did only 5 concurrent searches exhaust the app?** Because `v2.4.0` reduced the connection pool from 20 to 5 while simultaneously introducing an unindexed/slow search across note text.
4. **Why did both changes ship without catching the saturation?** Because two independent changes were bundled in one release without load/regression testing the new search query or monitoring pool saturation.
5. **Why did the outage last 44 minutes before recovery?** Because there were no automated alerts on 5xx error rate or p95 latency, `/health` did not exercise the database, and there was no pre-agreed rollback trigger.

---

## 5. Detection

| Item | Entry |
| --- | --- |
| **How the team found out** | Users experienced failures first (`14:02` latency spike, `14:04` first `500`), and filed support tickets. The **support bot** alerted `#notes-app-ops` at **`14:09` IST** (3 tickets in 5 minutes). Support escalated at `14:11`, and on-call engaged at `14:14`, confirming elevated `500`/`504` rates at `14:16`. No monitoring alert fired. |
| **What the uptime monitor saw, and why** | Over the full 24-hour day, monitor `192.0.2.10` sent **2,880** requests to `/health` (every 30 seconds): **2,880 HTTP `200`**, **0 errors**, median **`3.0 ms`**, slowest **`4 ms`**. During the `14:02`–`14:46` incident window, it sent **88** requests: **88 HTTP `200`**, **0 errors**, max **`4 ms`**. Because `/health` only checked process liveness and never acquired a database connection or ran a search/notes query, it was completely blind to database pool exhaustion. |

---

## 6. What went well

- **Fast rollback execution:** Once the rollback decision was made at `14:38` IST, rollback started at `14:41`, finished at `14:44`, and errors cleared completely by `14:46` (8 minutes decision-to-recovery).
- **Previous known-good version was ready:** `v2.3.2` was still available for clean rollback (`deploy-history.csv`).
- **Clear incident communication:** `#notes-app-ops` documented checks, ticket volume (41 tickets by `14:31`), status page update (`14:32`), rollback timestamps, and recovery verification (`14:47`–`14:52`).
- **Support escalation worked:** Automated ticket grouping caught the spike at `14:09` and flagged the team within 7 minutes of first user impact.

## 7. What went badly

- **No automated symptom alerts:** The team relied on support tickets and manual dashboard checks instead of alerting on 5xx error rate or p95 latency.
- **Misleading health check:** `/health` stayed green (`200`, ≤4 ms) throughout a 36.9% error-rate outage because it did not check database pool health.
- **Two risky changes bundled in one release:** New search logic and a 75% reduction in database pool size (20 → 5) shipped together in `v2.4.0`.
- **Delayed rollback decision:** Rollback was decided 36 minutes after first user impact (`14:02` → `14:38`), despite clear `500`/`504` spikes at `14:16`.

## 8. Where we got lucky

- **Non-DB routes stayed healthy:** Static assets (`/static/app.js`, `/static/style.css`), `/`, and `/favicon.ico` kept serving `200`/`304` cleanly, avoiding a complete black-out.
- **Incident happened during working hours:** On-call, support, and the release author were all online in `#notes-app-ops` during the afternoon (`14:00`–`15:00` IST).
- **Database host remained healthy:** DB CPU stayed normal (`chat-timeline.txt` `14:19`), so there was no data corruption or permanent failure — rolling back restored service immediately.

---

## 9. Action items

| Action | Type | Owner | By |
| --- | --- | --- | --- |
| Separate application features and infrastructure/config changes into distinct releases (do not bundle search changes with DB pool tuning). | prevent | Release engineering / Rohan | 20 Nov 2026 |
| Add an automated regression and performance test for `/api/search` using a large notes dataset in CI/staging, verifying p95 < 500 ms before release. | prevent | Backend team / Rohan | 20 Nov 2026 |
| Restore DB connection pool to 20 (or benchmark minimum safe size with query timeouts) and add a statement timeout on `/api/search` so slow queries cannot hold connections indefinitely. | prevent | Backend team / Meera | 18 Nov 2026 |
| Add automated symptom-based alerts for 5xx error rate and p95 latency (Rules 1 and 2 below) routing to `#notes-app-ops` on-call paging. | detect | On-call / SRE / Meera | 19 Nov 2026 |
| Expose database pool utilization (active, idle, waiting connections) as a metric and add a `/ready` check that verifies DB connectivity within a short timeout. | detect | Backend & SRE / Kunal | 25 Nov 2026 |
| Document an explicit rollback rule (e.g., roll back immediately if a recent deploy coincides with >5% 5xx for 5 minutes) and rehearse the rollback runbook. | respond | On-call / Meera | 24 Nov 2026 |
| Establish a status-page trigger: post an initial customer update within 10 minutes of the first confirmed incident alert or support ticket spike. | respond | Support / Aditi | 27 Nov 2026 |

---

## 10. Alert rules

Both rules were tested against the full 24-hour user log (`14,639` requests, uptime monitor excluded) in [`log_analysis.py`](log_analysis.py).

| Rule | Measures, threshold and window | Would have fired at | Fires before 13:58? | Sent to |
| --- | --- | --- | --- | --- |
| **1** | **5xx error rate > 5%** over a **rolling 5-minute window**, with **≥ 30 requests** in the window (prevents quiet nighttime noise such as 1 error in 4 requests at `01:45` IST). | **`14:07` IST** (last fired `14:49` IST; 43 min active). **2 min before** support bot (`14:09`), **7 min before** on-call engaged (`14:14`). | **No** (`None` before `13:58`, `None` after `14:55`). Zero false positives. | On-call engineer (`#notes-app-ops` paging) |
| **2** | **1-minute p95 response time > 1,000 ms**, held for **3 consecutive minutes** (`held_for`). | **`14:04` IST** (last fired `14:45` IST; 42 min active). **5 min before** support bot (`14:09`), **10 min before** on-call engaged (`14:14`). | **No** (`None` before `13:58`, `None` after `14:55`). Max p95 outside incident is `811.6 ms` at `06:43`. Zero false positives. | On-call engineer (`#notes-app-ops` paging) |

---

## 11. Evidence

| Item | Entry |
| --- | --- |
| **Charts** | [`chart-day.png`](chart-day.png) (full 24-hour day, IST, monitor excluded) and [`chart-incident.png`](chart-incident.png) (`13:30`–`15:30` IST zoom with `v2.4.0` and `v2.3.2` deploy markers) |
| **Analysis** | [`log_analysis.py`](log_analysis.py), [`requirements.txt`](requirements.txt), and reproduction guide in [`README.md`](README.md) |
| **Primary sources (supplied separately in Task 7 kit)** | `incident-pack/access.log` (17,519 lines, 0 unreadable), `incident-pack/deploy-history.csv`, `incident-pack/chat-timeline.txt`, `incident-pack/README.txt` |

### Daily traffic, errors and p95 latency (monitor excluded)

![Full day chart](chart-day.png)

### Incident window (`13:30`–`15:30` IST) with deploy markers

![Incident window chart](chart-incident.png)
