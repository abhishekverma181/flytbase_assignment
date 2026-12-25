"""
Video Summary + Follow-up Q&A
==============================
Builds a human-readable "daily patrol summary" narrative from the structured
event log and alerts (rule-based text templating — no LLM), and exposes
`answer_followup()` as a thin wrapper around query_engine.ask() so the
dashboard can offer a "summary first, then ask anything" flow, which is the
natural shape of a security-analyst agent: give the headline, then let the
user drill in.
"""

import json
from pathlib import Path
from app.query_engine import _connect, _rows_to_dicts, load_alerts

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _all_events():
    conn = _connect()
    cur = conn.execute("SELECT * FROM events ORDER BY minute")
    rows = _rows_to_dicts(cur)
    conn.close()
    return rows


def _vehicle_names():
    """Pull clean vehicle attribute strings straight from frames.json (avoids
    mixing in unrelated object attrs, e.g. a person seen in the same frame)."""
    with open(DATA_DIR / "frames.json") as f:
        frames = json.load(f)
    names = set()
    for fr in frames:
        for obj in fr["objects"]:
            if obj["type"] == "vehicle":
                names.add(obj["attrs"])
    return sorted(names)


def build_daily_summary():
    events = _all_events()
    alerts = load_alerts()

    n_events = len(events)
    locations_touched = sorted({e["location"] for e in events})
    vehicles = _vehicle_names()
    people_events = [e for e in events if "person" in (e["object_types"] or "")]

    n_critical = sum(1 for a in alerts if a["severity"] == "critical")
    n_warning = sum(1 for a in alerts if a["severity"] == "warning")
    n_info = sum(1 for a in alerts if a["severity"] == "info")

    lines = []
    lines.append(f"Patrol summary for {events[0]['time']}\u2013{events[-1]['time']} "
                 f"({n_events} frames across {len(locations_touched)} locations: {', '.join(locations_touched)}).")
    lines.append("")
    lines.append(f"Alerts: {len(alerts)} total \u2014 {n_critical} critical, {n_warning} warning, {n_info} informational.")
    if alerts:
        lines.append("")
        lines.append("Highlights:")
        for a in alerts:
            lines.append(f"  \u2022 [{a['severity'].upper()}] {a['time']} \u2014 {a['message']}")
    lines.append("")
    lines.append(f"Vehicles observed today: {', '.join(vehicles) if vehicles else 'none'}.")
    lines.append(f"Person-involving frames: {len(people_events)}.")
    lines.append("")
    if n_critical:
        lines.append("Recommended action: review the critical alerts above first \u2014 repeated loitering "
                     "episodes and/or a low-battery event need attention before anything else.")
    elif n_warning:
        lines.append("Recommended action: no critical issues, but review the warning-level alerts "
                     "when convenient.")
    else:
        lines.append("Recommended action: none \u2014 routine day, no notable security concerns.")

    return "\n".join(lines)


def answer_followup(question: str):
    """Thin wrapper so the dashboard/video-demo can call one function for Q&A."""
    from app.query_engine import ask
    return ask(question)


if __name__ == "__main__":
    print(build_daily_summary())
    print("\n--- follow-up demo ---")
    for q in ["any loitering", "what happened at the garage"]:
        ans, rows = answer_followup(q)
        print(f"\nQ: {q}\nA: {ans}")
