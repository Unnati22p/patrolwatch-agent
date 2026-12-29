import os
import re
from collections import Counter

KNOWN_OBJECTS = [
    "white suv", "white delivery van", "suv",
    "delivery van", "truck", "van", "person", "security guard", "dog",
]


def get_hour(ts):
    m = re.search(r"\b(\d{2}):\d{2}", ts)
    return int(m.group(1)) if m else 12


def find_objects(text):
    t = text.lower()
    found = []
    for obj in KNOWN_OBJECTS:
        if obj in t and not any(obj in x.lower() for x in found):
            found.append(obj.title())
    return found if found else ["Scene Check"]


class DroneSecurityAgent:
    def __init__(self, loiter_rule=True, restricted_rule=True, repeat_rule=True, battery_rule=True):
        self.loiter_rule = loiter_rule
        self.restricted_rule = restricted_rule
        self.repeat_rule = repeat_rule
        self.battery_rule = battery_rule
        self.counts = Counter()

    def process_frame(self, frame):
        objs = find_objects(frame["description"])
        for o in objs:
            if o != "Scene Check":
                self.counts[o] += 1

        desc = frame["description"].lower()
        zone = frame["zone"].lower()
        hour = get_hour(frame["timestamp"])
        is_night = hour >= 22 or hour < 5

        event_type, severity, reason, action = "Clear Check", "INFO", "", ""

        if self.restricted_rule and "restricted" in zone and ("person" in desc or "unknown" in desc):
            event_type = "Restricted Zone Breach"
            severity = "HIGH"
            reason = f"Unauthorised person in {frame['zone']} at {frame['timestamp']}."
            action = "Alert on-site security and check vault door immediately."
        elif self.loiter_rule and is_night and ("loitering" in desc or ("person" in desc and "guard" not in desc)):
            event_type = "After-Hours Loitering"
            severity = "HIGH"
            reason = f"Person spotted near {frame['zone']} during night hours."
            action = "Zoom camera to confirm and notify night guard."
        elif self.repeat_rule:
            for o in objs:
                if any(v in o.lower() for v in ["suv", "truck", "van"]) and self.counts[o] >= 2:
                    if "scheduled" not in desc and "maintenance" not in desc:
                        event_type = "Repeat Vehicle"
                        severity = "MEDIUM"
                        reason = f"{o} seen {self.counts[o]} times in this patrol."
                        action = "Check plate against approved visitor list."
                        break

        if self.battery_rule and frame.get("battery_pct", 100) <= 20 and severity == "INFO":
            event_type = "Low Battery Warning"
            severity = "MEDIUM"
            reason = f"Drone battery dropped to {frame['battery_pct']}%."
            action = "Recall drone to dock for charging."

        if severity == "INFO" and "guard" in desc:
            event_type = "Routine Patrol"
        elif severity == "INFO" and any(v in desc for v in ["suv", "van", "truck"]):
            event_type = "Vehicle Logged"

        return {
            **frame,
            "objects": objs,
            "event_type": event_type,
            "severity": severity,
            "alert_reason": reason,
            "recommended_action": action,
        }

    def repeat_objects(self):
        return {k: v for k, v in self.counts.items() if v >= 2}

    def summary(self, records):
        if not records:
            return "No frames processed yet."
        high = [r for r in records if r["severity"] == "HIGH"]
        reps = self.repeat_objects()
        rep_txt = ", ".join(f"{k} ({v}x)" for k, v in reps.items()) if reps else "no repeat vehicles"

        api_key = os.getenv("GEMINI_API_KEY")
        if api_key:
            try:
                from google import genai
                client = genai.Client(api_key=api_key)
                ctx = "\n".join(f"[{r['timestamp']}] {r['zone']} | {r['severity']} | {r['description']}" for r in records)
                resp = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents="Write a one-sentence security summary of this drone patrol:\n" + ctx,
                )
                if resp.text:
                    return resp.text.strip()
            except Exception:
                pass

        if high:
            return f"Checked {len(records)} frames: {len(high)} HIGH alert(s) found (latest at {high[-1]['zone']}), plus {rep_txt}."
        return f"Checked {len(records)} frames: no critical breaches, tracked {rep_txt}."

    def ask(self, question, records):
        q = question.lower().strip()
        if not q:
            return "Try asking: 'show high alerts', 'any repeat vehicles?', or 'what happened at main gate?'"

        if any(w in q for w in ["high", "alert", "breach", "risk", "urgent"]):
            hits = [r for r in records if r["severity"] == "HIGH"]
            if not hits:
                return "No HIGH alerts in this patrol."
            return "\n".join(f"- **{r['timestamp']} ({r['zone']})**: {r['description']}" for r in hits)

        if any(w in q for w in ["repeat", "twice", "how many"]):
            reps = self.repeat_objects()
            if not reps:
                return "No objects showed up more than once."
            return "\n".join(f"- **{k}**: seen {v} times" for k, v in reps.items())

        if "battery" in q or "low" in q:
            hits = [r for r in records if r.get("battery_pct", 100) <= 20]
            if not hits:
                return "Drone battery stayed above 20% for the entire patrol."
            return "\n".join(f"- **{r['timestamp']} ({r['zone']})**: battery at {r['battery_pct']}%" for r in hits)

        words = [w for w in re.findall(r"[a-z0-9]+", q) if len(w) > 2]
        hits = [r for r in records if any(w in (r["description"] + " " + r["zone"] + " " + r["objects_csv"]).lower() for w in words)]
        if hits:
            return "\n".join(f"- **{r['timestamp']} | {r['zone']} ({r['severity']})**: {r['description']}" for r in hits)
        return "No matching frames found. Try searching 'white suv', 'main gate', 'battery', or 'high alerts'."
