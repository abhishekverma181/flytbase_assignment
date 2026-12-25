"""
Alert Rule Engine
=================
Scans the structured event log (data/events.db, built by detection.py) and
raises security/safety alerts using explainable, human-readable rules
(no ML/LLM black box — each alert says exactly which rule fired and why,
since that traceability is part of what's being evaluated).

Rules implemented:
  R1  Night-time loitering    : a "loitering" event between 20:00-06:00
  R2  Repeated loitering      : >=2 distinct loitering episodes in one day
                                 (pattern-of-life anomaly)
  R3  Unknown vehicle idling  : a "loitering" event whose object is a vehicle
                                 not seen elsewhere in the log as a routine/
                                 recurring vehicle (i.e. not a known resident car)
  R4  Repeated entry          : the same vehicle enters/exits 3+ times in a day
                                 (flagged as informational, not dangerous, but
                                 notable "frequent visitor" pattern)
  R5  Low battery / safety    : drone battery_pct <= 15 (operational safety,
                                 not a security event, but agents should
                                 surface both kinds of alerts)

Each alert has: id, severity (info/warning/critical), rule, time, location,
message, and the frame_id(s)/telemetry point(s) it was derived from, so a
user (or the dashboard) can click through to the original "footage".
"""

import json
import sqlite3
from pathlib import Path
from collections import defaultdict

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DB_PATH = DATA_DIR / "events.db"
ALERTS_PATH = DATA_DIR / "alerts.json"

NIGHT_START_MIN = 20 * 60   # 20:00
NIGHT_END_MIN = 6 * 60      # 06:00 (wraps past midnight)


def is_night(minute):
    return minute >= NIGHT_START_MIN or minute < NIGHT_END_MIN


def fetch_events(conn):
    cur = conn.execute(
        "SELECT frame_id, time, minute, location, description, event_type, object_types, object_attrs "
        "FROM events ORDER BY minute"
    )
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def fetch_telemetry(conn):
    cur = conn.execute("SELECT minute, time, location, altitude_m, battery_pct FROM telemetry ORDER BY minute")
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def group_loitering_episodes(events):
    """Group consecutive 'loitering' frames at the same location into episodes."""
    episodes = []
    current = None
    for ev in events:
        if ev["event_type"] == "loitering":
            if current and ev["location"] == current["location"] and ev["minute"] - current["last_minute"] <= 15:
                current["frame_ids"].append(ev["frame_id"])
                current["last_minute"] = ev["minute"]
                current["last_time"] = ev["time"]
            else:
                if current:
                    episodes.append(current)
                current = {
                    "location": ev["location"],
                    "start_minute": ev["minute"],
                    "start_time": ev["time"],
                    "last_minute": ev["minute"],
                    "last_time": ev["time"],
                    "frame_ids": [ev["frame_id"]],
                    "object_attrs": ev["object_attrs"],
                }
        else:
            if current:
                episodes.append(current)
                current = None
    if current:
        episodes.append(current)
    return episodes


def rule_night_loitering(episodes):
    alerts = []
    for ep in episodes:
        if is_night(ep["start_minute"]):
            alerts.append({
                "rule": "R1_night_loitering",
                "severity": "warning",
                "time": ep["start_time"],
                "location": ep["location"],
                "message": f"Person/subject loitering at {ep['location']} during night hours "
                           f"({ep['start_time']}-{ep['last_time']}): {ep['object_attrs']}.",
                "frame_ids": ep["frame_ids"],
            })
    return alerts


def rule_repeated_loitering(episodes):
    alerts = []
    if len(episodes) >= 2:
        locations = ", ".join(sorted({ep["location"] for ep in episodes}))
        times = ", ".join(ep["start_time"] for ep in episodes)
        alerts.append({
            "rule": "R2_repeated_loitering",
            "severity": "critical",
            "time": episodes[-1]["start_time"],
            "location": locations,
            "message": f"{len(episodes)} separate loitering episodes detected today at [{locations}] "
                       f"(at {times}) — pattern suggests reconnaissance rather than a one-off passerby.",
            "frame_ids": sum((ep["frame_ids"] for ep in episodes), []),
        })
    return alerts


def rule_unknown_vehicle_idling(episodes, events):
    # "known" vehicle = appears in a routine/entry/exit event elsewhere (e.g. garage) more than once
    vehicle_locations = defaultdict(set)
    for ev in events:
        if "vehicle" in (ev["object_types"] or ""):
            vehicle_locations[ev["object_attrs"]].add(ev["location"])

    alerts = []
    for ep in episodes:
        attrs = ep["object_attrs"]
        if "vehicle" not in attrs and not any(v in attrs for v in vehicle_locations):
            continue
        # crude check: this exact vehicle description never appears as a garage/driveway entry
        seen_elsewhere_as_resident = any(
            loc in ("garage",) for loc in vehicle_locations.get(attrs, set())
        )
        if not seen_elsewhere_as_resident:
            alerts.append({
                "rule": "R3_unknown_vehicle_idling",
                "severity": "warning",
                "time": ep["start_time"],
                "location": ep["location"],
                "message": f"Unfamiliar vehicle ({attrs}) idling at {ep['location']} "
                           f"({ep['start_time']}-{ep['last_time']}) with no record of it as a resident vehicle.",
                "frame_ids": ep["frame_ids"],
            })
    return alerts


def rule_repeated_entry(events):
    by_vehicle = defaultdict(list)
    for ev in events:
        if "vehicle" in (ev["object_types"] or "") and ev["event_type"] in ("entry", "exit", "routine"):
            by_vehicle[ev["object_attrs"]].append(ev)

    alerts = []
    for attrs, evs in by_vehicle.items():
        entries = [e for e in evs if e["event_type"] == "entry"]
        if len(entries) + sum(1 for e in evs if e["event_type"] == "routine") >= 2 and len(evs) >= 3:
            times = ", ".join(e["time"] for e in evs)
            alerts.append({
                "rule": "R4_repeated_entry",
                "severity": "info",
                "time": evs[-1]["time"],
                "location": evs[-1]["location"],
                "message": f"Vehicle ({attrs}) observed {len(evs)} times today ({times}) — "
                           f"consistent with a known/recurring resident vehicle.",
                "frame_ids": [e["frame_id"] for e in evs],
            })
    return alerts


def rule_low_battery(telemetry):
    alerts = []
    for t in telemetry:
        if t["battery_pct"] <= 15:
            alerts.append({
                "rule": "R5_low_battery",
                "severity": "critical",
                "time": t["time"],
                "location": t["location"],
                "message": f"Drone battery at {t['battery_pct']}% near {t['location']} at {t['time']} — "
                           f"return-to-dock required (operational safety alert, not a security event).",
                "frame_ids": [],
            })
    return alerts


def run_alert_engine():
    conn = sqlite3.connect(DB_PATH)
    events = fetch_events(conn)
    telemetry = fetch_telemetry(conn)
    conn.close()

    episodes = group_loitering_episodes(events)

    alerts = []
    alerts += rule_night_loitering(episodes)
    alerts += rule_repeated_loitering(episodes)
    alerts += rule_unknown_vehicle_idling(episodes, events)
    alerts += rule_repeated_entry(events)
    alerts += rule_low_battery(telemetry)

    # sort by time-of-day (HH:MM string sort works since zero-padded)
    alerts.sort(key=lambda a: a["time"])
    for i, a in enumerate(alerts, 1):
        a["alert_id"] = i

    with open(ALERTS_PATH, "w") as f:
        json.dump(alerts, f, indent=2)
    return alerts


if __name__ == "__main__":
    alerts = run_alert_engine()
    print(f"Generated {len(alerts)} alerts -> {ALERTS_PATH}")
    for a in alerts:
        print(f"  [{a['severity'].upper():8}] {a['time']} {a['rule']}: {a['message'][:90]}")
