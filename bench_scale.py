import time
from agent.analyst import DroneSecurityAgent
from agent.indexer import FrameIndexer

def run_benchmark(n_frames):
    agent = DroneSecurityAgent(True, True, True, True)
    indexer = FrameIndexer(":memory:")
    t0 = time.perf_counter()
    for i in range(1, n_frames + 1):
        frame = {
            "frame_id": i,
            "timestamp": f"2026-12-29 {(i // 3600) % 24:02d}:{(i // 60) % 60:02d}:{i % 60:02d}",
            "zone": ["Main Gate", "Garage", "Loading Dock", "Perimeter North", "Restricted Vault"][i % 5],
            "altitude_m": 19.0,
            "lat": 18.5205,
            "lon": 73.8565,
            "battery_pct": max(5, 100 - (i % 95)),
            "description": "White SUV passed Main Gate" if i % 10 == 0 else "Routine patrol, area clear.",
        }
        indexer.add_record(agent.process_frame(frame))
    elapsed = time.perf_counter() - t0
    print(f"{n_frames:>6} frames | {elapsed:.3f}s total | {n_frames / elapsed:,.0f} frames/sec")

if __name__ == "__main__":
    print("=== PatrolWatch Rule Engine + SQLite Scale Benchmark ===")
    for n in (100, 1000, 10000):
        run_benchmark(n)
