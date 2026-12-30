# PatrolWatch — Drone Security Analyst Agent

**Live App:** [patrolwatch-agent.streamlit.app](https://patrolwatch-agent.streamlit.app)

PatrolWatch is a hybrid drone security monitoring dashboard that combines deterministic rule-based alerting with **Gemini (`gemini-3.5-flash-lite`)** to process simulated drone telemetry, video frame descriptions, and uploaded surveillance images. It tracks repeat sightings across frames, clusters related alerts into incident narratives, flags security and battery risks, and indexes every event for quick search and Q&A.

## Features
- **3 Patrol Scenarios:** Switch between *Night Shift - Suspicious Activity*, *Daytime Operations*, and *Quiet Night Shift* to see how the agent handles emergencies, routine scheduled work, and calm shifts.
- **Configurable Rules:** Toggle alerts on or off in real time (*After-hours loitering*, *Restricted zone entry*, *Repeat vehicle*, and *Low battery ≤20%*).
- **Live Frame Simulator:** Add new timestamped drone sightings directly from the sidebar and watch alerts and KPIs update immediately.
- **Cross-Frame Memory & Alerts:** Tracks repeat objects (e.g., *White SUV*) across a shift and attaches a clear reason and recommended action to each alert.
- **Gemini AI Shift Summary & Q&A:** Generates concise shift summaries and answers plain-English follow-up questions in the **Ask Agent** tab grounded in exact log timestamps (with automatic fallback to deterministic rules if no API key is configured).
- **Gemini Vision (`Analyze Image` tab):** Upload a JPG/PNG surveillance image for Gemini to describe visible people, vehicles, actions, or hazards, then immediately feed that description into the rule engine to check for alerts and repeat sightings.
- **Incident Story Clustering:** Groups security alerts occurring within 20 minutes of each other into concise 2-sentence incident narratives in the **Alerts** tab, clearly labeling whether they were generated via Gemini or rule fallback.
- **SQLite Search Index, Telemetry Views & Export:** Filter logs by keyword, zone, or severity, view drone patrol paths on a map, track battery drop over time, and download shift logs as CSV.

## Evaluation: Rule Engine vs. Gemini (`data/eval.csv`)

Evaluated across 30 labeled patrol frames using `eval.py`, comparing the deterministic rule engine (`DroneSecurityAgent`) against `gemini-3.5-flash-lite`:

| Metric | Rule Engine (`DroneSecurityAgent`) | Gemini (`gemini-3.5-flash-lite`) |
| --- | :---: | :---: |
| **Evaluated** | 30 / 30 | 30 / 30 |
| **Exact Matches** | 16 / 30 (**53.3%**) | 28 / 30 (**93.3%**) |
| **Missed Threats** | 9 | **0** |
| **False Alarms** | 5 | **0** |

*Run the benchmark yourself:*
```
export GEMINI_API_KEY="your-key-here"
python eval.py
```

## Project Structure
```
patrolwatch-agent/
├── app.py                # Streamlit dashboard UI (Alerts, Logs, Search, Ask Agent, Analyze Image)
├── eval.py               # 30-row Rule Engine vs. Gemini benchmark script
├── requirements.txt      # Python dependencies
├── data/
│   ├── scenario.py       # Simulated patrol scenarios (telemetry + frame text)
│   └── eval.csv          # 30 labeled patrol frames for evaluation
├── agent/
│   ├── analyst.py        # Object tracking, alert rules, fallback summary & Q&A logic
│   ├── indexer.py        # In-memory SQLite storage and search
│   ├── llm.py            # Gemini shift summary, Q&A, and Vision analysis
│   └── incidents.py      # 20-minute alert clustering and Incident Story generation
└── tests/
    └── test_agent.py     # Unit tests (3 passing)
```


## Run Locally
```
pip install -r requirements.txt
export GEMINI_API_KEY="your-key-here"   # Optional: app falls back to rules if unset
streamlit run app.py
```

## Run Tests
```
PYTHONPATH=. pytest tests/test_agent.py
```
