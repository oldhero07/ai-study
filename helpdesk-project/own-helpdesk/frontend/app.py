"""Streamlit shell for checking the UI-to-API connection."""
import os
import httpx
import streamlit as st

st.set_page_config(page_title="Employee Helpdesk", page_icon="💬", layout="wide")
st.title("Employee Helpdesk")
st.caption("HR policies · IT support · Employee records")
api_url = os.getenv("API_BASE_URL", "http://localhost:8000")
with st.sidebar:
    st.subheader("Connection")
    try:
        response = httpx.get(f"{api_url}/health", timeout=3.0)
        response.raise_for_status()
        st.success("Backend reachable")
        st.write("Agent ready:", response.json().get("agent_ready", False))
    except (httpx.HTTPError, ValueError):
        st.warning("Backend unavailable. Start the API first.")
st.info("Project setup only. Chat, source retrieval and voice are not implemented yet.")
st.chat_input("Ask an HR or IT question (coming soon)", disabled=True)
