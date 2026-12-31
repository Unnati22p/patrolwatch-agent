import io
import os
from datetime import datetime, timedelta

import pandas as pd
import streamlit as st
from agent.analyst import DroneSecurityAgent
from agent.indexer import FrameIndexer
from data.scenario import SCENARIOS
from agent.llm import summarize_shift, ask_with_gemini, analyze_image
from agent.incidents import group_incidents, build_incident_story
from agent.video import sample_frames

@st.cache_data(ttl=600, show_spinner=False)
def cached_shift_summary(records_tuple, fallback_sum):
    records_list = [dict(r) for r in records_tuple]
    return summarize_shift(records_list, fallback_summary=fallback_sum)

@st.cache_data(ttl=600, show_spinner=False)
def cached_incident_story(group_tuple):
    group_list = [dict(g) for g in group_tuple]
    return build_incident_story(group_list)


st.set_page_config(page_title="PatrolWatch — Drone Security Agent", layout="wide")

st.sidebar.title("Control Panel")
scenario_name = st.sidebar.selectbox("Patrol Scenario", list(SCENARIOS.keys()))
loiter_on = st.sidebar.toggle("After-hours loitering (HIGH)", True)
restricted_on = st.sidebar.toggle("Restricted zone entry (HIGH)", True)
repeat_on = st.sidebar.toggle("Repeat vehicle (MEDIUM)", True)
battery_on = st.sidebar.toggle("Low battery alert (<=20%)", True)

st.sidebar.divider()
st.sidebar.subheader("Add Live Frame")
with st.sidebar.form("new_frame", clear_on_submit=True):
    ts = st.text_input("Time", "2026-12-29 01:30:00")
    zn = st.selectbox("Zone", ["Main Gate", "Garage", "Loading Dock", "Perimeter North", "Restricted Vault"])
    bat = st.slider("Drone Battery %", 5, 100, 72)
    ds = st.text_input("What the camera sees", "")
    submitted = st.form_submit_button("Add Frame")

if "extra" not in st.session_state or st.session_state.get("last") != scenario_name:
    st.session_state.extra = []
    st.session_state.last = scenario_name
    st.session_state.pop("last_vision", None)
    st.session_state.pop("last_video", None)

if submitted:
    try:
        ts = datetime.fromisoformat(ts.strip()).strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        st.sidebar.error("Use the time format 2026-12-29 01:30:00")
        submitted = False


if submitted and ds.strip():
    fid = len(SCENARIOS[scenario_name]) + len(st.session_state.extra) + 1
    st.session_state.extra.append({
        "frame_id": fid, "timestamp": ts, "zone": zn,
        "altitude_m": 19.0, "lat": 18.5205, "lon": 73.8565,
        "battery_pct": bat, "description": ds.strip(),
    })
    st.sidebar.success(f"Added frame #{fid}")

agent = DroneSecurityAgent(loiter_on, restricted_on, repeat_on, battery_on)
indexer = FrameIndexer(":memory:")
for f in SCENARIOS[scenario_name] + st.session_state.extra:
    indexer.add_record(agent.process_frame(f))

records = indexer.get_all()
alerts = [r for r in records if r["severity"] in ("HIGH", "MEDIUM", "LOW")]
high_n = sum(1 for r in records if r["severity"] == "HIGH")

st.title("PatrolWatch — Drone Security Analyst Agent")
st.caption("Tracks drone telemetry and video frame descriptions, flags security or battery risks, and indexes every frame for search.")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Frames", len(records))
c2.metric("Alerts", len(alerts), f"{high_n} HIGH" if high_n else "None", delta_color="inverse" if high_n else "normal")
c3.metric("Repeat Objects", len(agent.repeat_objects()))
c4.metric("Zones Covered", len({r["zone"] for r in records}))

fallback_sum = agent.summary(records)
records_key = tuple(tuple(sorted(r.items())) for r in records)
summary_text, sum_mode = cached_shift_summary(records_key, fallback_sum)
if sum_mode != "gemini":
    cached_shift_summary.clear(records_key, fallback_sum)
label = "Gemini" if sum_mode == "gemini" else "Rule Fallback"
st.info(f"**Shift Summary ({label}):** {summary_text}")

t1, t2, t3, t4, t5, t6 = st.tabs(["Alerts", "All Logs", "Search Index", "Ask Agent", "Analyze Image", "Analyze Video"])


with t1:
    if not alerts:
        st.success("No alerts raised in this shift.")
    incidents = group_incidents(alerts, gap_minutes=20)
    if incidents:
        st.subheader("Incident Story")
        for idx, group in enumerate(incidents, 1):
            group_key = tuple(tuple(sorted(a.items())) for a in group)
            story_text, story_mode = cached_incident_story(group_key)
            if story_mode != "gemini":
                cached_incident_story.clear(group_key)
            mode_label = "Gemini" if story_mode == "gemini" else "Rule Fallback"
            with st.container(border=True):
                st.markdown(f"**Incident #{idx}** ({len(group)} linked alerts) — *{mode_label}*")
                st.write(story_text)
        st.divider()

    for a in alerts:
        with st.container(border=True):
            st.markdown(f"**[{a['severity']}] {a['event_type']}** — `{a['timestamp']}` | {a['zone']} | Battery: {a['battery_pct']}%")
            st.write(a["description"])
            st.caption(f"Why: {a['alert_reason']} | Action: {a['recommended_action']}")

with t2:
    cols = ["frame_id", "timestamp", "zone", "altitude_m", "battery_pct", "objects_csv", "severity", "description"]
    df_logs = pd.DataFrame(records)
    st.dataframe(df_logs[cols], use_container_width=True, hide_index=True)

    st.download_button(
        "Download Logs as CSV",
        data=df_logs[cols].to_csv(index=False).encode("utf-8"),
        file_name="patrolwatch_logs.csv",
        mime="text/csv",
    )

    m1, m2 = st.columns(2)
    with m1:
        st.subheader("Drone Patrol Path")
        st.map(df_logs[["lat", "lon"]])
    with m2:
        st.subheader("Battery Over Time (%)")
        st.line_chart(df_logs.set_index("timestamp")["battery_pct"])


with t3:
    a, b, c = st.columns([2, 1, 1])
    kw = a.text_input("Keyword / object", placeholder="e.g. White SUV, loitering")
    zf = b.selectbox("Zone", ["All Zones", "Main Gate", "Garage", "Loading Dock", "Perimeter North", "Restricted Vault"])
    sf = c.selectbox("Severity", ["All", "HIGH", "MEDIUM", "LOW", "INFO"])
    res = indexer.search(kw, zf, sf)
    st.write(f"{len(res)} match(es)")
    if res:
        st.dataframe(pd.DataFrame(res)[["frame_id", "timestamp", "zone", "battery_pct", "objects_csv", "severity", "description"]], use_container_width=True, hide_index=True)

with t4:
    q = st.text_input("Ask about this patrol", placeholder="e.g. which vehicles repeated? or check low battery")
    if q:
        fallback_ans = agent.ask(q, records)
        answer_text, ans_mode = ask_with_gemini(q, records, fallback_answer=fallback_ans)
        st.markdown(answer_text)
        st.caption(
            "Answered via: Gemini (gemini-3.5-flash-lite)"
            if ans_mode == "gemini"
            else "Answered via: Rule-based fallback"
        )

with t5:
    st.subheader("Analyze Drone Image (Gemini Vision)")
    st.caption("Upload an aerial or security camera image. Gemini describes what it sees, then your rule engine decides the alert.")

    col_a, col_b = st.columns(2)
    with col_a:
        img_time = st.text_input("Capture Time", value="2026-12-29 01:45:00", key="img_time")
        img_zone = st.selectbox(
            "Zone",
            ["Main Gate", "Garage", "Loading Dock", "Perimeter North", "Restricted Vault"],
            key="img_zone",
        )
    with col_b:
        img_battery = st.slider("Drone Battery %", 0, 100, 75, key="img_battery")
        uploaded_img = st.file_uploader("Upload JPG or PNG", type=["jpg", "jpeg", "png"])
    sample_img_path = "data/sample_image.jpg"
    if not uploaded_img and os.path.exists(sample_img_path) and st.checkbox("Use the sample photo"):
        with open(sample_img_path, "rb") as fh:
            uploaded_img = io.BytesIO(fh.read())
        uploaded_img.type = "image/jpeg"

    if uploaded_img:
        st.image(uploaded_img, caption="Uploaded Frame", use_container_width=True)
        if st.button("Analyze Image & Run Rules"):
            with st.spinner("Analyzing image with Gemini Vision..."):
                desc, err = analyze_image(uploaded_img.getvalue(), uploaded_img.type)
            if err:
                st.warning(f"Vision error: {err}")
            else:
                frame = {
                    "frame_id": len(records) + 1,
                    "timestamp": img_time,
                    "zone": img_zone,
                    "altitude_m": 19.0,
                    "lat": 18.5205,
                    "lon": 73.8565,
                    "battery_pct": img_battery,
                    "description": desc,
                }
                st.session_state.extra.append(frame)
                result = agent.process_frame(frame)
                st.session_state.last_vision = {
                    "frame_id": frame["frame_id"],
                    "desc": desc,
                    "result": result,
                }
                st.rerun()

    if "last_vision" in st.session_state:
        lv = st.session_state.last_vision
        st.info(f"**Gemini Vision description:** {lv['desc']}")
        res = lv["result"]
        sev = res.get("severity", "INFO")
        if sev in ("HIGH", "MEDIUM", "LOW"):
            st.error(f"**[{sev}] {res.get('event_type')}** — {res.get('alert_reason')} | Action: {res.get('recommended_action')}")
        else:
            st.success("**[INFO]** No security alert triggered by your rules.")
        st.success(f"Saved as Frame #{lv['frame_id']} — now visible in **All Logs**, **Search Index**, and **Ask Agent**.")


with t6:
    st.subheader("Analyze Drone Video (Gemini Vision)")
    st.caption("Upload a short clip. Up to 6 evenly spaced frames are described by Gemini, checked by the rules and indexed. A vehicle seen throughout one clip counts as one sighting.")

    v_time = st.text_input("Clip Start Time", value="2026-12-29 01:50:00", key="vid_time")
    v_zone = st.selectbox(
        "Zone",
        ["Main Gate", "Garage", "Loading Dock", "Perimeter North", "Restricted Vault"],
        key="vid_zone",
    )
    v_battery = st.slider("Drone Battery %", 0, 100, 70, key="vid_battery")
    clip = st.file_uploader("Upload MP4 or MOV", type=["mp4", "mov"], key="vid_file")
    sample_path = "data/sample_clip.mp4"
    if not clip and os.path.exists(sample_path) and st.checkbox("Use the sample clip"):
        with open(sample_path, "rb") as fh:
            clip = io.BytesIO(fh.read())
        clip.name = "sample_clip.mp4"

    if clip:
        st.video(clip)
        if st.button("Analyze Video & Run Rules"):
            try:
                start = datetime.fromisoformat(v_time.strip())
            except ValueError:
                start = None
                st.error("Use the time format 2026-12-29 01:50:00")
            if start:
                with st.spinner("Sampling frames and analyzing with Gemini Vision..."):
                    sampled = sample_frames(clip.getvalue(), suffix="." + clip.name.rsplit(".", 1)[-1])
                    results, errors = [], []
                    visit_id = f"clip-{len(records) + 1}"
                    for offset, jpg in sampled:
                        desc, err = analyze_image(jpg, "image/jpeg")
                        if err:
                            errors.append(f"Frame at {offset:.1f}s: {err}")
                            continue
                        frame = {
                            "frame_id": len(records) + len(results) + 1,
                            "visit_id": visit_id,
                            "timestamp": (start + timedelta(seconds=int(offset))).strftime("%Y-%m-%d %H:%M:%S"),
                            "zone": v_zone,
                            "altitude_m": 19.0,
                            "lat": 18.5205,
                            "lon": 73.8565,
                            "battery_pct": v_battery,
                            "description": desc,
                        }
                        st.session_state.extra.append(frame)
                        results.append({"offset": offset, "image": jpg, "result": agent.process_frame(frame)})
                if not sampled:
                    st.error("Could not read this video. Try a short MP4.")
                st.session_state.last_video = {"results": results, "errors": errors}
                st.rerun()

    if "last_video" in st.session_state:
        lv = st.session_state.last_video
        for e in lv["errors"]:
            st.warning(e)
        if not lv["results"]:
            st.warning("No frames were analyzed.")
        for item in lv["results"]:
            r = item["result"]
            with st.container(border=True):
                left, right = st.columns([1, 2])
                left.image(item["image"], caption=f"{item['offset']:.1f}s into clip")
                right.markdown(f"**[{r['severity']}] {r['event_type']}** — `{r['timestamp']}`")
                right.write(r["description"])
