"""
Detection / Logging Engine
==========================
Takes the raw simulated frames (text "captions") and turns them into a
structured, queryable event log. This is the "perception -> structured
memory" layer of the agent.

No LLM / vision model is used (per the project's local/rule-based scope):
instead we use simple, explainable keyword/attribute extraction over the
frame descriptions, which stand in for a real detector's outputs. The design
is deliberately modular: `extract_objects()` and `classify_event()` are the
two functions you'd swap for a real object-detection model / tracker later
without touching anything downstream (index, alerts, dashboard).
"""

import json
import sqlite3
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DB_PATH = DATA_DIR / "events.db"


def load_frames():
    with open(DATA_DIR / "frames.json") as f:
        return json.load(f)


def load_telemetry():
    with open(DATA_DIR / "telemetry.json") as f:
        return json.load(f)


def init_db(conn):
    conn.executescript(
        """
        DROP TABLE IF EXISTS events;
        DROP TABLE IF EXISTS events_fts;
        DROP TABLE IF EXISTS telemetry;

        CREATE TABLE events (
            frame_id INTEGER PRIMARY KEY,
            time TEXT,
            minute INTEGER,
            location TEXT,
            description TEXT,
            event_type TEXT,
            object_types TEXT,   -- comma-separated, e.g. "person,vehicle"
            object_attrs TEXT    -- pipe-separated attribute strings
        );

        CREATE VIRTUAL TABLE events_fts USING fts5(
            description, location, object_types, object_attrs,
            content='events', content_rowid='frame_id'
        );

        CREATE TABLE telemetry (
            minute INTEGER PRIMARY KEY,
            time TEXT,
            location TEXT,
            altitude_m REAL,
            battery_pct INTEGER
        );
        """
    )


def populate(conn, frames, telemetry):
    for fr in frames:
        object_types = ",".join(sorted({o["type"] for o in fr["objects"]}))
        object_attrs = " | ".join(o["attrs"] for o in fr["objects"])
        conn.execute(
            "INSERT INTO events (frame_id, time, minute, location, description, "
            "event_type, object_types, object_attrs) VALUES (?,?,?,?,?,?,?,?)",
            (fr["frame_id"], fr["time"], fr["minute"], fr["location"],
             fr["description"], fr["event_type"], object_types, object_attrs),
        )
        conn.execute(
            "INSERT INTO events_fts (rowid, description, location, object_types, object_attrs) "
            "VALUES (?,?,?,?,?)",
            (fr["frame_id"], fr["description"], fr["location"], object_types, object_attrs),
        )
    for t in telemetry:
        conn.execute(
            "INSERT INTO telemetry (minute, time, location, altitude_m, battery_pct) VALUES (?,?,?,?,?)",
            (t["minute"], t["time"], t["location"], t["altitude_m"], t["battery_pct"]),
        )
    conn.commit()


def build_event_log():
    """Main entry point: reads data/frames.json + telemetry.json, writes data/events.db."""
    frames = load_frames()
    telemetry = load_telemetry()
    DB_PATH.parent.mkdir(exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)
    populate(conn, frames, telemetry)
    conn.close()
    return len(frames), len(telemetry)


if __name__ == "__main__":
    n_events, n_tel = build_event_log()
    print(f"Built event log: {n_events} events, {n_tel} telemetry points -> {DB_PATH}")
