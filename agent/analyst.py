import os
import re
from collections import Counter

KNOWN_OBJECTS = [
    "white suv", "white delivery van", "blue ford f150", "ford f150",
    "suv", "delivery van", "pickup truck", "pickup", "truck", "van",
    "car", "sedan", "f150", "ford", "security guard", "intruder",
    "two people", "person", "man", "woman", "people", "dog",
]

VEHICLE_KEYWORDS = ("suv", "truck", "van", "ford", "f150", "pickup", "car", "sedan")
PERSON_KEYWORDS = ("person", "people", "man", "woman", "intruder", "two people")
HAZARD_KEYWORDS = ("fire", "smoke", "flames", "spark", "sparks", "explosion")
INTRUSION_KEYWORDS = (
    "climbing", "jumping", "breaking", "break-in", "forced",
    "tamper", "tampering", "intruder", "trespass", "trespassing",
)
UNAPPROVED_KEYWORDS = (
    "without scheduled", "without clearance", "without approval",
    "unauthorized", "unauthorised", "no clearance", "not scheduled",
    "unapproved", "unknown vehicle",
)
APPROVED_KEYWORDS = ("scheduled", "maintenance", "approved", "authorized", "authorised", "delivery")


def get_hour(ts):
    m = re.search(r"\b(\d{2}):\d{2}", ts)
    return int(m.group(1)) if m else 12


def _has_any(text, phrases):
    # Whole words only, so "fire" does not match "firewood"
    return any(re.search(r"\b" + re.escape(p) + r"\b", text) for p in phrases)


def _strip_negated(text):
    # Drops "no intruder", "no fire or smoke" before looking for threats
    return re.sub(r"\b(no|nobody|no one)\b(\s+[\w-]+(\s+(or|and)\s+[\w-]+)?)?", " ", text)


def _is_vehicle(obj_name):
    return _has_any(obj_name.lower(), VEHICLE_KEYWORDS)


def _is_person(obj_name):
    return _has_any(obj_name.lower(), PERSON_KEYWORDS)


def find_objects(text):
    t = _strip_negated(text.lower())

    found = []
    for obj in KNOWN_OBJECTS:
        pattern = r"\b" + re.escape(obj) + r"\b"
        if re.search(pattern, t) and not any(obj in x.lower() for x in found):
            found.append(obj.title())
    return found if found else ["Scene Check"]


class DroneSecurityAgent:
    def __init__(self, loiter_rule=True, restricted_rule=True, repeat_rule=True, battery_rule=True):
        self.loiter_rule = loiter_rule
        self.restricted_rule = restricted_rule
        self.repeat_rule = repeat_rule
        self.battery_rule = battery_rule
        self.counts = Counter()
        self.approved_objects = set()

    def process_frame(self, frame):
        objs = find_objects(frame["description"])
        desc = frame["description"].lower()
        zone = frame["zone"].lower()
        hour = get_hour(frame["timestamp"])
        is_night = hour >= 22 or hour < 5

        is_unapproved = _has_any(desc, UNAPPROVED_KEYWORDS)
        is_approved = (not is_unapproved) and _has_any(desc, APPROVED_KEYWORDS)
        is_departing = any(w in desc for w in ("leaving", "departing", "exiting", "exited"))

        for o in objs:
            if o != "Scene Check":
                self.counts[o] += 1
                if is_approved and _is_vehicle(o):
                    self.approved_objects.add(o)

        threat_text = _strip_negated(desc)
        has_person = _has_any(threat_text, PERSON_KEYWORDS)
        has_intruder_term = _has_any(threat_text, ("intruder", "trespass", "trespassing"))
        has_hazard = _has_any(threat_text, HAZARD_KEYWORDS)
        has_intrusion = _has_any(threat_text, INTRUSION_KEYWORDS)
        is_guard_only = ("guard" in desc) and not has_intruder_term and not has_intrusion

        event_type, severity, reason, action = "Clear Check", "INFO", "", ""

        # 1. Fire / Smoke / Safety hazard
        if has_hazard:
            event_type = "Safety Hazard"
            severity = "HIGH"
            reason = f"Potential fire or smoke detected near {frame['zone']} at {frame['timestamp']}."
            action = "Dispatch emergency response and inspect the zone immediately."

        # 2. Active intrusion / break-in / climbing / intruder
        elif has_intrusion:
            event_type = "Security Intrusion"
            severity = "HIGH"
            reason = f"Suspicious intrusion activity detected at {frame['zone']} ({frame['timestamp']})."
            action = "Alert on-site security immediately and track live feed."

        # 3. Unauthorised vehicle without clearance
        elif is_unapproved and any(_is_vehicle(o) for o in objs):
            veh = next(o for o in objs if _is_vehicle(o))
            event_type = "Unauthorised Vehicle"
            severity = "HIGH" if ("restricted" in zone or is_night) else "MEDIUM"
            reason = f"{veh} entered {frame['zone']} without scheduled clearance."
            action = "Verify vehicle authorization and alert security gate."

        # 4. Restricted zone breach
        elif self.restricted_rule and "restricted" in zone and (has_person or "unknown" in desc) and not is_guard_only:
            event_type = "Restricted Zone Breach"
            severity = "HIGH"
            reason = f"Unauthorised person in {frame['zone']} at {frame['timestamp']}."
            action = "Alert on-site security and check vault door immediately."

        # 5. After-hours loitering
        elif self.loiter_rule and is_night and (
            "loitering" in threat_text or (has_person and not is_guard_only)
        ):
            event_type = "After-Hours Loitering"
            severity = "HIGH"
            reason = f"Person spotted near {frame['zone']} during night hours."
            action = "Zoom camera to confirm and notify night guard."

        # 6. Repeat vehicle (skip approved/scheduled daytime routine & departures)
        elif self.repeat_rule:
            for o in objs:
                if _is_vehicle(o) and self.counts[o] >= 2:
                    if is_approved or o in self.approved_objects or (not is_night and is_departing):
                        continue
                    event_type = "Repeat Vehicle"
                    severity = "MEDIUM"
                    reason = f"{o} seen {self.counts[o]} times in this patrol."
                    action = "Check plate against approved visitor list."
                    break

        # 7. Low battery warning
        if self.battery_rule and frame.get("battery_pct", 100) <= 20 and severity == "INFO":
            event_type = "Low Battery Warning"
            severity = "MEDIUM"
            reason = f"Drone battery dropped to {frame['battery_pct']}%."
            action = "Recall drone to dock for charging."

        # Friendly INFO labels
        if severity == "INFO":
            if "guard" in desc and not has_intruder_term:
                event_type = "Routine Patrol"
            elif any(_is_vehicle(o) for o in objs):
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
                ctx = "\n".join(
                    f"[{r['timestamp']}] {r['zone']} | {r['severity']} | {r['description']}"
                    for r in records
                )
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
            return "Try asking: 'show high alerts', 'show medium alerts', 'what objects were seen?', or 'how many people?'"

        # Specific severity queries
        if "medium" in q:
            hits = [r for r in records if r["severity"] == "MEDIUM"]
            if not hits:
                return "No MEDIUM alerts in this patrol."
            return "\n".join(f"- **{r['timestamp']} ({r['zone']})** {r['event_type']}: {r['description']}" for r in hits)

        if "high" in q or "breach" in q or "urgent" in q or "risk" in q:
            hits = [r for r in records if r["severity"] == "HIGH"]
            if not hits:
                return "No HIGH alerts in this patrol."
            return "\n".join(f"- **{r['timestamp']} ({r['zone']})** {r['event_type']}: {r['description']}" for r in hits)

        if "alert" in q:
            hits = [r for r in records if r["severity"] in ("HIGH", "MEDIUM")]
            if not hits:
                return "No alerts in this patrol."
            return "\n".join(f"- **{r['timestamp']} | {r['severity']} ({r['zone']})**: {r['description']}" for r in hits)

        # What objects were seen?
        if "object" in q:
            if not self.counts:
                return "No specific objects detected in this patrol."
            return "\n".join(f"- **{k}**: seen {v} time(s)" for k, v in self.counts.most_common())

        # How many people?
        if ("people" in q or "person" in q) and ("how many" in q or "count" in q):
            person_counts = {k: v for k, v in self.counts.items() if _is_person(k)}
            if not person_counts:
                return "No people detected in this patrol."
            total = sum(person_counts.values())
            breakdown = ", ".join(f"{k} ({v})" for k, v in person_counts.items())
            return f"Detected **{total}** person sighting(s): {breakdown}."

        # Repeat vehicles / objects
        if any(w in q for w in ["repeat", "twice", "how many"]):
            reps = self.repeat_objects()
            if "vehicle" in q:
                reps = {k: v for k, v in reps.items() if _is_vehicle(k)}
            if not reps:
                return "No objects showed up more than once."
            return "\n".join(f"- **{k}**: seen {v} times" for k, v in reps.items())

        # Battery check
        if "battery" in q or "low" in q:
            hits = [r for r in records if r.get("battery_pct", 100) <= 20]
            if not hits:
                return "Drone battery stayed above 20% for the entire patrol."
            return "\n".join(f"- **{r['timestamp']} ({r['zone']})**: battery at {r['battery_pct']}%" for r in hits)

        # Truck synonym search
        if "truck" in q:
            hits = [
                r for r in records
                if _has_any((r["description"] + " " + r.get("objects_csv", "")).lower(), ("truck", "pickup", "f150", "ford"))
            ]
            if not hits:
                return "No truck events found in this patrol."
            return "\n".join(f"- **{r['timestamp']} | {r['zone']} ({r['severity']})**: {r['description']}" for r in hits)

        # General keyword fallback
        words = [w for w in re.findall(r"[a-z0-9]+", q) if len(w) > 2 and w not in ("show", "all", "the", "were", "was", "events", "event", "video", "what")]
        hits = [
            r for r in records
            if any(w in (r["description"] + " " + r["zone"] + " " + r.get("objects_csv", "")).lower() for w in words)
        ]
        if hits:
            return "\n".join(f"- **{r['timestamp']} | {r['zone']} ({r['severity']})**: {r['description']}" for r in hits)
        return "No matching frames found. Try searching 'white suv', 'main gate', 'battery', 'objects', or 'high alerts'."
