# Drone Security Analyst Agent — Report

## Approach

Built a five-stage local pipeline (see `ARCHITECTURE.md` for diagrams and
module details): a data simulator produces one day of telemetry and
text-captioned "frames"; a detection module normalizes those into a
queryable SQLite event log; a rule engine scans the log for five
explainable security/safety patterns; a query engine answers free-text
questions against the log; and a Streamlit dashboard exposes a daily
summary, the alert list, the full frame index, and a Q&A box.

## Assumptions

- Per the assignment's explicit allowance, frames are simulated as text
  captions (what a vision model's output would look like) rather than
  processing an actual video file.
- No LLM API key is available/used; all reasoning (detection, alerting,
  summarization, Q&A routing) is deterministic and rule-based, which also
  makes every decision auditable — each alert names the exact rule that
  fired and the evidence frame IDs behind it.
- One simulated property with six zones (main gate, garage, driveway,
  backyard, side fence, front porch) and one simulated day, seeded for
  reproducibility.

## Tool choices

- **SQLite + FTS5** for the event index — zero-setup, queryable by SQL
  for structured questions (location/time/object/event type) and full-text
  search for free-text fallback; appropriate for this data volume and
  avoids an unnecessary vector-DB dependency.
- **Streamlit** for the dashboard — fastest path from a Python backend to an
  interactive, shareable UI, with built-in table/filter widgets that fit the
  "browse the frame index" and "filter alerts by severity" requirements with
  very little custom front-end code.
- **pytest** for tests — standard, and the project's logic (rule engine,
  query router, summary builder) is plain Python functions that are simple
  to unit-test in isolation from the UI.

## Testing

18 automated tests (`tests/test_pipeline.py`, run via `pytest -v`) cover:
simulator determinism and schema, event-log row counts and FTS indexing,
each alert rule firing correctly (including a loitering-episode grouping
edge case — multiple frames of the same episode must count once, not once
per frame), the query router's handling of location/time/object/alert/
free-text questions including an unparseable-input fallback, and the daily
summary containing its expected sections. All 18 pass.

## Results

On the simulated day, the pipeline logged 21 frames and 22 telemetry points
across 6 locations, and raised 6 alerts: 2 critical (a repeated-loitering
pattern across two separate episodes, and a low-battery safety event), 3
warning (two night-time loitering episodes and one unfamiliar vehicle
idling at the gate), and 1 informational (a recurring resident vehicle
observed 4 times — correctly *not* flagged as suspicious). The Q&A engine
correctly answers location-based, time-based, object-based, and
alert-summary questions with supporting evidence rows.

## AI tool usage

This prototype was built with Claude (Anthropic) as a coding assistant,
end-to-end: architecture/module breakdown, the rule-based detection and
alerting logic, the SQLite schema and FTS indexing, the query-routing
cascade, the Streamlit dashboard, and the pytest suite were all drafted
with AI assistance, then reviewed, run, and debugged (e.g. a battery-value
bug where telemetry never dropped low enough to trigger the low-battery
rule, and a frame-text bug where a vehicle's "known" status was picking up
an unrelated person's attributes from the same frame — both found by
running the code and verified by rereading the generated output rather than
assuming it was correct). As the assignment requires, the final video
walkthrough is a genuine, unscripted explanation of this design and code
in the candidate's own words, not AI-generated narration.

## Next steps

See "Possible next steps" in `ARCHITECTURE.md` — swapping in a real object
detector/vision-language captioner, persistent vehicle/face re-identification
for a more rigorous "known vs. unknown" check, a local LLM for more flexible
Q&A on top of the same SQL ground truth, and multi-day persistence for
trend-based queries.
