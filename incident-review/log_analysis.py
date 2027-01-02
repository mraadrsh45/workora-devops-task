"""Workora DevOps Task 7: measure an outage from the notes app's access log.

The log, the app, the team and the users are made up for practice.

Run it with the path to access.log, for example:
    python log_analysis.py ../incident-pack/access.log
It prints tables and saves charts as PNG files in the folder you run it from.
All seven TODOs from 1-incident-review-guide.pdf are completed below.
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw charts into files, so no window is needed
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

# One request per line, as incident-pack/README.txt describes
LOG_PATTERN = (
    r'^(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] "(?P<method>\S+) (?P<path>\S+) [^"]*" '
    r'(?P<status>\d{3}) (?P<bytes>\S+) "[^"]*" "(?P<agent>[^"]*)" (?P<ms>\d+)$'
)
MONITOR_IP = "192.0.2.10"  # the uptime monitor, which checks /health every 30 seconds
BASELINE_START, BASELINE_END = "13:02", "14:02"
INCIDENT_START, INCIDENT_END = "14:02", "14:46"
ZOOM_START, ZOOM_END = "13:30", "15:30"

pd.set_option("display.width", 120)
pd.set_option("display.max_rows", 200)


def load(path):
    """Read the log into a table with one row per request."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    log = pd.Series(lines).str.extract(LOG_PATTERN)
    print(f"Read {len(log)} lines; {log['ip'].isna().sum()} could not be read.")
    log = log.dropna(subset=["ip"]).copy()
    log["time"] = pd.to_datetime(log["time"], format="%d/%b/%Y:%H:%M:%S %z")
    log["status"] = log["status"].astype(int)
    log["ms"] = log["ms"].astype(int)
    # The path without ?q=..., and /api/notes/123 counted as /api/notes/ID
    log["route"] = log["path"].str.split("?").str[0].str.replace(r"/\d+$", "/ID", regex=True)
    log["error"] = log["status"] >= 500
    return log


def load_deploys(path):
    """The deploy history, as (time, label) pairs for chart()."""
    deploys = pd.read_csv(path)
    times = pd.to_datetime(deploys["deployed_at"], format="%Y-%m-%d %H:%M %z")
    return list(zip(times, deploys["version"]))


def window(log, start, end):
    """The requests from start up to, but not including, end. Write both as "HH:MM"."""
    hhmm = log["time"].dt.strftime("%H:%M")
    return log[(hhmm >= start) & (hhmm < end)]


def summary(log):
    """One column of numbers for a set of requests."""
    return pd.Series({
        "requests": len(log),
        "errors (5xx)": int(log["error"].sum()),
        "error rate %": round(100 * log["error"].mean(), 1),
        "median ms": log["ms"].median(),
        "95th percentile ms": round(log["ms"].quantile(0.95)),
    })


def by_route(log):
    """Requests, errors and response times for each path, busiest first."""
    table = log.groupby("route").agg(
        requests=("status", "size"),
        errors=("error", "sum"),
        median_ms=("ms", "median"),
        p95_ms=("ms", lambda s: round(s.quantile(0.95))),
    )
    return table.sort_values("requests", ascending=False)


def per_minute(log):
    """Requests, errors and the 95th percentile response time for every minute."""
    table = log.set_index("time").resample("min").agg(
        requests=("status", "size"),
        errors=("error", "sum"),
        p95_ms=("ms", lambda s: s.quantile(0.95)),
    )
    table["error_rate_pct"] = 100 * table["errors"] / table["requests"]
    return table


def chart(minutes, title, filename, deploys=()):
    """Three charts, one above the other, with the same time axis."""
    x = minutes.index.tz_localize(None)  # keep the times as IST on the axis
    fig, axes = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
    axes[0].plot(x, minutes["requests"], color="#1f2430", label="Requests / min")
    axes[0].set_ylabel("requests per minute")
    axes[0].set_title(title)
    axes[1].plot(x, minutes["error_rate_pct"], color="#b3261e", label="5xx error rate (%)")
    axes[1].set_ylabel("errors (% of requests)")
    axes[2].plot(x, minutes["p95_ms"], color="#4b2bd1", label="p95 latency (ms)")
    axes[2].set_ylabel("95th percentile (ms)")
    axes[2].set_xlabel("time (IST)")
    axes[2].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    for when, label in deploys:
        when = when.tz_localize(None)
        if x[0] <= when <= x[-1]:
            for ax in axes:
                ax.axvline(when, color="#9a5b00", linestyle="--", linewidth=1.2)
            axes[0].annotate(
                label,
                (when, 0.96),
                xycoords=("data", "axes fraction"),
                rotation=90,
                va="top",
                ha="right",
                color="#9a5b00",
                fontsize=9,
            )
    for ax in axes:
        ax.grid(alpha=0.3)
        ax.legend(loc="upper left", fontsize=8, frameon=True)
    fig.tight_layout()
    fig.savefig(filename, dpi=120)
    plt.close(fig)
    print(f"Saved {filename}")


def rolling_error_rate(minutes, size=5):
    """For every minute: requests and error rate over the last `size` minutes."""
    errors = minutes["errors"].rolling(size).sum()
    requests = minutes["requests"].rolling(size).sum()
    return pd.DataFrame({"requests": requests, "error_rate_pct": 100 * errors / requests})


def held_for(condition, size):
    """True from the minute a condition has been true for `size` minutes in a row."""
    return condition.astype(int).rolling(size).sum() >= size


def first_time(condition):
    """The first minute where a condition is true, or None if it never is."""
    hits = condition[condition]
    return hits.index[0] if len(hits) else None


def main():
    # The path to access.log, or access.log in this folder (as in Colab, after you upload it)
    given = [arg for arg in sys.argv[1:] if arg.endswith(".log")]
    log_path = Path(given[0] if given else "access.log")
    log = load(log_path)

    # TODO 1: the uptime monitor. Count its requests, status codes, errors, and slowest response.
    monitor = log[log["ip"] == MONITOR_IP]
    print("\n--- TODO 1: Uptime Monitor (192.0.2.10) ---")
    print(f"Total requests: {len(monitor)}")
    print(f"Errors (5xx): {int(monitor['error'].sum())}")
    print("Status codes:")
    print(monitor["status"].value_counts().sort_index().to_string())
    print(f"Slowest response: {monitor['ms'].max()} ms (median {monitor['ms'].median()} ms)")
    users = log[log["ip"] != MONITOR_IP].copy()
    print(f"Real user requests (excluding monitor): {len(users)}")

    day = per_minute(users)
    chart(day, "Notes app, Thursday 12 November 2026 (IST, monitor excluded)", "chart-day.png")

    # TODO 2 & TODO 6: chart around the incident (13:30-15:30 IST) with deploy markers.
    deploy_path = log_path.parent / "deploy-history.csv"
    deploys = load_deploys(deploy_path) if deploy_path.exists() else ()
    zoom = per_minute(window(users, ZOOM_START, ZOOM_END))
    chart(
        zoom,
        f"Notes app incident window, {ZOOM_START}-{ZOOM_END} IST (12 Nov 2026)",
        "chart-incident.png",
        deploys=deploys,
    )

    # TODO 3: compare the hour before the incident with the incident window.
    before = window(users, BASELINE_START, BASELINE_END)
    during = window(users, INCIDENT_START, INCIDENT_END)
    print(f"\n--- TODO 3: Baseline ({BASELINE_START}-{BASELINE_END}) vs "
          f"Incident ({INCIDENT_START}-{INCIDENT_END}) ---")
    print(pd.DataFrame({"hour before": summary(before), "incident": summary(during)}))

    # TODO 4: compare request paths and status codes during the incident.
    print("\n--- TODO 4: Requests by Route (Baseline) ---")
    print(by_route(before).to_string())
    print("\n--- TODO 4: Requests by Route (Incident) ---")
    print(by_route(during).to_string())
    print("\n--- TODO 4: Status Codes by Route (Incident) ---")
    print(pd.crosstab(during["route"], during["status"]).to_string())
    print("\n--- TODO 4: Failed Request Latency by Route & Status (Incident) ---")
    failed = during[during["error"]]
    fail_stats = failed.groupby(["route", "status"])["ms"].agg(
        count="size",
        min_ms="min",
        median_ms="median",
        p95_ms=lambda s: round(s.quantile(0.95)),
        max_ms="max",
    )
    print(fail_stats.to_string())
    print("\n--- TODO 4: 502s Around Rollback (14:40-14:46 IST) ---")
    rb_502 = window(users, "14:40", "14:46")
    print(rb_502[rb_502["status"] == 502][["time", "route", "status", "ms"]].to_string(index=False))

    # TODO 5: unique non-monitor IP addresses during the incident.
    total_users = during["ip"].nunique()
    affected_ips = during.loc[during["error"], "ip"].unique()
    affected_requests = int(during["ip"].isin(affected_ips).sum())
    pct_affected = 100 * len(affected_ips) / total_users
    print(f"\n--- TODO 5: Estimated Affected Users ({INCIDENT_START}-{INCIDENT_END}) ---")
    print(f"Total unique user IPs: {total_users}")
    print(f"Affected unique IPs (>=1 error): {len(affected_ips)} ({pct_affected:.1f}%)")
    print(f"Requests made by affected IPs: {affected_requests}")

    # TODO 6: verify deploy events and monitor observations during the incident.
    print("\n--- TODO 6: Deploy History ---")
    for when, label in deploys:
        print(f"{when.strftime('%Y-%m-%d %H:%M %z')}  {label}")
    mon_during = window(monitor, INCIDENT_START, INCIDENT_END)
    print(f"Uptime monitor during {INCIDENT_START}-{INCIDENT_END}: "
          f"{len(mon_during)} reqs, {int(mon_during['error'].sum())} errors, "
          f"max {mon_during['ms'].max()} ms")

    # TODO 7: evaluate two symptom-based alert rules across the full 24-hour day.
    print("\n--- TODO 7: Alert Rule Evaluation (Full Day IST) ---")
    rate_5m = rolling_error_rate(day, 5)
    rule1 = (rate_5m["error_rate_pct"] > 5) & (rate_5m["requests"] >= 30)
    rule2 = held_for(day["p95_ms"] > 1000, 3)

    pre_cutoff = "2026-11-12 13:57"
    post_cutoff = "2026-11-12 14:55"
    for name, rule in [
        ("Rule 1: 5m error rate > 5% (min 30 reqs)", rule1),
        ("Rule 2: p95 latency > 1000 ms for 3 consecutive mins", rule2),
    ]:
        print(f"{name}")
        print(f"  First fire:       {first_time(rule)}")
        print(f"  Before 13:58 IST: {first_time(rule[:pre_cutoff])}")
        print(f"  After 14:55 IST:  {first_time(rule[post_cutoff:])}")
        active = rule[rule]
        print(f"  Total minutes firing: {len(active)} "
              f"(last fire: {active.index[-1] if len(active) else None})")


if __name__ == "__main__":
    main()
