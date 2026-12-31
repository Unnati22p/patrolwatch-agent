# PatrolWatch — Drone Security Analyst Agent

**Live app:** [patrolwatch-agent.streamlit.app](https://patrolwatch-agent.streamlit.app)

PatrolWatch is a prototype agent that watches a property through a docked drone. It reads simulated telemetry, frame descriptions, images and short video clips, raises alerts, indexes every frame, and uses **Gemini (`gemini-3.5-flash-lite`)** to describe, summarise and answer questions.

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
- **Alert rules:** after-hours loitering, restricted zone entry, repeat vehicle, low battery (20% or less), intrusion, fire or smoke, and unauthorised vehicle. The first four can be switched off.
- **Live frame form:** add your own timestamped frame.
- **Image analysis:** Gemini describes an uploaded JPG or PNG and the rules assess it.
- **Video analysis:** up to 6 frames are sampled from an uploaded or sample clip, described, checked and indexed. One clip counts as one sighting.
- **Incident Story:** security alerts no more than 20 minutes apart are linked into one possible incident.
- **Summary and Q&A:** a one-sentence shift summary and answers from the logged records.
- **Logs and search:** SQLite search by keyword, zone or severity, patrol map, battery chart and CSV download.
- **Fallback:** without Gemini, the summary, Q&A and Incident Story use rule-based text. Image and video analysis need Gemini.

## Architecture
![PatrolWatch system architecture](architecture.png)

Rules decide the alerts. Gemini describes, summarises and answers.

## Evaluation: rules vs Gemini
`eval.py` compares both on 30 self-labelled frames in `data/eval.csv`.

| Metric | Rule engine | Gemini |
| --- | :---: | :---: |
| Frames evaluated | 30 / 30 | 30 / 30 |
| Exact matches | 21 / 30 (70.0%) | 26 / 30 (86.7%) |
| Missed threats | 9 | 1 |
| False alarms | 0 | 0 |

The rules miss threats worded in ways their keywords do not cover. Gemini results can vary between runs, and the test set is small, so treat these figures as indicative.

## Scale benchmark
`bench_scale.py` processes 10,000 frames through the rules and SQLite in under 3 seconds on a test machine. It excludes Gemini calls and dashboard rendering.

## Run locally
```bash
pip install -r requirements.txt
export GEMINI_API_KEY="your-key-here"
streamlit run app.py
```

## Tests and benchmarks
```bash
python -m pytest                      # 16 tests
PYTHONPATH=. python eval.py
PYTHONPATH=. python bench_scale.py
```

## Project structure
```
├── app.py              # Streamlit dashboard
├── agent/
│   ├── analyst.py      # Objects, memory and alert rules
│   ├── indexer.py      # SQLite storage and search
│   ├── llm.py          # Gemini summary, Q&A and image description
│   ├── video.py        # Video frame sampling
│   └── incidents.py    # Alert grouping and Incident Story
├── data/
│   ├── scenario.py      # Simulated patrol scenarios
│   ├── eval.csv         # Labelled evaluation frames
│   ├── sample_clip.mp4  # Sample video
│   └── sample_image.jpg # Sample photo

├── tests/test_agent.py
├── eval.py
├── bench_scale.py
└── requirements.txt
```

Sample clip source: https://www.pexels.com/video/modern-suburban-house-exterior-with-car-29635453/

Sample photo source: https://www.google.com/url?sa=t&source=web&rct=j&url=https%3A%2F%2Fstock.adobe.com%2Fsearch%3Fk%3Dintruder%2Bfence&ved=0CBcQjRxqGAoTCKDwhbKe_ZgDFQAAAAAdAAAAABCVAQ&opi=89978449

## Limitations
- No live video stream; sampling can miss events between frames.
- Keyword rules can miss unfamiliar phrasing.
- Vehicles are matched by description, not confirmed identity.
- Added frames are cleared on reload or scenario switch.
- Q&A sends every record to Gemini.

## Next steps
- Use Gemini as a second check on frames the rules mark as routine.
- Process live video streams.
- Store history persistently across days and drones.
- Send notifications for HIGH alerts.
