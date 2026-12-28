import os
import json
import time
from datetime import datetime
import pandas as pd
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(
    page_title="IELTS 2027 CD Mock Exam Simulator",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

HISTORY_FILE = "ielts_history.csv"
TARGET_BAND = 7.5

# Official CD-IELTS style CSS
st.markdown("""
<style>
.cd-header {
    background-color: #1f2937;
    color: #ffffff;
    padding: 12px 20px;
    border-radius: 8px;
    margin-bottom: 16px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-family: 'Segoe UI', Arial, sans-serif;
}
.cd-badge {
    background-color: #b91c1c;
    color: white;
    padding: 4px 10px;
    border-radius: 4px;
    font-weight: 700;
    font-size: 0.85rem;
    letter-spacing: 0.5px;
}
.cd-panel {
    background-color: #f9fafb;
    border: 1px solid #d1d5db;
    border-radius: 6px;
    padding: 16px;
    margin-bottom: 12px;
    color: #111827;
}
.trf-box {
    border: 2px solid #1f2937;
    border-radius: 8px;
    padding: 20px;
    background-color: #ffffff;
    color: #111827;
}
</style>
""", unsafe_allow_html=True)

# --- Band conversion tables (Academic) ---
def raw_to_listening_band(raw: int) -> float:
    table = [
        (39, 9.0), (37, 8.5), (35, 8.0), (32, 7.5), (30, 7.0),
        (26, 6.5), (23, 6.0), (18, 5.5), (16, 5.0), (13, 4.5), (10, 4.0)
    ]
    for thresh, band in table:
        if raw >= thresh:
            return band
    return 3.5

def raw_to_reading_band(raw: int) -> float:
    table = [
        (39, 9.0), (37, 8.5), (35, 8.0), (33, 7.5), (30, 7.0),
        (27, 6.5), (23, 6.0), (19, 5.5), (15, 5.0), (13, 4.5), (10, 4.0)
    ]
    for thresh, band in table:
        if raw >= thresh:
            return band
    return 3.5

def round_ielts_overall(scores: list) -> float:
    if not scores:
        return 0.0
    avg = sum(scores) / len(scores)
    frac = avg - int(avg)
    if frac < 0.25:
        return float(int(avg))
    elif frac < 0.75:
        return int(avg) + 0.5
    else:
        return float(int(avg) + 1)

def load_history() -> pd.DataFrame:
    if os.path.exists(HISTORY_FILE):
        return pd.read_csv(HISTORY_FILE)
    return pd.DataFrame(columns=["date", "exam_id", "listening", "reading", "writing", "speaking", "overall"])

def save_trf(l_band, r_band, w_band, s_band, overall):
    df = load_history()
    new_row = {
        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "exam_id": st.session_state.get("exam_id", "CD-2027-01"),
        "listening": l_band,
        "reading": r_band,
        "writing": w_band,
        "speaking": s_band,
        "overall": overall,
    }
    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    df.to_csv(HISTORY_FILE, index=False)

# --- Default Realistic 2027 Mock Exam Bank ---
DEFAULT_EXAM = {
    "id": "CD-2027-MOCK-01",
    "listening": {
        "transcript": """**Section 1 — Community Sports Centre Membership**
Receptionist: Good morning, Greenfield Sports Centre. How can I help you?
Caller: Hi, I'd like to enquire about a peak-time membership. My name is David Miller, that's M-I-L-L-E-R.
Receptionist: Great. Our peak membership covers the gym, swimming pool, and sauna. It costs £48 per month if you sign up for a 12-month contract, or £55 rolling monthly.
Caller: I'll take the 12-month option. Do you have badminton courts?
Receptionist: Yes, courts are open from 6:30 AM until 10:00 PM. Peak booking is £12 per hour, and you can reserve up to seven days in advance using our mobile app.
Caller: Perfect. Also, is parking free?
Receptionist: Free for the first two hours, after that it's £2.50 per hour.""",
        "questions": [
            {"id": 1, "q": "Caller's surname:", "type": "text", "ans": "miller"},
            {"id": 2, "q": "Monthly fee on a 12-month contract (£):", "type": "text", "ans": "48"},
            {"id": 3, "q": "Closing time for badminton courts:", "type": "mcq", "options": ["9:00 PM", "9:30 PM", "10:00 PM", "11:00 PM"], "ans": "10:00 PM"},
            {"id": 4, "q": "Maximum days in advance to book a court:", "type": "text", "ans": "7"},
            {"id": 5, "q": "Free parking duration (hours):", "type": "text", "ans": "2"},
        ],
    },
    "reading": {
        "passage_title": "Passage 1 — Urban Micro-Forests and City Cooling",
        "passage": """In rapidly expanding metropolitan areas across Asia and Europe, urban planners are turning to the Miyawaki method to combat the urban heat island effect. Developed by Japanese botanist Akira Miyawaki, this technique involves planting dozens of native tree, shrub, and ground-cover species densely within small plots—sometimes no larger than a tennis court.

Because the saplings compete intensely for sunlight, they grow up to ten times faster than trees in conventional plantations and become self-sustaining after approximately three years. Studies conducted in Hyderabad, Tokyo, and Rotterdam indicate that mature micro-forests can lower ambient summer temperatures within a 50-metre radius by 2 to 4 degrees Celsius compared to adjacent concrete zones.

Critics, however, point out that initial soil preparation and dense planting make micro-forests significantly more expensive per square metre than traditional parks. Moreover, because they are designed as dense ecological sanctuaries rather than open lawns, they offer limited space for recreational sports.""",
        "questions": [
            {"id": 1, "q": "The Miyawaki method uses exclusively non-native ornamental plants.", "type": "mcq", "options": ["TRUE", "FALSE", "NOT GIVEN"], "ans": "FALSE"},
            {"id": 2, "q": "Saplings in a micro-forest become self-sustaining after roughly how many years?", "type": "mcq", "options": ["1 year", "3 years", "5 years", "10 years"], "ans": "3 years"},
            {"id": 3, "q": "Micro-forests can reduce nearby summer temperatures by up to 4°C.", "type": "mcq", "options": ["TRUE", "FALSE", "NOT GIVEN"], "ans": "TRUE"},
            {"id": 4, "q": "Micro-forests are cheaper per square metre to establish than conventional parks.", "type": "mcq", "options": ["TRUE", "FALSE", "NOT GIVEN"], "ans": "FALSE"},
            {"id": 5, "q": "All major European cities plan to replace open parks with micro-forests by 2030.", "type": "mcq", "options": ["TRUE", "FALSE", "NOT GIVEN"], "ans": "NOT GIVEN"},
        ],
    },
    "writing": {
        "task1": "The chart below shows the percentage of households using renewable energy in four countries between 2015 and 2025. Summarise the information by selecting and reporting the main features, and make comparisons where relevant. (Write at least 150 words.)",
        "task2": "In many countries, artificial intelligence is increasingly used in education and workplace recruitment. Do the advantages of this development outweigh the disadvantages? (Write at least 250 words.)",
    },
    "speaking": {
        "part1": "1. Do you work or are you a student?\n2. What do you enjoy most about your daily routine?\n3. How often do you use public transport in your city?",
        "part2": "Describe a skill you learned that has helped you in your career or studies.\nYou should say:\n- what the skill is\n- how you learned it\n- how long it took to learn\n- and explain why this skill is valuable to you.",
        "part3": "1. Why do some adults find it harder to learn new skills than children?\n2. How has online education changed the way people prepare for careers?",
    },
}

# --- Gemini API Helpers ---
def get_client(api_key: str):
    return genai.Client(api_key=api_key)

def grade_writing_gemini(api_key: str, task1_prompt: str, task1_resp: str, task2_prompt: str, task2_resp: str) -> dict:
    client = get_client(api_key)
    sys_inst = f"""You are a strict official IELTS Writing examiner (2027 standard). Target Band: {TARGET_BAND}.
Grade BOTH Task 1 (1/3 weight) and Task 2 (2/3 weight) realistically.
Return ONLY valid JSON:
{{
  "overall_band": 6.5,
  "criteria": [
    {{"name": "Task Achievement / Response", "band": 6.5, "feedback": "..."}},
    {{"name": "Coherence & Cohesion", "band": 6.5, "feedback": "..."}},
    {{"name": "Lexical Resource", "band": 6.0, "feedback": "..."}},
    {{"name": "Grammatical Range & Accuracy", "band": 6.5, "feedback": "..."}}
  ],
  "top_fixes": ["quote -> fix", "quote -> fix", "quote -> fix"],
  "band_8_rewrite": "Full Band 8.0 rewrite of Task 2 keeping the student's ideas."
}}"""
    content = f"TASK 1 PROMPT:\n{task1_prompt}\nTASK 1 ANSWER:\n{task1_resp}\n\nTASK 2 PROMPT:\n{task2_prompt}\nTASK 2 ANSWER:\n{task2_resp}"
    r = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=content,
        config=types.GenerateContentConfig(system_instruction=sys_inst, response_mime_type="application/json", temperature=0.2),
    )
    return json.loads(r.text)

def grade_speaking_gemini(api_key: str, part1: str, part2: str, part3: str) -> dict:
    client = get_client(api_key)
    sys_inst = f"""You are a strict official IELTS Speaking examiner (2027 standard). Target Band: {TARGET_BAND}.
Evaluate Parts 1, 2, and 3 together realistically.
Return ONLY valid JSON:
{{
  "overall_band": 6.5,
  "criteria": [
    {{"name": "Fluency & Coherence", "band": 6.5, "feedback": "..."}},
    {{"name": "Lexical Resource", "band": 6.0, "feedback": "..."}},
    {{"name": "Grammatical Range & Accuracy", "band": 6.5, "feedback": "..."}},
    {{"name": "Pronunciation (estimated)", "band": 6.5, "feedback": "..."}}
  ],
  "top_fixes": ["quote -> fix", "quote -> fix", "quote -> fix"],
  "band_8_rewrite": "Full Band 8.0 spoken answer for Part 2."
}}"""
    content = f"PART 1:\n{part1}\n\nPART 2:\n{part2}\n\nPART 3:\n{part3}"
    r = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=content,
        config=types.GenerateContentConfig(system_instruction=sys_inst, response_mime_type="application/json", temperature=0.2),
    )
    return json.loads(r.text)

# --- Session State Init ---
if "exam" not in st.session_state:
    st.session_state.exam = DEFAULT_EXAM
if "exam_id" not in st.session_state:
    st.session_state.exam_id = DEFAULT_EXAM["id"]
if "scores" not in st.session_state:
    st.session_state.scores = {"L": None, "R": None, "W": None, "S": None}
if "timer_end" not in st.session_state:
    st.session_state.timer_end = None

# --- Sidebar ---
st.sidebar.markdown("## 🎓 CD-IELTS 2027")
api_key = st.sidebar.text_input("Gemini API Key", value=os.environ.get("GEMINI_API_KEY", ""), type="password")
candidate_name = st.sidebar.text_input("Candidate Name", value="Kethan Seelam")
st.sidebar.caption(f"Exam ID: `{st.session_state.exam_id}` | Target: **{TARGET_BAND}**")

st.sidebar.markdown("---")
st.sidebar.markdown("### ⏱️ Section Timer")
preset = st.sidebar.selectbox("Preset", ["Listening (30m)", "Reading (60m)", "Writing (60m)", "Speaking Prep (1m)", "Speaking Talk (2m)"])
pmap = {"Listening (30m)": 1800, "Reading (60m)": 3600, "Writing (60m)": 3600, "Speaking Prep (1m)": 60, "Speaking Talk (2m)": 120}
c1, c2 = st.sidebar.columns(2)
if c1.button("Start", use_container_width=True):
    st.session_state.timer_end = time.time() + pmap[preset]
if c2.button("Reset", use_container_width=True):
    st.session_state.timer_end = None

if st.session_state.timer_end:
    rem = max(0, int(st.session_state.timer_end - time.time()))
    m, s = divmod(rem, 60)
    if rem == 0:
        st.sidebar.error("⏰ TIME EXPIRED — SUBMIT SECTION")
    else:
        st.sidebar.info(f"Time remaining: **{m:02d}:{s:02d}**")

# --- Top Official Exam Header ---
st.markdown(
    f"""<div class="cd-header">
    <div><span class="cd-badge">IELTS ACADEMIC</span> &nbsp; <b>Computer-Delivered Mock Exam (2027)</b></div>
    <div>Candidate: <b>{candidate_name}</b> &nbsp;|&nbsp; ID: <b>{st.session_state.exam_id}</b></div>
    </div>""",
    unsafe_allow_html=True,
)

tab_l, tab_r, tab_w, tab_s, tab_trf = st.tabs([
    "🎧 1. Listening", "📖 2. Reading", "✍️ 3. Writing", "🎙️ 4. Speaking", "📄 Test Report Form (TRF)"
])

exam = st.session_state.exam

# === LISTENING ===
with tab_l:
    left, right = st.columns([1.15, 1])
    with left:
        st.markdown('<div class="cd-panel"><b>Audio Transcript (Read once or use browser Read Aloud)</b></div>', unsafe_allow_html=True)
        st.markdown(exam["listening"]["transcript"])
    with right:
        st.markdown("#### Questions 1–5")
        l_answers = {}
        for q in exam["listening"]["questions"]:
            if q["type"] == "mcq":
                l_answers[q["id"]] = st.radio(f"Q{q['id']}. {q['q']}", q["options"], key=f"l_{q['id']}")
            else:
                l_answers[q["id"]] = st.text_input(f"Q{q['id']}. {q['q']}", key=f"l_{q['id']}")
        if st.button("Submit Listening Section", type="primary", use_container_width=True):
            correct = sum(
                1 for q in exam["listening"]["questions"]
                if str(l_answers[q["id"]]).strip().lower() == str(q["ans"]).strip().lower()
            )
            scaled_raw = int(round((correct / len(exam["listening"]["questions"])) * 40))
            band = raw_to_listening_band(scaled_raw)
            st.session_state.scores["L"] = band
            st.success(f"Listening Score: {correct}/{len(exam['listening']['questions'])} correct → Estimated Band **{band:.1f}**")

# === READING ===
with tab_r:
    left, right = st.columns([1.2, 1])
    with left:
        st.markdown(f'<div class="cd-panel"><b>{exam["reading"]["passage_title"]}</b></div>', unsafe_allow_html=True)
        st.write(exam["reading"]["passage"])
    with right:
        st.markdown("#### Questions 1–5")
        r_answers = {}
        for q in exam["reading"]["questions"]:
            r_answers[q["id"]] = st.radio(f"Q{q['id']}. {q['q']}", q["options"], key=f"r_{q['id']}")
        if st.button("Submit Reading Section", type="primary", use_container_width=True):
            correct = sum(
                1 for q in exam["reading"]["questions"]
                if str(r_answers[q["id"]]).strip().lower() == str(q["ans"]).strip().lower()
            )
            scaled_raw = int(round((correct / len(exam["reading"]["questions"])) * 40))
            band = raw_to_reading_band(scaled_raw)
            st.session_state.scores["R"] = band
            st.success(f"Reading Score: {correct}/{len(exam['reading']['questions'])} correct → Estimated Band **{band:.1f}**")

# === WRITING ===
with tab_w:
    st.markdown("#### Task 1 (Recommended: 20 minutes, 150+ words)")
    w1_l, w1_r = st.columns([1, 1.3])
    w1_l.info(exam["writing"]["task1"])
    t1_text = w1_r.text_area("Your Task 1 Answer", height=180, key="t1_ans")
    w1_r.caption(f"Words: **{len(t1_text.split()) if t1_text.strip() else 0}** / 150 min")

    st.markdown("---")
    st.markdown("#### Task 2 (Recommended: 40 minutes, 250+ words)")
    w2_l, w2_r = st.columns([1, 1.3])
    w2_l.info(exam["writing"]["task2"])
    t2_text = w2_r.text_area("Your Task 2 Answer", height=240, key="t2_ans")
    w2_r.caption(f"Words: **{len(t2_text.split()) if t2_text.strip() else 0}** / 250 min")

    if st.button("Submit & Grade Writing (Task 1 + Task 2)", type="primary", use_container_width=True):
        if not api_key:
            st.error("Add your Gemini API key in the sidebar to grade Writing.")
        elif len(t2_text.split()) < 30:
            st.warning("Write a fuller Task 2 essay before submitting.")
        else:
            with st.spinner("Examiner grading Writing Task 1 & 2..."):
                res = grade_writing_gemini(api_key, exam["writing"]["task1"], t1_text, exam["writing"]["task2"], t2_text)
                st.session_state.scores["W"] = res["overall_band"]
                st.metric("Writing Band", f"{res['overall_band']:.1f}", delta=f"{res['overall_band']-TARGET_BAND:+.1f} vs {TARGET_BAND}")
                cols = st.columns(4)
                for col, c in zip(cols, res["criteria"]):
                    col.metric(c["name"], f"{c['band']:.1f}")
                    col.caption(c["feedback"])
                st.markdown("**Top Fixes:**")
                for f in res["top_fixes"]:
                    st.write(f"- {f}")
                with st.expander("✨ Band 8.0 Rewrite (Task 2)", expanded=True):
                    st.write(res["band_8_rewrite"])

# === SPEAKING ===
with tab_s:
    st.caption("Tip: Use `Fn` twice (Mac) or `Win + H` (Windows) inside each box to speak your answer live.")
    sc1, sc2 = st.columns(2)
    sc1.markdown("**Part 1 — Introduction**")
    sc1.info(exam["speaking"]["part1"])
    s1 = sc2.text_area("Part 1 Transcript", height=120, key="s1_ans")

    st.markdown("---")
    sc3, sc4 = st.columns(2)
    sc3.markdown("**Part 2 — Cue Card (1m prep, 2m talk)**")
    sc3.info(exam["speaking"]["part2"])
    s2 = sc4.text_area("Part 2 Transcript", height=160, key="s2_ans")

    st.markdown("---")
    sc5, sc6 = st.columns(2)
    sc5.markdown("**Part 3 — Discussion**")
    sc5.info(exam["speaking"]["part3"])
    s3 = sc6.text_area("Part 3 Transcript", height=120, key="s3_ans")

    if st.button("Submit & Grade Speaking (Parts 1–3)", type="primary", use_container_width=True):
        if not api_key:
            st.error("Add your Gemini API key in the sidebar to grade Speaking.")
        elif len((s1 + s2 + s3).split()) < 20:
            st.warning("Provide fuller spoken answers before submitting.")
        else:
            with st.spinner("Examiner grading Speaking Parts 1–3..."):
                res = grade_speaking_gemini(api_key, s1, s2, s3)
                st.session_state.scores["S"] = res["overall_band"]
                st.metric("Speaking Band", f"{res['overall_band']:.1f}", delta=f"{res['overall_band']-TARGET_BAND:+.1f} vs {TARGET_BAND}")
                cols = st.columns(4)
                for col, c in zip(cols, res["criteria"]):
                    col.metric(c["name"], f"{c['band']:.1f}")
                    col.caption(c["feedback"])
                st.markdown("**Top Fixes:**")
                for f in res["top_fixes"]:
                    st.write(f"- {f}")
                with st.expander("✨ Band 8.0 Spoken Model (Part 2)", expanded=True):
                    st.write(res["band_8_rewrite"])

# === OFFICIAL TEST REPORT FORM (TRF) ===
with tab_trf:
    s = st.session_state.scores
    available = [v for v in s.values() if v is not None]
    overall = round_ielts_overall(available) if len(available) == 4 else (round_ielts_overall(available) if available else 0.0)

    st.markdown(f"""
    <div class="trf-box">
        <h3>📄 IELTS ACADEMIC — TEST REPORT FORM (SIMULATION)</h3>
        <p><b>Candidate:</b> {candidate_name} &nbsp;|&nbsp; <b>Date:</b> {datetime.now().strftime('%d %b %Y')} &nbsp;|&nbsp; <b>Test ID:</b> {st.session_state.exam_id}</p>
        <hr/>
    </div>
    """, unsafe_allow_html=True)

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Listening", f"{s['L']:.1f}" if s["L"] is not None else "—")
    m2.metric("Reading", f"{s['R']:.1f}" if s["R"] is not None else "—")
    m3.metric("Writing", f"{s['W']:.1f}" if s["W"] is not None else "—")
    m4.metric("Speaking", f"{s['S']:.1f}" if s["S"] is not None else "—")
    m5.metric("OVERALL BAND", f"{overall:.1f}" if available else "—", delta=f"{overall-TARGET_BAND:+.1f} vs {TARGET_BAND}" if available else None)

    if len(available) == 4 and st.button("Save Full Mock Result to History"):
        save_trf(s["L"], s["R"], s["W"], s["S"], overall)
        st.success("Saved to mock exam history!")

    st.markdown("#### Past Mock Exam History")
    df = load_history()
    if df.empty:
        st.caption("Complete all 4 sections to save your first official Test Report Form.")
    else:
        st.dataframe(df.sort_values("date", ascending=False), use_container_width=True)
