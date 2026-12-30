import os

MODEL_NAME = "gemini-3.5-flash-lite"


def _get_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None
    try:
        from google import genai
        return genai.Client(api_key=api_key)
    except Exception:
        return None


def _format_records(records):
    lines = []
    for r in records:
        ts = r.get("timestamp", "unknown time")
        zone = r.get("zone", "unknown zone")
        sev = r.get("severity", "INFO")
        ev = r.get("event_type", "Log")
        desc = r.get("description", "")
        bat = r.get("battery_pct", "")
        lines.append(
            f"- [{ts}] Zone: {zone} | Severity: {sev} | Event: {ev} | Battery: {bat}% | {desc}"
        )
    return "\n".join(lines)


def summarize_shift(records, fallback_summary=""):
    """Return a concise one-sentence shift summary using Gemini, or fall back safely."""
    client = _get_client()
    if not client or not records:
        return fallback_summary, "fallback"

    prompt = (
        "You are a drone security analyst. Write exactly ONE concise sentence summarizing "
        "this patrol shift for a property owner. Highlight the most important alerts, "
        "repeat vehicles, or battery warnings if any, or state clearly if the shift was quiet.\n\n"
        f"Patrol records:\n{_format_records(records)}"
    )
    try:
        resp = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
        )
        text = (resp.text or "").strip()
        return (text, "gemini") if text else (fallback_summary, "fallback")
    except Exception:
        return fallback_summary, "fallback"


def ask_with_gemini(question, records, fallback_answer=""):
    """Answer a follow-up question strictly from the logged patrol records, citing timestamps."""
    client = _get_client()
    if not client or not records:
        return fallback_answer, "fallback"

    prompt = (
        "You are a drone security analyst assistant. Answer the operator's question "
        "ONLY using the patrol records provided below. Do not invent facts. "
        "Always cite the relevant timestamp(s) (e.g., 00:19) in your answer. "
        "If the records do not contain enough information, say so plainly.\n\n"
        f"Patrol records:\n{_format_records(records)}\n\n"
        f"Operator question: {question}"
    )
    try:
        resp = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
        )
        text = (resp.text or "").strip()
        return (text, "gemini") if text else (fallback_answer, "fallback")
    except Exception:
        return fallback_answer, "fallback"

def analyze_image(image_bytes, mime_type="image/jpeg"):
    """Describe an uploaded surveillance image in 1–2 concise sentences using Gemini Vision."""
    client = _get_client()
    if not client:
        return None, "GEMINI_API_KEY is not configured."

    try:
        from google.genai import types

        prompt = (
            "You are a security drone camera analyst. Describe this surveillance image "
            "in 1 to 2 concise sentences. Focus only on visible people, vehicles "
            "(include color and type if visible), actions (e.g., parked, loitering, "
            "entering, climbing), or safety hazards (fire, smoke, broken lock). "
            "If nothing suspicious is visible, say so clearly."
        )
        resp = client.models.generate_content(
            model=MODEL_NAME,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                prompt,
            ],
        )
        text = (resp.text or "").strip()
        return (text, None) if text else (None, "Empty response from Gemini Vision.")
    except Exception as e:
        return None, str(e)

