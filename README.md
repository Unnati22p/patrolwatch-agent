# PatrolWatch — Drone Security Analyst Agent

**Live App:** [patrolwatch-agent.streamlit.app](https://patrolwatch-agent.streamlit.app)

PatrolWatch is a lightweight drone security monitoring dashboard that processes simulated drone telemetry and video frame descriptions, tracks repeat sightings across frames, flags security and battery risks, and indexes every event for quick search and Q&A.

## Features
- **3 Patrol Scenarios:** Switch between *Night Shift - Suspicious Activity*, *Daytime Operations*, and *Quiet Night Shift* to see how the agent handles emergencies, routine scheduled work, and calm shifts.
- **Configurable Rules:** Toggle alerts on or off in real time (*After-hours loitering*, *Restricted zone entry*, *Repeat vehicle*, and *Low battery ≤20%*).
- **Live Frame Simulator:** Add new timestamped drone sightings directly from the sidebar and watch alerts and KPIs update immediately.
- **Cross-Frame Memory & Alerts:** Tracks repeat objects (e.g., *White SUV*) across a shift and attaches a clear reason and recommended action to each alert.
- **SQLite Search Index & Q&A:** Filter logs by keyword, zone, or severity, or ask plain-English follow-up questions in the **Ask Agent** tab.
- **Telemetry Views & Export:** View drone patrol paths on a map, track battery drop over time, and download shift logs as CSV.

## Project Structure
```
patrolwatch-agent/
├── app.py                # Streamlit dashboard UI
├── requirements.txt      # Python dependencies
├── data/
│   └── scenario.py       # Simulated patrol scenarios (telemetry + frame text)
├── agent/
│   ├── analyst.py        # Object tracking, alert rules, summary & Q&A logic
│   └── indexer.py        # In-memory SQLite storage and search
└── tests/
└── test_agent.py     # Unit tests (3 passing)
```

## Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py

Run Tests:
PYTHONPATH=. pytest tests/test_agent.py
```
