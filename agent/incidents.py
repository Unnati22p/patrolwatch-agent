import os
from datetime import datetime

MODEL_NAME = "gemini-3.5-flash-lite"


def _parse_ts(ts_str):
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(ts_str.strip(), fmt)
        except Exception:
            continue
    return None


def group_incidents(alerts, gap_minutes=20):
    """Group security alerts (excluding low battery) occurring within gap_minutes of each other."""
    security_alerts = [
        a for a in alerts
        if a.get("severity") in ("HIGH", "MEDIUM", "LOW")
        and "battery" not in a.get("event_type", "").lower()
    ]
    if not security_alerts:
        return []

    security_alerts.sort(key=lambda a: a.get("timestamp", ""))
    groups = [[security_alerts[0]]]

    for a in security_alerts[1:]:
        prev_ts = _parse_ts(groups[-1][-1].get("timestamp", ""))
        curr_ts = _parse_ts(a.get("timestamp", ""))
        if prev_ts and curr_ts and (curr_ts - prev_ts).total_seconds() <= gap_minutes * 60:
            groups[-1].append(a)
        else:
            groups.append([a])

    return groups


def _fallback_story(group):
    parts = [f"{a.get('timestamp', '')[-8:]} {a.get('event_type')} at {a.get('zone')}" for a in group]
    chain = " → ".join(parts)
    if len(group) == 1:
        return f"{chain}. Isolated alert; verify footage and follow standard response."
    return (
        f"{chain}. Possible connected incident based on timing. "
        "Review all linked clips and alert on-site security."
    )


def build_incident_story(group):
    """Use Gemini to write a concise narrative linking alerts in a group, or fall back safely."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return _fallback_story(group), "fallback"

    lines = [
        f"- [{a.get('timestamp')}] Zone: {a.get('zone')} | Severity: {a.get('severity')} | "
        f"Event: {a.get('event_type')} | {a.get('description')}"
        for a in group
    ]
    prompt = (
        "You are a drone security analyst. Below is a cluster of security alerts that occurred "
        "within 20 minutes of each other. Write a concise 2-sentence Incident Story:\n"
        "1) Summarize the timeline sequence with timestamps.\n"
        "2) State why it may be a possible connected incident (always use 'possible' since timing "
        "alone doesn't prove a link) and give 1 clear next step for the guard.\n\n"
        + "\n".join(lines)
    )
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(model=MODEL_NAME, contents=prompt)
        text = (resp.text or "").strip()
        return (text, "gemini") if text else (_fallback_story(group), "fallback")
    except Exception:
        return _fallback_story(group), "fallback"
