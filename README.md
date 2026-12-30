# PatrolWatch — Drone Security Analyst Agent

**Live app:** [patrolwatch-agent.streamlit.app](https://patrolwatch-agent.streamlit.app)

PatrolWatch is a prototype agent that watches a property through a docked drone. It reads simulated telemetry and video frame descriptions, raises alerts, indexes every frame, and uses **Gemini (`gemini-3.5-flash-lite`)** to summarise the shift, answer questions and describe uploaded images.

## Value to a property owner
- Surfaces the events that need attention, so nobody has to read every frame.
- Explains each alert and recommends an action.
- Keeps a searchable record of the shift.

## Key requirements
1. Remember objects across frames and flag repeat sightings.
2. Raise explainable alerts from defined rules.
3. Index every frame for search and follow-up questions.

## Features
- **Three patrol scenarios:** Night Shift - Suspicious Activity, Daytime Operations and Quiet Night Shift.
- **Alert rules:** after-hours loitering, restricted zone entry, repeat vehicle, low battery (20% or less), intrusion, fire or smoke, and unauthorised vehicle. The first four can be switched off in the sidebar.
- **Live frame form:** add your own timestamped frame and see how the rules respond.
- **Gemini shift summary and Q&A:** a one-sentence summary and answers based on the logged records.
- **Image analysis:** upload a JPG or PNG. Gemini describes it, the rules assess the description, and the frame is added to the logs.
- **Incident Story:** security alerts no more than 20 minutes apart are linked into one short narrative. A link based on timing is only a possibility, not proof.
- **Logs and search:** SQLite search by keyword, zone or severity, patrol map, battery chart and CSV download.
- **Fallback:** if Gemini is unavailable, the summary, Q&A and Incident Story use rule-based text. Image analysis needs Gemini.

## Architecture
```mermaid
flowchart TD
    A[Simulated telemetry and frame text] --> D[Rule engine with cross-frame memory]
    B[Uploaded image] --> C[Gemini Vision description] --> D
    D --> E[(In-memory SQLite index)]
    E --> F[Streamlit dashboard]
    E --> G[Incident grouping]
    E --> H[Gemini summary and Q&A]
    G --> I[Gemini Incident Story]
    H --> F
    I --> F
```

Rules decide the alerts, so the same input gives the same result. Gemini describes, summarises and answers.

## Evaluation: rules vs Gemini
`eval.py` compares both on 30 self-labelled frames in `data/eval.csv`.

| Metric | Rule engine | Gemini |
| --- | :---: | :---: |
| Frames evaluated | 30 / 30 | 30 / 30 |
| Exact matches | 21 / 30 (70.0%) | 26 / 30 (86.7%) |
| Missed threats | 9 | 1 |
| False alarms | 0 | 0 |

The rules miss threats worded in ways their keywords do not cover, such as a propped-open restricted door or an unattended box. This is a small test set, so treat the results as indicative.
Rules currently decide the live alerts. Using Gemini as a second check on routine frames is a next step, and has not been built yet.

## Scale benchmark
`bench_scale.py` times the rule engine and SQLite inserts only. It excludes Gemini calls and dashboard rendering. These ranges come from two runs on a test machine; results vary by machine.

| Frames | Time |
| ---: | ---: |
| 100 | about 0.02–0.03 s |
| 1,000 | about 0.14–0.26 s |
| 10,000 | about 1.4–2.6 s |

## Run locally
```bash
pip install -r requirements.txt
export GEMINI_API_KEY="your-key-here"   # optional
streamlit run app.py
```

## Tests and benchmarks
```bash
python -m pytest                      # 12 tests
PYTHONPATH=. python eval.py           # needs GEMINI_API_KEY for the Gemini column
PYTHONPATH=. python bench_scale.py
```

## Project structure
```
├── app.py              # Streamlit dashboard
├── agent/
│   ├── analyst.py      # Objects, memory, alert rules, fallback summary and Q&A
│   ├── indexer.py      # SQLite storage and search
│   ├── llm.py          # Gemini summary, Q&A and image description
│   └── incidents.py    # Alert grouping and Incident Story
├── data/
│   ├── scenario.py     # Simulated patrol scenarios
│   └── eval.csv        # Labelled evaluation frames
├── tests/test_agent.py
├── eval.py
├── bench_scale.py
└── requirements.txt
```

## Limitations
- Video is simulated with text frames and single images. There is no live video stream.
- Keyword rules can miss unfamiliar phrasing.
- "Repeat" counts sightings in frames, not separate visits or confirmed identities.
- Data is held in memory. Added frames are cleared on reload or scenario switch.
- Q&A sends every record to Gemini, so a long history would need filtering first.

## Next steps
- Use Gemini as a second check on frames the rules mark as routine.
- Process real video streams.
- Store history in a persistent database, across days and drones.
- Send notifications for HIGH alerts.
