import os
import re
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
.nav-bar { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.nav-btn { padding: 4px 10px; border-radius: 4px; font-size: 0.8rem; font-weight: 600; border: 1px solid #9ca3af; }
.nav-ans { background: #16a34a; color: white; border-color: #15803d; }
.nav-flag { background: #d97706; color: white; border-color: #b45309; }
.nav-open { background: #f3f4f6; color: #111827; }
.trf-box { border: 2px solid #1f2937; border-radius: 8px; padding: 20px; background-color: #ffffff; color: #111827; }
</style>
""", unsafe_allow_html=True)

EXAM_BANK = [
    {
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
                "series": {"Germany": [28, 34, 41, 48, 54, 62], "India": [12, 16, 22, 29, 36, 44], "UK": [22, 27, 35, 42, 47, 55], "Japan": [15, 18, 21, 25, 30, 35]},
            },
            "task2": "In many countries, artificial intelligence is increasingly used in education and workplace recruitment. Do the advantages of this development outweigh the disadvantages? (Write at least 250 words.)",
        },
        "speaking": {
            "part1": "1. Do you work or are you a student?\n2. What do you enjoy most about your daily routine?\n3. How often do you use public transport in your city?",
            "part2": "Describe a skill you learned that has helped you in your career or studies.\nYou should say:\n- what the skill is\n- how you learned it\n- how long it took to learn\n- and explain why this skill is valuable to you.",
            "part3": "1. Why do some adults find it harder to learn new skills than children?\n2. How has online education changed the way people prepare for careers?",
        },
    },
    {
        "id": "CD-2027-MOCK-02",
        "listening": {
            "script": (
                "Hello, Central Library Student Desk. How may I assist you? "
                "Hi, I want to book a group study room for Thursday. My student name is Priya Sharma, S-H-A-R-M-A. "
                "Sure. Room 204 is available from 2:00 PM to 4:00 PM. It fits up to six students and includes a whiteboard and projector. "
                "Is there any deposit? "
                "Yes, a refundable deposit of 15 pounds is required if you borrow the projector cables. Please arrive at least 10 minutes early or the booking is released automatically."
            ),
            "questions": [
                {"id": 1, "q": "Student's surname:", "type": "text", "ans": "sharma"},
                {"id": 2, "q": "Room number booked:", "type": "text", "ans": "204"},
                {"id": 3, "q": "Maximum number of students allowed:", "type": "mcq", "options": ["4", "5", "6", "8"], "ans": "6"},
                {"id": 4, "q": "Refundable deposit for projector cables (£):", "type": "text", "ans": "15"},
                {"id": 5, "q": "Minutes early to arrive before cancellation:", "type": "text", "ans": "10"},
            ],
        },
        "reading": {
            "passage_title": "Passage 1 — Remote Work and Urban Commuting Patterns",
            "passage": (
                "Over the past decade, the expansion of high-speed fibre broadband and cloud collaboration platforms has transformed how knowledge workers organise their week. "
                "A 2026 survey of 12,000 employees across London, Singapore, and Bangalore found that hybrid schedules—typically three days in the office and two days at home—have become the dominant model for large technology firms.\n\n"
                "Transport authorities report a measurable shift in peak-hour demand. While Tuesday through Thursday still experience heavy congestion on metro lines, Monday and Friday ridership has dropped by roughly 28 percent compared to pre-2020 baselines. "
                "Consequently, several city councils are reallocating transit budgets toward weekend leisure routes and pedestrian infrastructure.\n\n"
                "Nonetheless, commercial property analysts warn that reduced weekday footfall continues to strain small cafes and retail shops clustered around central business districts."
            ),
            "questions": [
                {"id": 1, "q": "Hybrid schedules typically involve three days in the office per week.", "type": "mcq", "options": ["TRUE", "FALSE", "NOT GIVEN"], "ans": "TRUE"},
                {"id": 2, "q": "Which days experienced a 28% drop in metro ridership?", "type": "mcq", "options": ["Tuesday and Wednesday", "Monday and Friday", "Saturday and Sunday", "Wednesday and Thursday"], "ans": "Monday and Friday"},
                {"id": 3, "q": "City councils are cutting all weekend public transport routes.", "type": "mcq", "options": ["TRUE", "FALSE", "NOT GIVEN"], "ans": "FALSE"},
                {"id": 4, "q": "Lower weekday footfall has negatively affected small cafes in business districts.", "type": "mcq", "options": ["TRUE", "FALSE", "NOT GIVEN"], "ans": "TRUE"},
                {"id": 5, "q": "Employees working remotely earn 15% higher salaries than office-only staff.", "type": "mcq", "options": ["TRUE", "FALSE", "NOT GIVEN"], "ans": "NOT GIVEN"},
            ],
        },
        "writing": {
            "task1": "The line graph below compares the average weekly hours spent online by adults in three age groups between 2015 and 2025. Summarise the information and make comparisons where relevant. (Write at least 150 words.)",
            "chart": {
                "title": "Average Weekly Hours Spent Online by Age Group (2015–2025)",
                "ylabel": "Hours per Week",
                "years": [2015, 2017, 2019, 2021, 2023, 2025],
                "series": {"18–29": [22, 26, 31, 38, 41, 44], "30–49": [16, 19, 23, 30, 32, 34], "50+": [8, 10, 13, 18, 20, 23]},
            },
            "task2": "Some people believe universities should focus primarily on practical career skills, while others argue they should emphasise theoretical knowledge and critical thinking. Discuss both views and give your own opinion. (Write at least 250 words.)",
        },
        "speaking": {
            "part1": "1. Do you prefer working in the morning or at night?\n2. What kind of technology do you use most often?\n3. Do you like spending time outdoors on weekends?",
            "part2": "Describe a city or town you would like to visit in the future.\nYou should say:\n- where it is\n- what it is known for\n- what you would do there\n- and explain why you want to visit this place.",
            "part3": "1. Why do people increasingly travel abroad for higher education?\n2. How does international tourism benefit local communities?",
        },
    },
]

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
        await edge_tts.Communicate(text, voice).save(out_path)
        with open(out_path, "rb") as f:
            data = f.read()
        os.remove(out_path)
        return data
    return asyncio.run(_run())

def build_task1_chart(chart_data: dict):
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for series_name, values in chart_data["series"].items():
        ax.plot(chart_data["years"], values, marker="o", linewidth=2, label=series_name)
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

def offline_grade_writing(t1_text: str, t2_text: str) -> dict:
    w1 = len(t1_text.split())
    w2 = len(t2_text.split())
    combined = (t1_text + " " + t2_text).lower()
    words = re.findall(r"[a-zA-Z]+", combined)
    unique_ratio = len(set(words)) / max(1, len(words))
    connectors = sum(1 for c in ["however", "moreover", "furthermore", "consequently", "therefore", "overall", "whereas", "although", "additionally", "for example", "in conclusion"] if c in combined)
    sentences = [s for s in re.split(r"[.!?]+", t2_text) if len(s.split()) >= 3]
    avg_len = sum(len(s.split()) for s in sentences) / max(1, len(sentences))

    ta = 7.0 if (w1 >= 150 and w2 >= 250) else (6.0 if w2 >= 180 else 5.0)
    cc = 7.0 if connectors >= 4 else (6.5 if connectors >= 2 else 5.5)
    lr = 7.5 if unique_ratio >= 0.52 and len(words) >= 250 else (6.5 if unique_ratio >= 0.42 else 5.5)
    gr = 7.0 if 15 <= avg_len <= 28 else (6.0 if avg_len >= 10 else 5.0)
    overall = round_ielts_overall([ta, cc, lr, gr])

    fixes = []
    if w1 < 150: fixes.append(f"Task 1 is under 150 words ({w1} words) — aim for 170–190 words with a clear overview.")
    if w2 < 250: fixes.append(f"Task 2 is under 250 words ({w2} words) — aim for 270–300 words.")
    if connectors < 3: fixes.append("Add more cohesive linkers (e.g., However, Furthermore, Consequently, Whereas).")
    if not fixes: fixes.append("Solid length and structure! Add an optional Gemini API key in the sidebar for exact sentence-by-sentence Band 8.0 rewrites.")

    return {
        "overall_band": overall,
        "criteria": [
            {"name": "Task Achievement / Response", "band": ta, "feedback": f"T1: {w1}w (150+ req), T2: {w2}w (250+ req)."},
            {"name": "Coherence & Cohesion", "band": cc, "feedback": f"{connectors} academic linkers detected."},
            {"name": "Lexical Resource", "band": lr, "feedback": f"Unique vocabulary ratio: {unique_ratio:.0%}."},
            {"name": "Grammatical Range & Accuracy", "band": gr, "feedback": f"Avg sentence length: {avg_len:.1f} words."},
        ],
        "top_fixes": fixes,
        "band_8_rewrite": "Tip: This is your instant offline Band estimate (no API key needed). Add an optional free Gemini API key in the sidebar anytime to unlock a full AI Band 8.0 rewrite.",
    }

def offline_grade_speaking(s1: str, s2: str, s3: str) -> dict:
    full = f"{s1} {s2} {s3}".lower()
    words = re.findall(r"[a-zA-Z]+", full)
    fillers = sum(len(re.findall(rf"\b{f}\b", full)) for f in ["um", "uh", "like", "you know", "basically", "actually"])
    unique_ratio = len(set(words)) / max(1, len(words))

    fc = 7.0 if (len(words) >= 220 and fillers <= 5) else (6.5 if len(words) >= 130 else 5.5)
    lr = 7.0 if unique_ratio >= 0.48 else (6.0 if unique_ratio >= 0.38 else 5.5)
    gr = 6.5 if len(words) >= 120 else 5.5
    pr = 6.5 if fillers <= 4 else 5.5
    overall = round_ielts_overall([fc, lr, gr, pr])

    fixes = []
    if len(words) < 180: fixes.append(f"Total speaking output is short ({len(words)} words). Expand Part 2 to ~220–260 words (2 full minutes).")
    if fillers > 4: fixes.append(f"Detected {fillers} filler words (um/uh/like/basically). Pause briefly instead of using fillers.")
    if not fixes: fixes.append("Great length and minimal fillers! Add an optional Gemini API key in the sidebar for a full Band 8.0 model answer.")

    return {
        "overall_band": overall,
        "criteria": [
            {"name": "Fluency & Coherence", "band": fc, "feedback": f"{len(words)} words spoken, {fillers} fillers."},
            {"name": "Lexical Resource", "band": lr, "feedback": f"Unique word ratio: {unique_ratio:.0%}."},
            {"name": "Grammatical Range & Accuracy", "band": gr, "feedback": "Estimated from response length & structure."},
            {"name": "Pronunciation (estimated)", "band": pr, "feedback": "Based on filler density (record audio for live review)."},
        ],
        "top_fixes": fixes,
        "band_8_rewrite": "Tip: This is your instant offline Band estimate (no API key needed). Add an optional free Gemini API key in the sidebar for a custom Band 8.0 spoken script.",
    }

def load_history() -> pd.DataFrame:
    if os.path.exists(HISTORY_FILE):
        return pd.read_csv(HISTORY_FILE)
    return pd.DataFrame(columns=["date", "exam_id", "listening", "reading", "writing", "speaking", "overall"])

def save_trf(l_band, r_band, w_band, s_band, overall):
    df = load_history()
    new_row = {"date": datetime.now().strftime("%Y-%m-%d %H:%M"), "exam_id": st.session_state.get("exam_id", "CD-2027-01"), "listening": l_band, "reading": r_band, "writing": w_band, "speaking": s_band, "overall": overall}
    pd.concat([df, pd.DataFrame([new_row])], ignore_index=True).to_csv(HISTORY_FILE, index=False)

def generate_fresh_exam_gemini(api_key: str) -> dict:
    client = genai.Client(api_key=api_key)
    prompt = """Generate a brand-new realistic IELTS Academic mock exam as STRICT valid JSON:
{"id": "CD-2027-GEN", "listening": {"script": "120-160 word dialogue", "questions": [{"id":1,"q":"...","type":"text","ans":"..."},{"id":2,"q":"...","type":"text","ans":"..."},{"id":3,"q":"...","type":"mcq","options":["A","B","C","D"],"ans":"A"},{"id":4,"q":"...","type":"text","ans":"..."},{"id":5,"q":"...","type":"text","ans":"..."}]}, "reading": {"passage_title": "Passage 1 — ...", "passage": "3 paragraphs", "questions": [{"id":1,"q":"...","type":"mcq","options":["TRUE","FALSE","NOT GIVEN"],"ans":"TRUE"},{"id":2,"q":"...","type":"mcq","options":["A","B","C","D"],"ans":"A"},{"id":3,"q":"...","type":"mcq","options":["TRUE","FALSE","NOT GIVEN"],"ans":"FALSE"},{"id":4,"q":"...","type":"mcq","options":["TRUE","FALSE","NOT GIVEN"],"ans":"NOT GIVEN"},{"id":5,"q":"...","type":"mcq","options":["TRUE","FALSE","NOT GIVEN"],"ans":"TRUE"}]}, "writing": {"task1": "The line graph below shows...", "chart": {"title":"...","ylabel":"%","years":[2015,2017,2019,2021,2023,2025],"series":{"A":[10,20,25,30,38,45],"B":[30,28,32,35,40,48]}}, "task2": "..."}, "speaking": {"part1":"3 questions","part2":"cue card","part3":"2 questions"}}"""
    r = client.models.generate_content(model="gemini-2.5-flash", contents=prompt, config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.7))
    return json.loads(r.text)

def grade_writing_gemini(api_key: str, t1_p: str, t1_r: str, t2_p: str, t2_r: str) -> dict:
    client = genai.Client(api_key=api_key)
    sys_inst = f"""Strict official IELTS Writing examiner (2027 standard). Target Band: {TARGET_BAND}. Return ONLY valid JSON:
{{"overall_band": 6.5, "criteria": [{{"name":"Task Achievement / Response","band":6.5,"feedback":"..."}},{{"name":"Coherence & Cohesion","band":6.5,"feedback":"..."}},{{"name":"Lexical Resource","band":6.0,"feedback":"..."}},{{"name":"Grammatical Range & Accuracy","band":6.5,"feedback":"..."}}], "top_fixes": ["quote -> fix","quote -> fix","quote -> fix"], "band_8_rewrite": "Full Band 8.0 rewrite of Task 2."}}"""
    r = client.models.generate_content(model="gemini-2.5-flash", contents=f"T1:\n{t1_p}\nANS:\n{t1_r}\nT2:\n{t2_p}\nANS:\n{t2_r}", config=types.GenerateContentConfig(system_instruction=sys_inst, response_mime_type="application/json", temperature=0.2))
    return json.loads(r.text)

def grade_speaking_gemini(api_key: str, s1: str, s2: str, s3: str) -> dict:
    client = genai.Client(api_key=api_key)
    sys_inst = f"""Strict official IELTS Speaking examiner (2027 standard). Target Band: {TARGET_BAND}. Return ONLY valid JSON:
{{"overall_band": 6.5, "criteria": [{{"name":"Fluency & Coherence","band":6.5,"feedback":"..."}},{{"name":"Lexical Resource","band":6.0,"feedback":"..."}},{{"name":"Grammatical Range & Accuracy","band":6.5,"feedback":"..."}},{{"name":"Pronunciation (estimated)","band":6.5,"feedback":"..."}}], "top_fixes": ["quote -> fix","quote -> fix","quote -> fix"], "band_8_rewrite": "Full Band 8.0 Part 2 model answer."}}"""
    r = client.models.generate_content(model="gemini-2.5-flash", contents=f"P1:\n{s1}\nP2:\n{s2}\nP3:\n{s3}", config=types.GenerateContentConfig(system_instruction=sys_inst, response_mime_type="application/json", temperature=0.2))
    return json.loads(r.text)

def render_nav_bar(questions: list, answers: dict, flags: dict):
    chips = [f'<span class="nav-btn {"nav-flag" if flags.get(q["id"]) else ("nav-ans" if str(answers.get(q["id"], "")).strip() else "nav-open")}">{q["id"]}</span>' for q in questions]
    st.markdown(f'<div class="nav-bar">{"".join(chips)}</div>', unsafe_allow_html=True)
    st.caption("🟩 Answered &nbsp; 🟧 Flagged for Review &nbsp; ⬜ Unanswered")

# --- Session State ---
if "bank_idx" not in st.session_state: st.session_state.bank_idx = 0
if "exam" not in st.session_state: st.session_state.exam = EXAM_BANK[0]
if "exam_id" not in st.session_state: st.session_state.exam_id = EXAM_BANK[0]["id"]
if "scores" not in st.session_state: st.session_state.scores = {"L": None, "R": None, "W": None, "S": None}
if "tts_bytes" not in st.session_state: st.session_state.tts_bytes = None
if "timer_cfg" not in st.session_state: st.session_state.timer_cfg = (3600, "READY")

# --- Sidebar ---
st.sidebar.markdown("## 🎓 CD-IELTS 2027")
api_key = st.sidebar.text_input("Optional Gemini API Key", value=os.environ.get("GEMINI_API_KEY", ""), type="password", help="Leave blank to use the built-in offline grader & mock exam bank.")
candidate_name = st.sidebar.text_input("Candidate Name", value="Kethan Seelam")

if st.sidebar.button("🔄 Load Next Mock Exam", use_container_width=True):
    if api_key.strip():
        with st.spinner("Generating fresh AI mock exam..."):
            new_exam = generate_fresh_exam_gemini(api_key.strip())
            st.session_state.exam = new_exam
            st.session_state.exam_id = new_exam.get("id", f"CD-2027-{datetime.now().strftime('%H%M')}")
    else:
        st.session_state.bank_idx = (st.session_state.bank_idx + 1) % len(EXAM_BANK)
        new_exam = EXAM_BANK[st.session_state.bank_idx]
        st.session_state.exam = new_exam
        st.session_state.exam_id = new_exam["id"]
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

st.markdown(f"""
<div class="cd-header">
  <div><span class="cd-badge">IELTS ACADEMIC</span> &nbsp; <b>Computer-Delivered Mock Exam (2027)</b></div>
  <div>Candidate: <b>{candidate_name}</b> &nbsp;|&nbsp; ID: <b>{st.session_state.exam_id}</b> &nbsp;|&nbsp; {"🤖 AI Mode" if api_key.strip() else "⚡ Offline Mode (No Key Needed)"}</div>
</div>""", unsafe_allow_html=True)

tab_l, tab_r, tab_w, tab_s, tab_trf = st.tabs(["🎧 1. Listening", "📖 2. Reading", "✍️ 3. Writing", "🎙️ 4. Speaking", "📄 Test Report Form (TRF)"])
exam = st.session_state.exam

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
                l_ans[q["id"]] = st.radio(f"Q{q['id']}. {q['q']}", q["options"], key=f"l_{st.session_state.exam_id}_{q['id']}", index=None) if q["type"] == "mcq" else st.text_input(f"Q{q['id']}. {q['q']}", key=f"l_{st.session_state.exam_id}_{q['id']}")
            with fc:
                l_flag[q["id"]] = st.checkbox("🚩", key=f"lf_{st.session_state.exam_id}_{q['id']}")
        render_nav_bar(exam["listening"]["questions"], l_ans, l_flag)
        if st.button("Submit Listening Section", type="primary", use_container_width=True):
            correct = sum(1 for q in exam["listening"]["questions"] if str(l_ans.get(q["id"], "")).strip().lower() == str(q["ans"]).strip().lower())
            band = raw_to_listening_band(int(round((correct / len(exam["listening"]["questions"])) * 40)))
            st.session_state.scores["L"] = band
            st.success(f"Listening: {correct}/{len(exam['listening']['questions'])} correct → Band **{band:.1f}**")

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
                r_ans[q["id"]] = st.radio(f"Q{q['id']}. {q['q']}", q["options"], key=f"r_{st.session_state.exam_id}_{q['id']}", index=None)
            with fc:
                r_flag[q["id"]] = st.checkbox("🚩", key=f"rf_{st.session_state.exam_id}_{q['id']}")
        render_nav_bar(exam["reading"]["questions"], r_ans, r_flag)
        if st.button("Submit Reading Section", type="primary", use_container_width=True):
            correct = sum(1 for q in exam["reading"]["questions"] if str(r_ans.get(q["id"], "")).strip().lower() == str(q["ans"]).strip().lower())
            band = raw_to_reading_band(int(round((correct / len(exam["reading"]["questions"])) * 40)))
            st.session_state.scores["R"] = band
            st.success(f"Reading: {correct}/{len(exam['reading']['questions'])} correct → Band **{band:.1f}**")

with tab_w:
    st.markdown("#### Task 1 (20 minutes, 150+ words) — Prompt Auto-Loaded")
    w1_l, w1_r = st.columns([1.05, 1.2])
    with w1_l:
        st.info(exam["writing"]["task1"])
        st.pyplot(build_task1_chart(exam["writing"]["chart"]))
    with w1_r:
        t1_text = st.text_area("Your Task 1 Answer", height=280, key=f"t1_{st.session_state.exam_id}")
        st.caption(f"Words: **{len(t1_text.split()) if t1_text.strip() else 0}** / 150 min")

    st.markdown("---")
    st.markdown("#### Task 2 (40 minutes, 250+ words) — Prompt Auto-Loaded")
    w2_l, w2_r = st.columns([1, 1.3])
    w2_l.info(exam["writing"]["task2"])
    t2_text = w2_r.text_area("Your Task 2 Answer", height=240, key=f"t2_{st.session_state.exam_id}")
    w2_r.caption(f"Words: **{len(t2_text.split()) if t2_text.strip() else 0}** / 250 min")

    if st.button("Submit & Grade Writing (Task 1 + Task 2)", type="primary", use_container_width=True):
        if len(t2_text.split()) < 20:
            st.warning("Write a fuller Task 2 essay before submitting.")
        else:
            with st.spinner("Grading Task 1 & Task 2..."):
                res = grade_writing_gemini(api_key.strip(), exam["writing"]["task1"], t1_text, exam["writing"]["task2"], t2_text) if api_key.strip() else offline_grade_writing(t1_text, t2_text)
            st.session_state.scores["W"] = res["overall_band"]
            st.metric("Writing Band", f"{res['overall_band']:.1f}", delta=f"{res['overall_band']-TARGET_BAND:+.1f} vs {TARGET_BAND}")
            cols = st.columns(4)
            for col, c in zip(cols, res["criteria"]):
                col.metric(c["name"], f"{c['band']:.1f}")
                col.caption(c["feedback"])
            st.markdown("**Top Fixes:**")
            for f in res["top_fixes"]: st.write(f"- {f}")
            with st.expander("✨ Band 8.0 Rewrite / Feedback", expanded=True):
                st.write(res["band_8_rewrite"])

with tab_s:
    st.caption("Tip: Press `Fn` twice (Mac) or `Win + H` (Windows) inside each box to dictate live.")
    sc1, sc2 = st.columns(2)
    sc1.info(f"**Part 1**\n\n{exam['speaking']['part1']}")
    s1 = sc2.text_area("Part 1 Transcript", height=120, key=f"s1_{st.session_state.exam_id}")
    sc3, sc4 = st.columns(2)
    sc3.info(f"**Part 2 (1m prep, 2m talk)**\n\n{exam['speaking']['part2']}")
    s2 = sc4.text_area("Part 2 Transcript", height=160, key=f"s2_{st.session_state.exam_id}")
    sc5, sc6 = st.columns(2)
    sc5.info(f"**Part 3**\n\n{exam['speaking']['part3']}")
    s3 = sc6.text_area("Part 3 Transcript", height=120, key=f"s3_{st.session_state.exam_id}")

    if st.button("Submit & Grade Speaking (Parts 1–3)", type="primary", use_container_width=True):
        if len((s1 + s2 + s3).split()) < 15:
            st.warning("Provide fuller spoken answers before submitting.")
        else:
            with st.spinner("Grading Speaking Parts 1–3..."):
                res = grade_speaking_gemini(api_key.strip(), s1, s2, s3) if api_key.strip() else offline_grade_speaking(s1, s2, s3)
            st.session_state.scores["S"] = res["overall_band"]
            st.metric("Speaking Band", f"{res['overall_band']:.1f}", delta=f"{res['overall_band']-TARGET_BAND:+.1f} vs {TARGET_BAND}")
            cols = st.columns(4)
            for col, c in zip(cols, res["criteria"]):
                col.metric(c["name"], f"{c['band']:.1f}")
                col.caption(c["feedback"])
            st.markdown("**Top Fixes:**")
            for f in res["top_fixes"]: st.write(f"- {f}")
            with st.expander("✨ Band 8.0 Spoken Model / Feedback", expanded=True):
                st.write(res["band_8_rewrite"])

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
