"""
Drone Security Analyst Agent - Data Simulator
================================================
Generates a simulated one-day patrol: drone telemetry (position/altitude over
time) and a frame-by-frame text "video" description, the way a vision model's
captions would look if it had watched real footage.

The assignment explicitly allows text-simulated frames (e.g. "Frame 1: blue
truck at gate") instead of a real video file, so we generate a realistic,
varied scenario here: deliveries, a loitering person at night, a known
resident's car, and a couple of "nothing happening" frames, so the detection
and alerting logic has real signal to work with.
"""

import json
import random
from datetime import datetime, timedelta

random.seed(42)

LOCATIONS = ["main gate", "garage", "driveway", "backyard", "side fence", "front porch"]

VEHICLES = [
    ("blue", "Ford F150"),
    ("white", "Toyota Camry"),
    ("black", "Honda CR-V"),
    ("red", "delivery van"),
    ("silver", "Tesla Model 3"),
]

def ts(base, minutes):
    return (base + timedelta(minutes=minutes)).strftime("%H:%M")


def build_scenario():
    """Builds one day of frames + telemetry for a fixed property."""
    base = datetime.strptime("2026-12-25 00:00", "%Y-%m-%d %H:%M")
    frames = []
    telemetry = []
    frame_id = 0
    minute_cursor = 0

    def add_frame(minutes, location, description, objects, event_type="routine"):
        nonlocal frame_id
        frame_id += 1
        frames.append({
            "frame_id": frame_id,
            "time": ts(base, minutes),
            "minute": minutes,
            "location": location,
            "description": description,
            "objects": objects,       # list of {"type":.., "attrs":..}
            "event_type": event_type, # routine | entry | exit | loitering | unknown
        })

    def add_telemetry(minutes, location, altitude, battery_pct=None):
        telemetry.append({
            "time": ts(base, minutes),
            "minute": minutes,
            "location": location,
            "altitude_m": altitude,
            "battery_pct": battery_pct if battery_pct is not None else max(20, 100 - minutes // 15),
        })

    # --- 00:01 - a person loitering near the main gate at midnight ---
    add_frame(1, "main gate", "A person is standing near the main gate, not moving toward the door.",
               [{"type": "person", "attrs": "unidentified, standing still"}], "loitering")
    add_frame(6, "main gate", "The same person is still lingering near the main gate.",
               [{"type": "person", "attrs": "unidentified, standing still"}], "loitering")
    add_frame(12, "main gate", "The person has left the main gate area.",
               [{"type": "person", "attrs": "unidentified, walking away"}], "exit")
    add_telemetry(1, "main gate", 12)
    add_telemetry(6, "main gate", 12)
    add_telemetry(12, "main gate", 15)

    # --- early morning: nothing happening ---
    add_frame(90, "backyard", "Empty backyard, no activity.", [], "routine")
    add_frame(150, "driveway", "Empty driveway, no activity.", [], "routine")
    add_telemetry(90, "backyard", 20)
    add_telemetry(150, "driveway", 20)

    # --- 07:45 delivery van arrives and leaves ---
    add_frame(465, "main gate", "A red delivery van pulls up to the main gate.",
               [{"type": "vehicle", "attrs": "red delivery van"}], "entry")
    add_frame(468, "front porch", "A delivery person in uniform drops a package at the front porch.",
               [{"type": "person", "attrs": "delivery uniform"}, {"type": "package", "attrs": "small box"}], "routine")
    add_frame(472, "main gate", "The red delivery van drives away from the main gate.",
               [{"type": "vehicle", "attrs": "red delivery van"}], "exit")
    add_telemetry(465, "main gate", 10)
    add_telemetry(468, "front porch", 8)
    add_telemetry(472, "main gate", 10)

    # --- 09:00 resident's car enters garage (first entry of a recurring vehicle) ---
    add_frame(540, "garage", "A blue Ford F150 pulls into the garage.",
               [{"type": "vehicle", "attrs": "blue Ford F150"}], "entry")
    add_telemetry(540, "garage", 9)

    # --- midday: quiet ---
    add_frame(620, "side fence", "Empty side fence area, no activity.", [], "routine")
    add_frame(700, "backyard", "A cat walks across the backyard.",
               [{"type": "animal", "attrs": "cat"}], "routine")
    add_telemetry(620, "side fence", 18)
    add_telemetry(700, "backyard", 18)

    # --- 12:00 blue Ford F150 spotted again at garage (second time today -> "entered twice today") ---
    add_frame(720, "garage", "The blue Ford F150 is parked at the garage.",
               [{"type": "vehicle", "attrs": "blue Ford F150"}], "routine")
    add_telemetry(720, "garage", 9)

    # --- 14:30 unknown vehicle idles near the gate (borderline / suspicious) ---
    add_frame(870, "main gate", "An unfamiliar white Toyota Camry is idling outside the main gate for several minutes.",
               [{"type": "vehicle", "attrs": "white Toyota Camry"}], "loitering")
    add_frame(878, "main gate", "The white Toyota Camry is still idling outside the main gate.",
               [{"type": "vehicle", "attrs": "white Toyota Camry"}], "loitering")
    add_frame(884, "main gate", "The white Toyota Camry has driven off.",
               [{"type": "vehicle", "attrs": "white Toyota Camry"}], "exit")
    add_telemetry(870, "main gate", 11)
    add_telemetry(878, "main gate", 11)
    add_telemetry(884, "main gate", 14)

    # --- 17:00 blue Ford F150 leaves garage, re-enters later (2nd distinct entry event) ---
    add_frame(1020, "garage", "The blue Ford F150 exits the garage.",
               [{"type": "vehicle", "attrs": "blue Ford F150"}], "exit")
    add_frame(1080, "garage", "The blue Ford F150 re-enters the garage.",
               [{"type": "vehicle", "attrs": "blue Ford F150"}], "entry")
    add_telemetry(1020, "garage", 9)
    add_telemetry(1080, "garage", 9)

    # --- 20:15 black Honda CR-V drops someone at driveway ---
    add_frame(1215, "driveway", "A black Honda CR-V stops in the driveway and a person gets out.",
               [{"type": "vehicle", "attrs": "black Honda CR-V"}, {"type": "person", "attrs": "resident, entering house"}], "entry")
    add_telemetry(1215, "driveway", 10)

    # --- 22:40 loitering again near side fence (second loitering event of the day -> pattern) ---
    add_frame(1360, "side fence", "A person is lingering near the side fence, looking into the backyard.",
               [{"type": "person", "attrs": "unidentified, peering over fence"}], "loitering")
    add_frame(1365, "side fence", "The person is still near the side fence.",
               [{"type": "person", "attrs": "unidentified, peering over fence"}], "loitering")
    add_frame(1372, "side fence", "The person has moved away from the side fence, out of frame.",
               [{"type": "person", "attrs": "unidentified, walking away"}], "exit")
    add_telemetry(1360, "side fence", 13)
    add_telemetry(1365, "side fence", 13)
    add_telemetry(1372, "side fence", 16)

    # --- 23:10 drone low battery telemetry anomaly (safety alert, not security) ---
    add_telemetry(1390, "dock", 2, battery_pct=12)

    # sort by minute just in case
    frames.sort(key=lambda f: f["minute"])
    telemetry.sort(key=lambda t: t["minute"])
    return frames, telemetry


if __name__ == "__main__":
    frames, telemetry = build_scenario()
    with open("data/frames.json", "w") as f:
        json.dump(frames, f, indent=2)
    with open("data/telemetry.json", "w") as f:
        json.dump(telemetry, f, indent=2)
    print(f"Generated {len(frames)} frames and {len(telemetry)} telemetry points.")
