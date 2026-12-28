import os
import json
import time
from datetime import datetime
import pandas as pd
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="IELTS 7.5 Grader", page_icon="🎯", layout="wide")

HISTORY_FILE = "ielts_history.csv"
TARGET_BAND = 7.5


def load_history() -> pd.DataFrame:
    if os.path.exists(HISTORY_FILE):
        return pd.read_csv(HISTORY_FILE)
    return pd.DataFrame(columns=["date", "module", "task", "overall_band", "c1", "c2", "c3", "c4"])


def save_attempt(module: str, task: str, overall: float, c1: float, c2: float, c3: float, c4: float):
    df = load_history()
    new_row = {
        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "module": module,
        "task": task,
        "overall_band": overall,
        "c1": c1,
        "c2": c2,
        "c3": c3,
        "c4": c4,
    }
    df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
    df.to_csv(HISTORY_FILE, index=False)


def grade_with_gemini(api_key: str, module: str, task_type: str, prompt_text: str, response_text: str) -> dict:
    client = genai.Client(api_key=api_key)

    if module == "Writing":
        c1, c2, c3, c4 = (
            "Task Response / Achievement",
            "Coherence & Cohesion",
            "Lexical Resource",
            "Grammatical Range & Accuracy",
        )
    else:
        c1, c2, c3, c4 = (
            "Fluency & Coherence",
            "Lexical Resource",
            "Grammatical Range & Accuracy",
            "Pronunciation / Delivery (inferred from phrasing & fillers)",
        )

    system_instruction = f"""
You are a strict, calibrated IELTS examiner. The student's target is Band {TARGET_BAND}.
Evaluate their {module} ({task_type}) response realistically (do not inflate scores).
Return ONLY valid JSON with this exact schema:
{{
  "overall_band": 6.5,
  "criteria": [
    {{"name": "{c1}", "band": 6.5, "feedback": "Specific reason + what is needed for 7.5"}},
    {{"name": "{c2}", "band": 6.5, "feedback": "Specific reason + what is needed for 7.5"}},
    {{"name": "{c3}", "band": 6.0, "feedback": "Specific reason + what is needed for 7.5"}},
    {{"name": "{c4}", "band": 6.5, "feedback": "Specific reason + what is needed for 7.5"}}
  ],
  "top_fixes": [
    "Quote exact mistake -> Band 7.5+ fix",
    "Quote exact mistake -> Band 7.5+ fix",
    "Quote exact mistake -> Band 7.5+ fix"
  ],
  "vocab_upgrades": [
    "basic word/phrase used -> natural Band 7.5+ alternative"
  ],
  "band_8_rewrite": "A full, natural Band 8.0 rewrite keeping the student's core ideas."
}}
"""
    user_content = f"Prompt / Question:\n{prompt_text}\n\nStudent Response:\n{response_text}"

    resp = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=user_content,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            temperature=0.2,
        ),
    )
    return json.loads(resp.text)


# --- Sidebar ---
st.sidebar.title("🎯 IELTS 7.5 Coach")
api_key = st.sidebar.text_input(
    "Gemini API Key",
    value=os.environ.get("GEMINI_API_KEY", ""),
    type="password",
    help="Get a free key from Google AI Studio (aistudio.google.com).",
)
st.sidebar.markdown("---")
st.sidebar.caption(f"Target Band: **{TARGET_BAND}** | Logs saved locally to `{HISTORY_FILE}`")

st.sidebar.markdown("### ⏱️ Practice Timer")
timer_preset = st.sidebar.selectbox("Preset", ["Writing Task 2 (40 min)", "Writing Task 1 (20 min)", "Speaking Part 2 (2 min)", "Speaking Prep (1 min)"])
duration_map = {
    "Writing Task 2 (40 min)": 40 * 60,
    "Writing Task 1 (20 min)": 20 * 60,
    "Speaking Part 2 (2 min)": 2 * 60,
    "Speaking Prep (1 min)": 60,
}
if "timer_end" not in st.session_state:
    st.session_state.timer_end = None

tcol1, tcol2 = st.sidebar.columns(2)
if tcol1.button("Start", use_container_width=True):
    st.session_state.timer_end = time.time() + duration_map[timer_preset]
if tcol2.button("Reset", use_container_width=True):
    st.session_state.timer_end = None

if st.session_state.timer_end:
    remaining = max(0, int(st.session_state.timer_end - time.time()))
    mins, secs = divmod(remaining, 60)
    if remaining == 0:
        st.sidebar.error("⏰ Time's up!")
    else:
        st.sidebar.info(f"Time left: **{mins:02d}:{secs:02d}**")

tab_write, tab_speak, tab_progress = st.tabs(["✍️ Writing Grader", "🎙️ Speaking Grader", "📈 Progress"])

# --- Writing Tab ---
with tab_write:
    st.subheader("IELTS Writing Evaluation")
    w_task = st.radio("Task", ["Task 2 (Essay)", "Task 1 (Report/Letter)"], horizontal=True)
    w_prompt = st.text_area("Essay / Task Prompt", height=80, placeholder="Paste the IELTS question here...")
    w_response = st.text_area("Your Answer", height=240, placeholder="Write or paste your essay here...")

    word_count = len(w_response.split()) if w_response.strip() else 0
    min_words = 250 if "Task 2" in w_task else 150
    st.caption(f"Word count: **{word_count}** / {min_words} recommended minimum")

    if st.button("Grade Writing", type="primary", use_container_width=True):
        if not api_key:
            st.error("Add your Gemini API key in the sidebar first.")
        elif word_count < 30:
            st.warning("Paste a longer response so the examiner can grade it accurately.")
        else:
            with st.spinner("Grading against official IELTS band descriptors..."):
                result = grade_with_gemini(api_key, "Writing", w_task, w_prompt, w_response)
                cs = result["criteria"]
                save_attempt("Writing", w_task, result["overall_band"], cs[0]["band"], cs[1]["band"], cs[2]["band"], cs[3]["band"])

            gap = result["overall_band"] - TARGET_BAND
            st.metric("Overall Writing Band", f"{result['overall_band']:.1f}", delta=f"{gap:+.1f} vs {TARGET_BAND} target")

            cols = st.columns(4)
            for col, item in zip(cols, cs):
                col.metric(item["name"], f"{item['band']:.1f}")
                col.caption(item["feedback"])

            st.markdown("#### 🔧 Top Fixes to Reach 7.5")
            for fix in result.get("top_fixes", []):
                st.write(f"- {fix}")

            st.markdown("#### 📚 Vocabulary Upgrades")
            for up in result.get("vocab_upgrades", []):
                st.write(f"- {up}")

            with st.expander("✨ See Band 8.0 Rewrite (Keeping Your Ideas)", expanded=True):
                st.write(result.get("band_8_rewrite", ""))

# --- Speaking Tab ---
with tab_speak:
    st.subheader("IELTS Speaking Evaluation")
    st.info("Tip: Press `Fn` twice (Mac) or `Win + H` (Windows) inside the box below to dictate your spoken answer live.")
    s_task = st.radio("Part", ["Part 1 (Intro)", "Part 2 (Cue Card)", "Part 3 (Discussion)"], horizontal=True)
    s_prompt = st.text_area("Speaking Question / Cue Card", height=80, placeholder="e.g., Describe a skill you learned recently...")
    s_response = st.text_area("Your Spoken Transcript", height=200, placeholder="Speak or paste your transcript here...")

    if st.button("Grade Speaking", type="primary", use_container_width=True):
        if not api_key:
            st.error("Add your Gemini API key in the sidebar first.")
        elif len(s_response.split()) < 15:
            st.warning("Give a fuller spoken answer (at least 15 words) to grade.")
        else:
            with st.spinner("Evaluating fluency, vocab, and grammar..."):
                result = grade_with_gemini(api_key, "Speaking", s_task, s_prompt, s_response)
                cs = result["criteria"]
                save_attempt("Speaking", s_task, result["overall_band"], cs[0]["band"], cs[1]["band"], cs[2]["band"], cs[3]["band"])

            gap = result["overall_band"] - TARGET_BAND
            st.metric("Overall Speaking Band", f"{result['overall_band']:.1f}", delta=f"{gap:+.1f} vs {TARGET_BAND} target")

            cols = st.columns(4)
            for col, item in zip(cols, cs):
                col.metric(item["name"], f"{item['band']:.1f}")
                col.caption(item["feedback"])

            st.markdown("#### 🔧 Top Fixes to Reach 7.5")
            for fix in result.get("top_fixes", []):
                st.write(f"- {fix}")

            st.markdown("#### 📚 Natural Phrase Upgrades")
            for up in result.get("vocab_upgrades", []):
                st.write(f"- {up}")

            with st.expander("✨ See Band 8.0 Spoken Answer", expanded=True):
                st.write(result.get("band_8_rewrite", ""))

# --- Progress Tab ---
with tab_progress:
    st.subheader("Your Road to 7.5")
    df = load_history()
    if df.empty:
        st.caption("No graded attempts yet. Grade a Writing or Speaking response to start tracking.")
    else:
        col1, col2 = st.columns(2)
        col1.metric("Total Practice Runs", len(df))
        col2.metric("Latest Band", f"{df.iloc[-1]['overall_band']:.1f}")
        st.line_chart(df.set_index("date")["overall_band"])
        st.dataframe(df.sort_values("date", ascending=False), use_container_width=True)
