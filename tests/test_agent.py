import pytest

from data.scenario import SCENARIOS
from agent.analyst import DroneSecurityAgent
from agent.indexer import FrameIndexer


def test_repeat_suv():
    ag = DroneSecurityAgent()
    ix = FrameIndexer(":memory:")
    r1 = ag.process_frame({"frame_id": 1, "timestamp": "2026-12-29 08:00:00", "zone": "Main Gate", "description": "White SUV at gate."})
    r2 = ag.process_frame({"frame_id": 2, "timestamp": "2026-12-29 14:00:00", "zone": "Garage", "description": "White SUV entered garage."})
    ix.add_record(r1)
    ix.add_record(r2)
    assert ag.repeat_objects()["White Suv"] == 2
    assert r2["severity"] == "MEDIUM"
    assert len(ix.search("SUV")) == 2


def test_midnight_loitering():
    ag = DroneSecurityAgent()
    r = ag.process_frame({"frame_id": 3, "timestamp": "2026-12-29 00:01:00", "zone": "Main Gate", "description": "Person loitering near Main Gate."})
    assert r["severity"] == "HIGH"


def test_low_battery_warning():
    ag = DroneSecurityAgent()
    r = ag.process_frame({"frame_id": 4, "timestamp": "2026-12-29 12:00:00", "zone": "Main Gate", "battery_pct": 15, "description": "Area clear."})
    assert r["severity"] == "MEDIUM"
    assert r["event_type"] == "Low Battery Warning"


def test_no_person_negation():
    ag = DroneSecurityAgent()
    r = ag.process_frame({"frame_id": 5, "timestamp": "2026-12-29 01:30:00", "zone": "Main Gate", "description": "No person visible. Area clear."})
    assert r["severity"] == "INFO"


def test_intrusion_and_hazard_alerts():
    ag = DroneSecurityAgent()
    r1 = ag.process_frame({"frame_id": 6, "timestamp": "2026-12-29 01:30:00", "zone": "Perimeter", "description": "Man climbing over the fence."})
    r2 = ag.process_frame({"frame_id": 7, "timestamp": "2026-12-29 01:32:00", "zone": "Garage", "description": "Two people breaking the lock."})
    r3 = ag.process_frame({"frame_id": 8, "timestamp": "2026-12-29 01:35:00", "zone": "Garage", "description": "Fire near the garage."})
    assert r1["severity"] == "HIGH"
    assert r2["severity"] == "HIGH"
    assert r3["severity"] == "HIGH"


def test_unauthorised_vehicle_not_treated_as_approved():
    ag = DroneSecurityAgent()
    r = ag.process_frame({
        "frame_id": 9,
        "timestamp": "2026-12-29 14:00:00",
        "zone": "Garage",
        "description": "White SUV entered Garage without scheduled clearance.",
    })
    assert r["severity"] in ("MEDIUM", "HIGH")
    assert r["event_type"] == "Unauthorised Vehicle"


def test_ask_agent_queries():
    ag = DroneSecurityAgent()
    r1 = ag.process_frame({"frame_id": 10, "timestamp": "2026-12-29 01:00:00", "zone": "Main Gate", "description": "Blue Ford F150 at gate."})
    r2 = ag.process_frame({"frame_id": 11, "timestamp": "2026-12-29 01:10:00", "zone": "Restricted Vault", "description": "Person near door."})
    r3 = ag.process_frame({"frame_id": 12, "timestamp": "2026-12-29 01:20:00", "zone": "Main Gate", "battery_pct": 15, "description": "Area clear."})
    records = [
        {**r1, "objects_csv": ", ".join(r1["objects"])},
        {**r2, "objects_csv": ", ".join(r2["objects"])},
        {**r3, "objects_csv": ", ".join(r3["objects"])},
    ]

    assert "F150" in ag.ask("show all truck events", records)
    assert "battery" in ag.ask("show medium alerts", records).lower()
    assert "Restricted Vault" not in ag.ask("show medium alerts", records)
    assert "Person" in ag.ask("how many people?", records)
    assert "Ford" not in ag.ask("how many people?", records)


def test_scenario_alerts():
    expected = {
        "Quiet Night Shift": [],
        "Daytime Operations": [],
        "Night Shift - Suspicious Activity": [1, 4, 6, 7, 8],
    }
    for name, frames in SCENARIOS.items():
        ag = DroneSecurityAgent()
        alerts = [f["frame_id"] for f in frames if ag.process_frame(f)["severity"] != "INFO"]
        assert alerts == expected[name], name


@pytest.mark.parametrize("text", [
    "No intruder detected.", "No fire or smoke.", "Firewood stacked near garage.",
    "Gate locked. Fence intact.",
])
def test_no_false_alarm(text):
    r = DroneSecurityAgent().process_frame(
        {"frame_id": 1, "timestamp": "2026-12-29 01:30:00", "zone": "Garage", "description": text})
    assert r["severity"] == "INFO"


def test_one_clip_is_one_sighting():
    ag = DroneSecurityAgent()
    clip = [ag.process_frame({
        "frame_id": i, "visit_id": "clip-1", "timestamp": f"2026-12-29 01:50:0{i}",
        "zone": "Main Gate", "description": "A white SUV is parked in the driveway.",
    }) for i in range(6)]
    assert all(r["severity"] == "INFO" for r in clip)


@pytest.mark.parametrize("text", [
    "A white SUV is parked. No suspicious activity or people are visible.",
    "No people or suspicious activity observed.",
    "There are no signs of people, fire, or smoke.",
])
def test_negated_people_no_alert(text):
    r = DroneSecurityAgent().process_frame(
        {"frame_id": 1, "timestamp": "2026-12-29 01:50:00", "zone": "Main Gate", "description": text})
    assert r["severity"] == "INFO", r
