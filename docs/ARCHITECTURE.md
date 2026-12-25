# Drone Security Analyst Agent — Feature Spec & Architecture

## 1. Problem framing

A security drone patrols a property and streams back telemetry (position,
altitude, battery) and a video feed. A human analyst can't watch 24/7. This
prototype builds the "analyst" layer: it watches the (simulated) feed,
remembers what happened in a structured, searchable form, raises alerts when
something matches a security/safety pattern, and answers plain-language
questions about the day.

## 2. Scope decisions for this prototype

- **Frames are simulated as text, not real video.** Each "frame" is a short
  caption such as a vision model would output (e.g. *"A blue Ford F150 pulls
  into the garage"*), generated on a fixed schedule across one simulated day.
  This isolates the agent logic (detection → alerting → indexing → Q&A) from
  the separate, much larger problem of training/running a real object
  detector — which is explicitly an acceptable simplification per the
  assignment.
- **No LLM / API key.** All detection, alerting, summarization and Q&A are
  rule-based (keyword/attribute extraction, SQL, and template text). This
  keeps every decision traceable to an explicit rule — useful for a security
  tool, and avoids an external dependency that may not always be available
  in the field.
- **SQLite** is the index: durable, queryable, ships with Python, and
  supports full-text search (FTS5) for the keyword-search fallback.

## 3. Pipeline / architecture

```
simulate_data.py  -->  frames.json, telemetry.json      (synthetic "sensor" input)
        |
        v
detection.py      -->  events.db (events, events_fts, telemetry tables)
        |                (structured, queryable event log)
        v
alerts.py         -->  alerts.json
        |                (R1-R5 rule evaluation over the event log)
        v
query_engine.py   -->  ask(question) -> (answer, evidence rows)
        |                (keyword/pattern-based NL query router)
        v
summary.py        -->  build_daily_summary() / answer_followup()
        |                (narrative report + Q&A wrapper)
        v
dashboard.py      -->  Streamlit UI: Summary | Alerts | Frame Index | Ask the Agent
```

Each stage writes its output to `data/` as a plain file (JSON/SQLite), so any
stage can be re-run, inspected, or swapped independently — e.g. `detection.py`
could be replaced with a real vision-model pipeline later without touching
`alerts.py`, `query_engine.py`, or the dashboard.

## 4. Module responsibilities

| Module | Responsibility |
|---|---|
| `app/simulate_data.py` | Deterministic (seeded) generator for one day of telemetry + frame captions, including planted scenarios: night loitering, an unfamiliar idling vehicle, a recurring resident vehicle, a delivery, and a low-battery event. |
| `app/detection.py` | Parses frames into a normalized SQLite schema (`events`, `events_fts`, `telemetry`). Object/attribute extraction is isolated in this module so a real detector's output could be substituted here. |
| `app/alerts.py` | Five explainable rules (R1–R5) over the event log: night-time loitering, repeated loitering (pattern-of-life), unknown vehicle idling, repeated/recurring entry, low battery. Every alert records which rule fired and the evidence frame IDs. |
| `app/query_engine.py` | Routes a free-text question to the right query (by location / time range / object type / event type / alerts / FTS fallback). No ML — a short cascade of pattern checks, chosen for transparency and because the query vocabulary here is small and well-defined. |
| `app/summary.py` | Builds the "daily patrol summary" narrative (counts, highlights, a recommended action) and wraps `query_engine.ask()` for follow-up Q&A. |
| `app/dashboard.py` | Streamlit UI tying it together: Daily Summary, Alerts (filterable), Frame Index (browsable/filterable), Ask the Agent (free-text box). |

## 5. Alert rules (R1–R5)

| Rule | Trigger | Severity |
|---|---|---|
| R1 Night-time loitering | A loitering episode starting between 20:00–06:00 | warning |
| R2 Repeated loitering | ≥2 distinct loitering episodes in one day | critical |
| R3 Unknown vehicle idling | A loitering vehicle never seen parked in the garage (i.e. not a known resident vehicle) | warning |
| R4 Repeated/recurring entry | Same vehicle observed 3+ times in a day | info |
| R5 Low battery | Telemetry battery ≤15% | critical |

## 6. Why this design, and trade-offs

- **Rule-based over ML/LLM:** faster to build, fully explainable/auditable
  (a requirement for a security tool), zero external dependency/cost — at
  the cost of being less flexible than a real NLU layer for Q&A, and less
  accurate than a trained detector for perception. The modular boundaries
  above are exactly where those upgrades would plug in.
- **SQLite + FTS5 over a vector DB:** the data volume here is tiny and the
  query vocabulary is well-defined (location/time/object/alerts), so exact
  and full-text matching is sufficient and much simpler to reason about than
  embeddings; a vector DB would be the natural upgrade for semantic
  "find frames similar to X" queries at larger scale.
- **Text-simulated frames over real video:** lets the prototype demonstrate
  the full reasoning pipeline end-to-end without the time cost of building
  and tuning an actual vision model, per the assignment's explicit allowance.

## 7. Possible next steps

- Swap `detection.py`'s text-parsing for a real object detector (e.g. YOLO) and
  a vision-language captioner, feeding the same `events` schema.
- Add a face/vehicle re-identification step so "known vs. unknown" (R3) is
  based on a persistent identity rather than a string match on description text.
- Replace the query router with a small local LLM for more flexible Q&A while
  keeping the underlying SQL as the ground truth / audit trail.
- Add persistence across days to support trend queries ("has this vehicle
  been here before this week?").
