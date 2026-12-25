# Drone Security Analyst Agent (FlytBase Agentic AI Engineer Assignment)

A rule-based prototype that simulates a drone's telemetry + video feed as
text-captioned frames, logs and indexes them in SQLite, raises security/
safety alerts via five explainable rules, and answers plain-language
questions about the patrol day — all in a Streamlit dashboard.

## Quick start

```bash
pip install -r requirements.txt
streamlit run app/dashboard.py
```

## Project layout

```
app/
  simulate_data.py   - generates one day of simulated telemetry + frames
  detection.py       - builds the SQLite event log (events, FTS, telemetry)
  alerts.py          - five rule-based security/safety alerts (R1-R5)
  query_engine.py     - free-text question router over the event log
  summary.py         - daily narrative summary + Q&A wrapper
  dashboard.py       - Streamlit UI (Summary / Alerts / Frame Index / Ask)
data/                - generated JSON/SQLite artifacts (created on first run)
tests/
  test_pipeline.py   - 18 pytest tests covering every module
docs/
  ARCHITECTURE.md                   - feature spec & architecture
  REPORT.md                         - approach, assumptions, results, AI usage
  DEPLOYMENT_AND_VIDEO_GUIDE.md     - how to deploy + record the walkthrough
```

See `docs/ARCHITECTURE.md` for the design, `docs/REPORT.md` for the
submission report, and `docs/DEPLOYMENT_AND_VIDEO_GUIDE.md` for deployment
steps and video-walkthrough prep.
