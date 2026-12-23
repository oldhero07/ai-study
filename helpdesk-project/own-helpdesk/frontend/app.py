"""Streamlit text and voice interface for fictional employee support."""

import base64
import os
import httpx
import streamlit as st

st.set_page_config(page_title="Employee Helpdesk", page_icon="💬", layout="centered")
st.title("Employee Helpdesk")
st.caption("HR & IT policies · Authorized employee records")
API = os.getenv("API_BASE_URL", "http://localhost:8000")

for key, value in (("token", None), ("employee", None), ("messages", []), ("voice_key", 0)):
    if key not in st.session_state:
        st.session_state[key] = value


def headers() -> dict:
    return {"Authorization": f"Bearer {st.session_state.token}"}


def show_answer(item: dict) -> None:
    st.write(item["answer"])
    if item.get("audio_base64"):
        st.audio(base64.b64decode(item["audio_base64"]), format="audio/wav")
    elif item.get("voice_status") == "text_only":
        st.caption("Speech playback unavailable; the text answer is still available.")
    if item.get("sources"):
        with st.expander("Policy sources"):
            for source in item["sources"]:
                st.code(source)
    if item.get("status") not in (None, "answered"):
        st.caption(item["status"].replace("_", " ").title())


with st.sidebar:
    st.subheader("Demo session")
    try:
        response = httpx.get(f"{API}/health", timeout=3)
        response.raise_for_status()
        st.success("Backend reachable")
    except (httpx.HTTPError, ValueError):
        st.warning("Start the FastAPI backend first.")
    if st.session_state.token:
        st.write(f"Signed in as {st.session_state.employee}")
        if st.button("Sign out"):
            try:
                httpx.delete(f"{API}/session", headers=headers(), timeout=3)
            except httpx.HTTPError:
                pass
            st.session_state.token = None
            st.session_state.employee = None
            st.session_state.messages = []
            st.session_state.voice_key += 1
            st.rerun()
    else:
        st.caption("Synthetic identities only. Not real employee authentication.")
        with st.form("demo_login"):
            employee = st.selectbox("Employee", ["E202", "E201", "E203", "E301", "E302"])
            code = st.text_input("Demo code", type="password", help="For example: E202-demo")
            submitted = st.form_submit_button("Start demo session")
        if submitted:
            try:
                response = httpx.post(f"{API}/session", json={"employee_id": employee, "demo_code": code}, timeout=5)
                response.raise_for_status()
                st.session_state.token = response.json()["token"]
                st.session_state.employee = employee
                st.session_state.messages = []
                st.rerun()
            except (httpx.HTTPError, ValueError, KeyError):
                st.error("Could not start session. Check demo code and API connection.")

if not st.session_state.token:
    st.info("Sign in using a fictional employee and its demo code, such as E202-demo.")
    st.stop()

if not st.session_state.messages:
    st.markdown("**Try asking**")
    st.markdown("- What is the annual leave policy?\n- How much annual leave do I have left?\n- How do I recover my password?")

for item in st.session_state.messages:
    with st.chat_message(item["role"]):
        if item["role"] == "assistant":
            show_answer(item)
        else:
            st.write(item["answer"])

with st.expander("Ask by voice"):
    st.caption("Record up to 30 seconds. Use fictional data only: audio is sent to Gemini for transcription.")
    recording = st.audio_input("Record your question", key=f"recording_{st.session_state.voice_key}")
    if st.button("Send voice question", disabled=recording is None):
        with st.spinner("Transcribing, checking policies, and preparing speech..."):
            try:
                response = httpx.post(
                    f"{API}/voice", headers=headers(),
                    files={"audio": ("recording.wav", recording.getvalue(), "audio/wav")},
                    timeout=200,
                )
                if response.status_code == 401:
                    st.session_state.token = None
                    st.session_state.employee = None
                    st.session_state.messages = []
                    st.session_state.voice_key += 1
                    st.rerun()
                if response.status_code in (400, 413, 422, 503):
                    st.error(response.json().get("detail", "Could not process recording."))
                else:
                    response.raise_for_status()
                    result = response.json()
                    st.session_state.messages.extend([
                        {"role": "user", "answer": result["transcript"]},
                        {"role": "assistant", **result},
                    ])
                    st.session_state.voice_key += 1
                    st.rerun()
            except (httpx.HTTPError, ValueError, KeyError):
                st.error("Voice request unavailable. Try typing your question.")

if question := st.chat_input("Ask an HR or IT question", max_chars=4000):
    from helpdesk.security.intake import redact
    safe_question = redact(question)
    st.session_state.messages.append({"role": "user", "answer": safe_question})
    with st.chat_message("user"):
        st.write(safe_question)
    with st.chat_message("assistant"):
        with st.spinner("Checking policies and authorized records..."):
            try:
                response = httpx.post(
                    f"{API}/chat", headers=headers(),
                    json={"question": question}, timeout=100,
                )
                if response.status_code == 401:
                    st.session_state.token = None
                    st.session_state.employee = None
                    st.session_state.messages = []
                    st.rerun()
                response.raise_for_status()
                item = {"role": "assistant", **response.json()}
            except (httpx.HTTPError, ValueError):
                item = {"role": "assistant", "answer": "The helpdesk is temporarily unavailable.", "status": "unavailable"}
        st.session_state.messages.append(item)
        show_answer(item)
