import csv
import json
import os
import time
from agent.analyst import DroneSecurityAgent

MODEL_NAME = "gemini-3.5-flash-lite"


def load_eval_rows(path="data/eval.csv"):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def classify_with_gemini(client, row):
    prompt = (
        "You are a drone security patrol analyst. Classify the patrol frame "
        "into EXACTLY one severity label: HIGH, MEDIUM, LOW, or INFO.\n"
        "- HIGH: Immediate security breach, unauthorized entry, or urgent safety threat.\n"
        "- MEDIUM: Suspicious activity requiring verification, repeat sightings, or drone battery <= 20%.\n"
        "- LOW: Minor anomaly with low risk and battery > 20%.\n"
        "- INFO: Routine patrol, normal operations, or benign activity with battery > 20%.\n\n"
        f"Timestamp: {row['timestamp']}\n"
        f"Zone: {row['zone']}\n"
        f"Battery %: {row['battery_pct']}\n"
        f"Description: {row['description']}\n\n"
        'Respond strictly as JSON: {"severity": "HIGH|MEDIUM|LOW|INFO", "reason": "short reason"}'
    )
    try:
        resp = client.models.generate_content(model=MODEL_NAME, contents=prompt)
        text = (resp.text or "").strip()
        if text.startswith("```"):
            text = text.strip("`").replace("json", "", 1).strip()
        data = json.loads(text)
        sev = str(data.get("severity", "INFO")).upper().strip()
        return sev if sev in ("HIGH", "MEDIUM", "LOW", "INFO") else "INFO"
    except Exception as e:
        print(f"  [Gemini error on row {row['id']}]: {e}")
        return "ERROR"



def score_predictions(rows, preds, label):
    exact = 0
    missed_threats = 0  # Expected HIGH/MEDIUM, predicted INFO/LOW
    false_alarms = 0    # Expected INFO/LOW, predicted HIGH/MEDIUM
    valid = 0

    for row, pred in zip(rows, preds):
        if pred == "ERROR":
            continue
        valid += 1
        exp = row["expected_severity"].upper().strip()
        if pred == exp:
            exact += 1
        if exp in ("HIGH", "MEDIUM") and pred in ("INFO", "LOW"):
            missed_threats += 1
        if exp in ("INFO", "LOW") and pred in ("HIGH", "MEDIUM"):
            false_alarms += 1

    print(f"\n=== {label} ===")
    print(f"Evaluated:      {valid}/{len(rows)}")
    print(f"Exact Matches:  {exact}/{valid} ({(exact / valid * 100) if valid else 0:.1f}%)")
    print(f"Missed Threats: {missed_threats}")
    print(f"False Alarms:   {false_alarms}")


def main():
    rows = load_eval_rows()
    agent = DroneSecurityAgent(True, True, True, True)

    # 1. Rules-based predictions
    rule_preds = []
    for i, r in enumerate(rows, 1):
        frame = {
            "frame_id": int(r["id"]),
            "timestamp": r["timestamp"],
            "zone": r["zone"],
            "altitude_m": 19.0,
            "lat": 18.5205,
            "lon": 73.8565,
            "battery_pct": int(r["battery_pct"]),
            "description": r["description"],
        }
        res = agent.process_frame(frame)
        rule_preds.append(res.get("severity", "INFO").upper())

    score_predictions(rows, rule_preds, "Rule Engine (DroneSecurityAgent)")

    # 2. Gemini predictions (only if GEMINI_API_KEY is set)
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("\n[Note] Set GEMINI_API_KEY in your environment to also run the Gemini benchmark.")
        return

    from google import genai
    client = genai.Client(api_key=api_key)
    llm_preds = []
    print("\nRunning Gemini on 30 rows...")
    for r in rows:
            for attempt in range(4):
                pred = classify_with_gemini(client, r)
                if pred != "ERROR":
                    break
                time.sleep(15 * (attempt + 1))

            llm_preds.append(pred)
            time.sleep(4.5)  # gentle pacing for free-tier rate limits

    score_predictions(rows, llm_preds, f"Gemini ({MODEL_NAME})")


if __name__ == "__main__":
    main()
