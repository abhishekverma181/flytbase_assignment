"""
Streamlit Dashboard — Drone Security Analyst Agent
====================================================
Run with:  streamlit run app/dashboard.py

Four tabs:
  1. Daily Summary   - the rule-based narrative report (summary.py)
  2. Alerts          - all raised alerts, filterable by severity
  3. Frame Index     - browse / search every frame (query_engine.py)
  4. Ask the Agent    - free-text Q&A box over the event log
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st
import pandas as pd

from app.simulate_data import build_scenario
from app.detection import build_event_log
from app.alerts import run_alert_engine
from app.summary import build_daily_summary, answer_followup
from app.query_engine import _connect, _rows_to_dicts, load_alerts

st.set_page_config(page_title="Drone Security Analyst Agent", page_icon="🛸", layout="wide")


@st.cache_resource
def ensure_pipeline_has_run():
    """Build data -> event log -> alerts once per session (idempotent)."""
    import json
    data_dir = Path(__file__).resolve().parent.parent / "data"
    if not (data_dir / "events.db").exists():
        frames, telemetry = build_scenario()
        (data_dir / "frames.json").write_text(json.dumps(frames, indent=2))
        (data_dir / "telemetry.json").write_text(json.dumps(telemetry, indent=2))
        build_event_log()
        run_alert_engine()
    return True


ensure_pipeline_has_run()

st.title("🛸 Drone Security Analyst Agent")
st.caption(
    "Rule-based prototype: simulated telemetry + text-described frames are logged, "
    "scanned for security/safety patterns, and made queryable in plain language. "
    "No LLM API is used — all detection, alerting and Q&A logic is deterministic and inspectable."
)

tab_summary, tab_alerts, tab_frames, tab_ask = st.tabs(
    ["📋 Daily Summary", "🚨 Alerts", "🎞️ Frame Index", "💬 Ask the Agent"]
)

with tab_summary:
    st.subheader("Daily Patrol Summary")
    st.text(build_daily_summary())

with tab_alerts:
    st.subheader("Raised Alerts")
    alerts = load_alerts()
    if not alerts:
        st.info("No alerts raised.")
    else:
        severities = sorted({a["severity"] for a in alerts})
        chosen = st.multiselect("Filter by severity", severities, default=severities)
        filtered = [a for a in alerts if a["severity"] in chosen]
        df = pd.DataFrame(filtered)[["alert_id", "time", "severity", "rule", "location", "message"]]
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.caption(
            f"{len(filtered)} of {len(alerts)} alerts shown. "
            "Each alert names the rule that fired (R1\u2013R5) so the reasoning is auditable."
        )

with tab_frames:
    st.subheader("Full Frame Index")
    conn = _connect()
    rows = _rows_to_dicts(conn.execute("SELECT frame_id, time, location, event_type, object_types, description FROM events ORDER BY minute"))
    conn.close()
    df = pd.DataFrame(rows)

    col1, col2 = st.columns(2)
    with col1:
        loc_filter = st.selectbox("Location", ["(all)"] + sorted(df["location"].unique().tolist()))
    with col2:
        type_filter = st.selectbox("Event type", ["(all)"] + sorted(df["event_type"].unique().tolist()))

    view = df.copy()
    if loc_filter != "(all)":
        view = view[view["location"] == loc_filter]
    if type_filter != "(all)":
        view = view[view["event_type"] == type_filter]
    st.dataframe(view, use_container_width=True, hide_index=True)

with tab_ask:
    st.subheader("Ask the Agent")
    st.caption(
        "Try: \"what happened at main gate\", \"any suspicious activity\", "
        "\"show me vehicles\", \"what happened at 22:40\", \"any loitering\""
    )
    q = st.text_input("Your question")
    if q:
        answer, rows = answer_followup(q)
        st.markdown(f"**Answer:** {answer}")
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
