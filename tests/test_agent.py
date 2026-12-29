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
