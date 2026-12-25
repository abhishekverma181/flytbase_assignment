"""
Frame Index + Query Engine
==========================
Lets a user ask natural-language-ish questions about what the drone saw,
answered against the structured SQLite index built by detection.py (not by
an LLM — this is a deliberately transparent, rule-based query parser, in
keeping with the "no API key" constraint).

Supported query shapes (case-insensitive, flexible word order):
  - "what happened at <location>"
  - "what happened at <HH:MM>" / "between <HH:MM> and <HH:MM>"
  - "show me <object type>"  e.g. "show me vehicles", "show me people"
  - "any loitering" / "any alerts" / "any suspicious activity"
  - free keyword search (falls back to full-text search over descriptions)

This file is both importable (used by the Streamlit dashboard) and runnable
as a CLI for quick testing / the video walkthrough demo.
"""

import json
import re
import sqlite3
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DB_PATH = DATA_DIR / "events.db"
ALERTS_PATH = DATA_DIR / "alerts.json"

LOCATIONS = ["main gate", "garage", "driveway", "backyard", "side fence", "front porch", "dock"]
OBJECT_WORDS = {
    "vehicle": "vehicle", "vehicles": "vehicle", "car": "vehicle", "cars": "vehicle",
    "person": "person", "people": "person", "someone": "person",
    "animal": "animal", "animals": "animal", "package": "package", "packages": "package",
}
TIME_RE = re.compile(r"(\d{1,2}:\d{2})")


def _connect():
    return sqlite3.connect(DB_PATH)


def _rows_to_dicts(cur):
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def query_by_location(location):
    conn = _connect()
    cur = conn.execute(
        "SELECT * FROM events WHERE location LIKE ? ORDER BY minute", (f"%{location}%",)
    )
    rows = _rows_to_dicts(cur)
    conn.close()
    return rows


def query_by_time_range(start_min, end_min):
    conn = _connect()
    cur = conn.execute(
        "SELECT * FROM events WHERE minute BETWEEN ? AND ? ORDER BY minute", (start_min, end_min)
    )
    rows = _rows_to_dicts(cur)
    conn.close()
    return rows


def query_by_object(object_type):
    conn = _connect()
    cur = conn.execute(
        "SELECT * FROM events WHERE object_types LIKE ? ORDER BY minute", (f"%{object_type}%",)
    )
    rows = _rows_to_dicts(cur)
    conn.close()
    return rows


def query_by_event_type(event_type):
    conn = _connect()
    cur = conn.execute(
        "SELECT * FROM events WHERE event_type = ? ORDER BY minute", (event_type,)
    )
    rows = _rows_to_dicts(cur)
    conn.close()
    return rows


def full_text_search(keywords):
    conn = _connect()
    try:
        cur = conn.execute(
            "SELECT events.* FROM events_fts "
            "JOIN events ON events.frame_id = events_fts.rowid "
            "WHERE events_fts MATCH ? ORDER BY events.minute",
            (keywords,),
        )
        rows = _rows_to_dicts(cur)
    except sqlite3.OperationalError:
        rows = []
    conn.close()
    return rows


def load_alerts():
    if not ALERTS_PATH.exists():
        return []
    with open(ALERTS_PATH) as f:
        return json.load(f)


def _hhmm_to_min(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def ask(question: str):
    """
    Parses a free-text question and routes it to the right query, returning
    (answer_text, rows) so the dashboard can show both a natural-language
    summary and the underlying evidence (frame ids / timestamps).
    """
    q = question.lower().strip()

    # alerts / suspicious activity
    if any(w in q for w in ["alert", "suspicious", "security concern", "anything wrong"]):
        alerts = load_alerts()
        if not alerts:
            return "No alerts were raised.", []
        lines = [f"- [{a['severity'].upper()}] {a['time']} ({a['rule']}): {a['message']}" for a in alerts]
        return f"{len(alerts)} alert(s) found:\n" + "\n".join(lines), alerts

    # loitering specifically
    if "loiter" in q:
        rows = query_by_event_type("loitering")
        return f"{len(rows)} loitering frame(s) found.", rows

    # time range: "between 14:00 and 15:00" or "at 00:01"
    times = TIME_RE.findall(q)
    if len(times) >= 2:
        rows = query_by_time_range(_hhmm_to_min(times[0]), _hhmm_to_min(times[1]))
        return f"{len(rows)} event(s) between {times[0]} and {times[1]}.", rows
    if len(times) == 1:
        t = _hhmm_to_min(times[0])
        rows = query_by_time_range(max(0, t - 5), t + 5)
        return f"{len(rows)} event(s) around {times[0]}.", rows

    # location
    for loc in LOCATIONS:
        if loc in q:
            rows = query_by_location(loc)
            return f"{len(rows)} event(s) at {loc}.", rows

    # object type
    for word, canon in OBJECT_WORDS.items():
        if word in q:
            rows = query_by_object(canon)
            return f"{len(rows)} event(s) involving a {canon}.", rows

    # fallback: full text search on remaining keywords
    keywords = " OR ".join(re.findall(r"[a-zA-Z]{3,}", q))
    if keywords:
        rows = full_text_search(keywords)
        return f"{len(rows)} event(s) matching keyword search.", rows

    return "Could not parse the question — try asking about a location, time, object type, or alerts.", []


if __name__ == "__main__":
    import sys
    demo_questions = [
        "what happened at main gate",
        "any suspicious activity",
        "show me vehicles",
        "what happened at 22:40",
        "any loitering",
    ]
    questions = sys.argv[1:] or demo_questions
    for q in questions:
        answer, rows = ask(q)
        print(f"\nQ: {q}\nA: {answer}")
        for r in rows[:5]:
            if "description" in r:
                print(f"   [{r['time']}] {r['location']}: {r['description']}")
