import os
import json
import asyncio
import tempfile
from datetime import datetime
import pandas as pd
import matplotlib.pyplot as plt
import streamlit as st
import streamlit.components.v1 as components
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

st.markdown("""
<style>
.cd-header {
    background-color: #1f2937;
    color: #ffffff;
    padding: 12px 20px;
    border-radius: 8px;
    margin-bottom: 14px;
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
}
.cd-panel {
    background-color: #f9fafb;
    border: 1px solid #d1d5db;
    border-radius: 6px;
    padding: 16px;
    margin-bottom: 12px;
    color: #111827;
}
.nav-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 10px;
}
.nav-btn {
    padding: 4px 10px;
    border-radius: 4px;
    font-size: 0.8rem;
    font-weight: 600;
    border: 1px solid #9ca3af;
}
.nav-ans { background: #16a34a; color: white; border-color: #15803d; }
.nav-flag { background: #d97706; color: white; border-color: #b45309; }
.nav-open { background: #f3f4f6; color: #111827; }
.trf-box {
    border: 2px solid #1f2937;
    border-radius: 8px;
    padding: 20px;
    background-color: #ffffff;
    color: #111827;
}
</style>
""", unsafe_allow_html=True)

def render_live_timer(seconds: int, label: str = "EXAM TIMER"):
    components.html(f"""
    <div style="font-family: 'Segoe UI', monospace; background:#111827; color:#f9fafb; padding:10px 14px; border-radius:6px; display:flex; justify-content:space-between; align-items:center;">
      <span style="font-size:0.8rem; color:#9ca3af;">{label}</span>
      <span id="timer" style="font-size:1.35rem; font-weight:700; color:#34d399;">--:--</span>
    </div>
    <script>
      let remaining = {seconds};
      const el = document.getElementById("timer");
      function tick() {{
        const h = Math.floor(remaining / 3600);
        const m = Math.floor((remaining % 3600) / 60);
        const s = remaining % 60;
        const pad = n => String(n).padStart(2, '0');
        el.textContent = (h > 0 ? pad(h) + ':' : '') + pad(m) + ':' + pad(s);
        if (remaining <= 300) el.style.color = '#f87171';
        if (remaining > 0) {{ remaining--; setTimeout(tick, 1000); }}
        else {{ el.textContent = "00:00 (TIME UP)"; }}
      }}
      tick();
    </script>
    """, height=56)

def generate_tts_audio(text: str, voice: str = "en-GB-RyanNeural") -> bytes:
    import edge_tts
    async def _run():
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as f:
            out_path = f.name
        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(out_path)
        with open(out_path, "rb") as f:
            data = f.read()
        os.remove(out_path)
        return data
    return asyncio.run(_run())

def build_task1_chart(chart_data: dict):
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    years = chart_data["years"]
    for series_name, values in chart_data["series"].items():
        ax.plot(years, values, marker="o", linewidth=2, label=series_name)
    ax.set_title(chart_data["title"], fontsize=11, fontweight="bold")
    ax.set_ylabel(chart_data.get("ylabel", "Percentage (%)"))
    ax.set_xlabel("Year")
    ax.grid(True, linestyle="--", alpha=0.5)
    ax.legend(fontsize=8)
    plt.tight_layout()
    return fig

def raw_to_listening_band(raw: int) -> float:
    for thresh, band in [(39,9.0),(37,8.5),(35,8.0),(32,7.5),(30,7.0),(26,6.5),(23,6.0),(18,5.5),(16,5.0),(13,4.5),(10,4.0)]:
        if raw >= thresh: return band
    return 3.5

def raw_to_reading_band(raw: int) -> float:
    for thresh, band in [(39,9.0),(37,8.5),(35,8.0),(33,7.5),(30,7.0),(27,6.5),(23,6.0),(19,5.5),(15,5.0),(13,4.5),(10,4.0)]:
        if raw >= thresh: return band
    return 3.5

def round_ielts_overall(scores: list) -> float:
    if not scores: return 0.0
    avg = sum(scores) / len(scores)
    frac = avg - int(avg)
    if frac < 0.25: return float(int(avg))
    elif frac < 0.75: return int(avg) + 0.5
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
        "listening": l_band, "reading": r_band, "writing": w_band, "speaking": s_band, "overall": overall,
    }
    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    df.to_csv(HISTORY_FILE, index=False)

DEFAULT_EXAM = {
    "id": "CD-2027-MOCK-01",
    "listening": {
        "script": (
            "Good morning, Greenfield Sports Centre. How can I help you? "
            "Hi, I would like to enquire about a peak-time membership. My name is David Miller, spelled M-I-L-L-E-R. "
            "Great. Our peak membership covers the gym, swimming pool, and sauna. It costs 48 pounds per month on a 12-month contract, or 55 pounds rolling monthly. "
            "I will take the 12-month option. Do you have badminton courts? "
            "Yes, courts are open from 6:30 AM until 10:00 PM. Peak booking is 12 pounds per hour, and you can reserve up to seven days in advance using our mobile app. "
            "Perfect. Also, is parking free? "
            "Free for the first two hours, after that it is 2 pounds 50 per hour."
        ),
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
        "passage": (
            "In rapidly expanding metropolitan areas across Asia and Europe, urban planners are turning to the Miyawaki method to combat the urban heat island effect. "
            "Developed by Japanese botanist Akira Miyawaki, this technique involves planting dozens of native tree, shrub, and ground-cover species densely within small plots—sometimes no larger than a tennis court.\n\n"
            "Because the saplings compete intensely for sunlight, they grow up to ten times faster than trees in conventional plantations and become self-sustaining after approximately three years. "
            "Studies conducted in Hyderabad, Tokyo, and Rotterdam indicate that mature micro-forests can lower ambient summer temperatures within a 50-metre radius by 2 to 4 degrees Celsius compared to adjacent concrete zones.\n\n"
            "Critics, however, point out that initial soil preparation and dense planting make micro-forests significantly more expensive per square metre than traditional parks. "
            "Moreover, because they are designed as dense ecological sanctuaries rather than open lawns, they offer limited space for recreational sports."
        ),
        "questions": [
            {"id": 1, "q": "The Miyawaki method uses exclusively non-native ornamental plants.", "type": "mcq", "options": ["TRUE", "FALSE", "NOT GIVEN"], "ans": "FALSE"},
            {"id": 2, "q": "Saplings become self-sustaining after roughly how many years?", "type": "mcq", "options": ["1 year", "3 years", "5 years", "10 years"], "ans": "3 years"},
            {"id": 3, "q": "Micro-forests can reduce nearby summer temperatures by up to 4°C.", "type": "mcq", "options": ["TRUE", "FALSE", "NOT GIVEN"], "ans": "TRUE"},
            {"id": 4, "q": "Micro-forests are cheaper per square metre than conventional parks.", "type": "mcq", "options": ["TRUE", "FALSE", "NOT GIVEN"], "ans": "FALSE"},
            {"id": 5, "q": "All major European cities plan to replace open parks with micro-forests by 2030.", "type": "mcq", "options": ["TRUE", "FALSE", "NOT GIVEN"], "ans": "NOT GIVEN"},
        ],
    },
    "writing": {
        "task1": "The line graph below shows the percentage of households using renewable energy in four countries between 2015 and 2025. Summarise the information by selecting and reporting the main features, and make comparisons where relevant. (Write at least 150 words.)",
        "chart": {
            "title": "Households Using Renewable Energy (2015–2025)",
            "ylabel": "Share of Households (%)",
            "years": [2015, 2017, 2019, 2021, 2023, 2025],
            "series": {
                "Germany": [28, 34, 41, 48, 54, 62],
                "India": [12, 16, 22, 29, 36, 44],
                "UK": [22, 27, 35, 42, 47, 55],
                "Japan": [15, 18, 21, 25, 30, 35],
            },
        },
        "task2": "In many countries, artificial intelligence is increasingly used in education and workplace recruitment. Do the advantages of this development outweigh the disadvantages? (Write at least 250 words.)",
    },
    "speaking": {
        "part1": "1. Do you work or are you a student?\n2. What do you enjoy most about your daily routine?\n3. How often do you use public transport in your city?",
        "part2": "Describe a skill you learned that has helped you in your career or studies.\nYou should say:\n- what the skill is\n- how you learned it\n- how long it took to learn\n- and explain why this skill is valuable to you.",
        "part3": "1. Why do some adults find it harder to learn new skills than children?\n2. How has online education changed the way people prepare for careers?",
    },
}

def generate_fresh_exam(api_key: str) -> dict:
    client = genai.Client(api_key=api_key)
    prompt = """Generate a brand-new realistic IELTS Academic mock exam as STRICT valid JSON matching this schema:
{
  "id": "CD-2027-GEN-XX",
  "listening": {
    "script": "A 120-160 word realistic dialogue (booking/enquiry/campus info) containing exact numbers, names, and times.",
    "questions": [
      {"id": 1, "q": "...", "type": "text", "ans": "exact short lowercase answer"},
      {"id": 2, "q": "...", "type": "text", "ans": "exact short lowercase answer"},
      {"id": 3, "q": "...", "type": "mcq", "options": ["A","B","C","D"], "ans": "exact option"},
      {"id": 4, "q": "...", "type": "text", "ans": "exact short lowercase answer"},
      {"id": 5, "q": "...", "type": "text", "ans": "exact short lowercase answer"}
    ]
  },
  "reading": {
    "passage_title": "Passage 1 — ...",
    "passage": "3 rich academic paragraphs (~250-300 words).",
    "questions": [
      {"id": 1, "q": "Statement...", "type": "mcq", "options": ["TRUE","FALSE","NOT GIVEN"], "ans": "TRUE"},
      {"id": 2, "q": "Question...", "type": "mcq", "options": ["A","B","C","D"], "ans": "exact option"},
      {"id": 3, "q": "Statement...", "type": "mcq", "options": ["TRUE","FALSE","NOT GIVEN"], "ans": "FALSE"},
      {"id": 4, "q": "Statement...", "type": "mcq", "options": ["TRUE","FALSE","NOT GIVEN"], "ans": "NOT GIVEN"},
      {"id": 5, "q": "Statement...", "type": "mcq", "options": ["TRUE","FALSE","NOT GIVEN"], "ans": "TRUE"}
    ]
  },
  "writing": {
    "task1": "The line graph below shows... (Write at least 150 words.)",
    "chart": {
      "title": "...",
      "ylabel": "...",
      "years": [2015, 2017, 2019, 2021, 2023, 2025],
      "series": {"Country A": [10,20,25,30,38,45], "Country B": [30,28,32,35,40,48], "Country C": [15,18,22,28,34,42]}
    },
    "task2": "Realistic IELTS Task 2 essay question."
  },
  "speaking": {
    "part1": "3 Part 1 questions",
    "part2": "Cue card with 4 bullet points",
    "part3": "2 Part 3 discussion questions"
  }
}"""
    r = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.7),
    )
    return json.loads(r.text)

def grade_writing_gemini(api_key: str, t1_p: str, t1_r: str, t2_p: str, t2_r: str) -> dict:
    client = genai.Client(api_key=api_key)
    sys_inst = f"""Strict official IELTS Writing examiner (2027 standard). Target Band: {TARGET_BAND}.
Grade Task 1 (1/3 weight) and Task 2 (2/3 weight) realistically. Return ONLY valid JSON:
{{"overall_band": 6.5, "criteria": [
  {{"name": "Task Achievement / Response", "band": 6.5, "feedback": "..."}},
  {{"name": "Coherence & Cohesion", "band": 6.5, "feedback": "..."}},
  {{"name": "Lexical Resource", "band": 6.0, "feedback": "..."}},
  {{"name": "Grammatical Range & Accuracy", "band": 6.5, "feedback": "..."}}
], "top_fixes": ["quote -> fix", "quote -> fix", "quote -> fix"], "band_8_rewrite": "Full Band 8.0 rewrite of Task 2."}}"""
    r = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=f"TASK 1:\n{t1_p}\nANSWER:\n{t1_r}\n\nTASK 2:\n{t2_p}\nANSWER:\n{t2_r}",
        config=types.GenerateContentConfig(system_instruction=sys_inst, response_mime_type="application/json", temperature=0.2),
    )
    return json.loads(r.text)

def grade_speaking_gemini(api_key: str, s1: str, s2: str, s3: str) -> dict:
    client = genai.Client(api_key=api_key)
    sys_inst = f"""Strict official IELTS Speaking examiner (2027 standard). Target Band: {TARGET_BAND}.
Return ONLY valid JSON:
{{"overall_band": 6.5, "criteria": [
  {{"name": "Fluency & Coherence", "band": 6.5, "feedback": "..."}},
  {{"name": "Lexical Resource", "band": 6.0, "feedback": "..."}},
  {{"name": "Grammatical Range & Accuracy", "band": 6.5, "feedback": "..."}},
  {{"name": "Pronunciation (estimated)", "band": 6.5, "feedback": "..."}}
], "top_fixes": ["quote -> fix", "quote -> fix", "quote -> fix"], "band_8_rewrite": "Full Band 8.0 Part 2 model answer."}}"""
    r = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=f"PART 1:\n{s1}\n\nPART 2:\n{s2}\n\nPART 3:\n{s3}",
        config=types.GenerateContentConfig(system_instruction=sys_inst, response_mime_type="application/json", temperature=0.2),
    )
    return json.loads(r.text)

def render_nav_bar(questions: list, answers: dict, flags: dict):
    chips = []
    for q in questions:
        qid = q["id"]
        if flags.get(qid):
            cls = "nav-btn nav-flag"
        elif str(answers.get(qid, "")).strip():
            cls = "nav-btn nav-ans"
        else:
            cls = "nav-btn nav-open"
        chips.append(f'<span class="{cls}">{qid}</span>')
    st.markdown(f'<div class="nav-bar">{"".join(chips)}</div>', unsafe_allow_html=True)
    st.caption("🟩 Answered &nbsp; 🟧 Flagged for Review &nbsp; ⬜ Unanswered")

# --- Session State ---
if "exam" not in st.session_state: st.session_state.exam = DEFAULT_EXAM
if "exam_id" not in st.session_state: st.session_state.exam_id = DEFAULT_EXAM["id"]
if "scores" not in st.session_state: st.session_state.scores = {"L": None, "R": None, "W": None, "S": None}
if "tts_bytes" not in st.session_state: st.session_state.tts_bytes = None
if "timer_cfg" not in st.session_state: st.session_state.timer_cfg = (3600, "READY")

# --- Sidebar ---
st.sidebar.markdown("## 🎓 CD-IELTS 2027")
api_key = st.sidebar.text_input("Gemini API Key", value=os.environ.get("GEMINI_API_KEY", ""), type="password")
candidate_name = st.sidebar.text_input("Candidate Name", value="Kethan Seelam")

if st.sidebar.button("🔄 Generate Fresh Mock Exam", use_container_width=True):
    if not api_key:
        st.sidebar.error("Enter Gemini API Key first.")
    else:
        with st.spinner("Generating fresh 2027 mock exam..."):
            new_exam = generate_fresh_exam(api_key)
            st.session_state.exam = new_exam
            st.session_state.exam_id = new_exam.get("id", f"CD-2027-{datetime.now().strftime('%H%M')}")
            st.session_state.tts_bytes = None
            st.session_state.scores = {"L": None, "R": None, "W": None, "S": None}
        st.sidebar.success(f"Loaded {st.session_state.exam_id}")

st.sidebar.markdown("---")
st.sidebar.markdown("### ⏱️ Live Countdown Timer")
preset = st.sidebar.selectbox("Section", ["Listening (30m)", "Reading (60m)", "Writing (60m)", "Speaking Prep (1m)", "Speaking Talk (2m)"])
pmap = {"Listening (30m)": 1800, "Reading (60m)": 3600, "Writing (60m)": 3600, "Speaking Prep (1m)": 60, "Speaking Talk (2m)": 120}
if st.sidebar.button("Start Live Timer", use_container_width=True):
    st.session_state.timer_cfg = (pmap[preset], preset.upper())
with st.sidebar:
    render_live_timer(st.session_state.timer_cfg[0], st.session_state.timer_cfg[1])

# --- Header ---
st.markdown(f"""
<div class="cd-header">
  <div><span class="cd-badge">IELTS ACADEMIC</span> &nbsp; <b>Computer-Delivered Mock Exam (2027)</b></div>
  <div>Candidate: <b>{candidate_name}</b> &nbsp;|&nbsp; ID: <b>{st.session_state.exam_id}</b></div>
</div>""", unsafe_allow_html=True)

tab_l, tab_r, tab_w, tab_s, tab_trf = st.tabs([
    "🎧 1. Listening", "📖 2. Reading", "✍️ 3. Writing", "🎙️ 4. Speaking", "📄 Test Report Form (TRF)"
])
exam = st.session_state.exam

# === LISTENING ===
with tab_l:
    left, right = st.columns([1.05, 1])
    with left:
        st.markdown('<div class="cd-panel"><b>Real British-Accent Audio (edge-tts)</b> — Play once without reading the transcript.</div>', unsafe_allow_html=True)
        if st.button("🔊 Generate Listening Audio (MP3)", use_container_width=True):
            with st.spinner("Generating British voice audio..."):
                try:
                    st.session_state.tts_bytes = generate_tts_audio(exam["listening"]["script"])
                except Exception as e:
                    st.error(f"Audio error: {e}")
        if st.session_state.tts_bytes:
            st.audio(st.session_state.tts_bytes, format="audio/mp3")
        with st.expander("Reveal Transcript (only after submitting!)"):
            st.write(exam["listening"]["script"])
    with right:
        st.markdown("#### Questions 1–5")
        l_ans, l_flag = {}, {}
        for q in exam["listening"]["questions"]:
            qc, fc = st.columns([5, 1])
            with qc:
                if q["type"] == "mcq":
                    l_ans[q["id"]] = st.radio(f"Q{q['id']}. {q['q']}", q["options"], key=f"l_{q['id']}", index=None)
                else:
                    l_ans[q["id"]] = st.text_input(f"Q{q['id']}. {q['q']}", key=f"l_{q['id']}")
            with fc:
                l_flag[q["id"]] = st.checkbox("🚩", key=f"lf_{q['id']}")
        render_nav_bar(exam["listening"]["questions"], l_ans, l_flag)
        if st.button("Submit Listening Section", type="primary", use_container_width=True):
            correct = sum(1 for q in exam["listening"]["questions"] if str(l_ans.get(q["id"], "")).strip().lower() == str(q["ans"]).strip().lower())
            band = raw_to_listening_band(int(round((correct / len(exam["listening"]["questions"])) * 40)))
            st.session_state.scores["L"] = band
            st.success(f"Listening: {correct}/{len(exam['listening']['questions'])} correct → Band **{band:.1f}**")

# === READING ===
with tab_r:
    left, right = st.columns([1.2, 1])
    with left:
        st.markdown(f'<div class="cd-panel"><b>{exam["reading"]["passage_title"]}</b></div>', unsafe_allow_html=True)
        st.write(exam["reading"]["passage"])
    with right:
        st.markdown("#### Questions 1–5")
        r_ans, r_flag = {}, {}
        for q in exam["reading"]["questions"]:
            qc, fc = st.columns([5, 1])
            with qc:
                r_ans[q["id"]] = st.radio(f"Q{q['id']}. {q['q']}", q["options"], key=f"r_{q['id']}", index=None)
            with fc:
                r_flag[q["id"]] = st.checkbox("🚩", key=f"rf_{q['id']}")
        render_nav_bar(exam["reading"]["questions"], r_ans, r_flag)
        if st.button("Submit Reading Section", type="primary", use_container_width=True):
            correct = sum(1 for q in exam["reading"]["questions"] if str(r_ans.get(q["id"], "")).strip().lower() == str(q["ans"]).strip().lower())
            band = raw_to_reading_band(int(round((correct / len(exam["reading"]["questions"])) * 40)))
            st.session_state.scores["R"] = band
            st.success(f"Reading: {correct}/{len(exam['reading']['questions'])} correct → Band **{band:.1f}**")

# === WRITING ===
with tab_w:
    st.markdown("#### Task 1 (20 minutes, 150+ words)")
    w1_l, w1_r = st.columns([1.05, 1.2])
    with w1_l:
        st.info(exam["writing"]["task1"])
        st.pyplot(build_task1_chart(exam["writing"]["chart"]))
    with w1_r:
        t1_text = st.text_area("Your Task 1 Answer", height=280, key="t1_ans")
        st.caption(f"Words: **{len(t1_text.split()) if t1_text.strip() else 0}** / 150 min")

    st.markdown("---")
    st.markdown("#### Task 2 (40 minutes, 250+ words)")
    w2_l, w2_r = st.columns([1, 1.3])
    w2_l.info(exam["writing"]["task2"])
    t2_text = w2_r.text_area("Your Task 2 Answer", height=240, key="t2_ans")
    w2_r.caption(f"Words: **{len(t2_text.split()) if t2_text.strip() else 0}** / 250 min")

    if st.button("Submit & Grade Writing (Task 1 + Task 2)", type="primary", use_container_width=True):
        if not api_key:
            st.error("Add your Gemini API key in the sidebar.")
        elif len(t2_text.split()) < 30:
            st.warning("Write a fuller Task 2 essay first.")
        else:
            with st.spinner("Examiner grading Task 1 & Task 2..."):
                res = grade_writing_gemini(api_key, exam["writing"]["task1"], t1_text, exam["writing"]["task2"], t2_text)
                st.session_state.scores["W"] = res["overall_band"]
                st.metric("Writing Band", f"{res['overall_band']:.1f}", delta=f"{res['overall_band']-TARGET_BAND:+.1f} vs {TARGET_BAND}")
                cols = st.columns(4)
                for col, c in zip(cols, res["criteria"]):
                    col.metric(c["name"], f"{c['band']:.1f}")
                    col.caption(c["feedback"])
                st.markdown("**Top Fixes:**")
                for f in res["top_fixes"]: st.write(f"- {f}")
                with st.expander("✨ Band 8.0 Rewrite (Task 2)", expanded=True):
                    st.write(res["band_8_rewrite"])

# === SPEAKING ===
with tab_s:
    st.caption("Tip: Press `Fn` twice (Mac) or `Win + H` (Windows) inside each box to dictate live.")
    sc1, sc2 = st.columns(2)
    sc1.info(f"**Part 1**\n\n{exam['speaking']['part1']}")
    s1 = sc2.text_area("Part 1 Transcript", height=120, key="s1_ans")
    sc3, sc4 = st.columns(2)
    sc3.info(f"**Part 2 (1m prep, 2m talk)**\n\n{exam['speaking']['part2']}")
    s2 = sc4.text_area("Part 2 Transcript", height=160, key="s2_ans")
    sc5, sc6 = st.columns(2)
    sc5.info(f"**Part 3**\n\n{exam['speaking']['part3']}")
    s3 = sc6.text_area("Part 3 Transcript", height=120, key="s3_ans")

    if st.button("Submit & Grade Speaking (Parts 1–3)", type="primary", use_container_width=True):
        if not api_key:
            st.error("Add your Gemini API key in the sidebar.")
        elif len((s1 + s2 + s3).split()) < 20:
            st.warning("Provide fuller spoken answers first.")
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
                for f in res["top_fixes"]: st.write(f"- {f}")
                with st.expander("✨ Band 8.0 Spoken Model (Part 2)", expanded=True):
                    st.write(res["band_8_rewrite"])

# === OFFICIAL TRF ===
with tab_trf:
    s = st.session_state.scores
    available = [v for v in s.values() if v is not None]
    overall = round_ielts_overall(available) if available else 0.0
    st.markdown(f"""
    <div class="trf-box">
      <h3>📄 IELTS ACADEMIC — TEST REPORT FORM (SIMULATION)</h3>
      <p><b>Candidate:</b> {candidate_name} &nbsp;|&nbsp; <b>Date:</b> {datetime.now().strftime('%d %b %Y')} &nbsp;|&nbsp; <b>Test ID:</b> {st.session_state.exam_id}</p>
    </div>""", unsafe_allow_html=True)
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Listening", f"{s['L']:.1f}" if s["L"] is not None else "—")
    m2.metric("Reading", f"{s['R']:.1f}" if s["R"] is not None else "—")
    m3.metric("Writing", f"{s['W']:.1f}" if s["W"] is not None else "—")
    m4.metric("Speaking", f"{s['S']:.1f}" if s["S"] is not None else "—")
    m5.metric("OVERALL", f"{overall:.1f}" if available else "—", delta=f"{overall-TARGET_BAND:+.1f} vs {TARGET_BAND}" if available else None)

    if len(available) == 4 and st.button("Save Full Mock Result to History"):
        save_trf(s["L"], s["R"], s["W"], s["S"], overall)
        st.success("Saved to history!")

    df = load_history()
    if not df.empty:
        st.dataframe(df.sort_values("date", ascending=False), use_container_width=True)
