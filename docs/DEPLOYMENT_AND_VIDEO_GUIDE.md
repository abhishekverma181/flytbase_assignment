# Deployment & Video Walkthrough Guide

## Running locally

```bash
cd flytbase_assignment
pip install -r requirements.txt   # streamlit, pandas, pytest
python3 app/simulate_data.py      # generates data/frames.json + telemetry.json
python3 app/detection.py          # builds data/events.db
python3 app/alerts.py             # builds data/alerts.json
streamlit run app/dashboard.py    # opens the dashboard at http://localhost:8501
```

(`app/dashboard.py` also runs this pipeline automatically on first load if
`data/events.db` doesn't exist yet, so `streamlit run app/dashboard.py` alone
is enough after installing dependencies.)

Run the tests with:

```bash
pytest -v
```

## Deploying so you have a shareable link (required submission item)

**Recommended: Streamlit Community Cloud** (free, purpose-built for
Streamlit apps, and the fastest path to a public URL):

1. Push this project to a public (or Community-Cloud-connected private)
   GitHub repo.
2. Add a `requirements.txt` at the repo root (already included here).
3. Go to [share.streamlit.io](https://share.streamlit.io), sign in with
   GitHub, click "New app," pick the repo/branch, and set the main file
   path to `app/dashboard.py`.
4. Deploy — you'll get a public `*.streamlit.app` URL to submit.

**Alternative: Hugging Face Spaces** — create a new Space, choose the
"Streamlit" SDK, and push this repo's contents (Spaces auto-installs
`requirements.txt` and runs `app/dashboard.py` if you set it as the app
file in the Space's settings).

Either option works for the assignment's "link to the deployed application"
requirement; Streamlit Community Cloud is simplest since no Docker/config is
needed beyond `requirements.txt`.

## Video walkthrough (5–8 min, ~80% demo / ~20% process) — do this part yourself

This is the one deliverable I can't do for you, and it's deliberately
weighted heavily in grading ("We are evaluating you, not the AI's output").
A few pointers so the recording goes smoothly:

1. **Know the five alert rules cold** (R1 night loitering, R2 repeated
   loitering, R3 unknown vehicle idling, R4 repeated/recurring entry, R5 low
   battery) — be ready to explain *why* each one is a sensible rule, not
   just what it does. `docs/ARCHITECTURE.md` has the table and reasoning.
2. **Demo flow suggestion:**
   - Open the Daily Summary tab — explain what a "patrol summary" is for.
   - Open the Alerts tab, filter to Critical, and walk through the
     repeated-loitering and low-battery alerts — point out that each
     names the rule that fired.
   - Open the Frame Index tab, filter by location/event type, show the
     underlying "frames" the alerts were derived from.
   - Use the Ask the Agent tab live — type 2–3 questions (e.g. "what
     happened at main gate", "any suspicious activity") and show real
     answers.
3. **Process section (~20%):** explain, in your own words, the
   architecture (simulate → detect/index → alert → query → dashboard),
   why you (we) chose rule-based logic over an LLM given the "no API key"
   constraint, and one trade-off you'd revisit with more time (e.g. a real
   vision model, or vehicle re-identification instead of string matching).
   Mention where/how AI assistance was used, matching `docs/REPORT.md`'s
   "AI tool usage" section.
4. **Practice explaining one piece of code out loud** (e.g. the loitering
   episode grouping in `app/alerts.py`, or the query router in
   `app/query_engine.py`) before recording — being able to explain a
   specific function, not just wave at the UI, is what signals genuine
   understanding.
5. Record with any screen recorder (OBS, Loom, QuickTime); upload to
   YouTube (unlisted) or Google Drive and get a shareable link for
   submission.
