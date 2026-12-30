"""RepoPilot AI: Streamlit dashboard."""
import os

import altair as alt
import pandas as pd
import streamlit as st

import agent
from github_client import GitHubError, parse_repo_url
from memory_store import MemoryStore
from tools import run_tool

st.set_page_config(page_title="RepoPilot AI", page_icon="🧭", layout="wide")
st.markdown("""<style>
.hero{background:#24292f;color:#fff;border-radius:8px;padding:18px 22px;margin-bottom:16px}
.hero h1{color:#fff;font-size:1.7rem;margin:0;padding:0}.hero p{color:#c9d1d9;margin:4px 0 0}
[data-testid="stMetric"]{border:1px solid #8b949e66;border-radius:6px;padding:12px}
[data-testid="stBaseButton-primary"]{background:#1f883d;border-color:#1f883d;color:#fff}
</style>
<div class="hero"><h1>RepoPilot AI</h1>
<p>Ask questions about any public GitHub repository.</p></div>""", unsafe_allow_html=True)


def secret(name: str) -> str:
    try:
        return st.secrets.get(name, "")
    except Exception:  # no secrets file is a normal setup
        return ""


if token := secret("GITHUB_TOKEN"):
    os.environ["GITHUB_TOKEN"] = token

state = st.session_state
for key, default in {"repo": None, "data": {}, "report": "", "messages": [],
                     "activity": [], "valid_key": "", "memory": None,
                     "style": "Beginner", "model": agent.MODELS[0]}.items():
    state.setdefault(key, default)

with st.sidebar:
    st.header("Settings")
    api_key = st.text_input("Gemini API key", type="password").strip()
    if st.button("Validate key", disabled=not api_key):
        ok, message = agent.validate_key(api_key)
        state.valid_key = api_key if ok else ""
        (st.success if ok else st.error)(message)
    ready = bool(api_key) and state.valid_key == api_key
    st.caption("✅ Key validated" if ready else "Validate your key to enable the AI.")

    with st.expander("Long-term memory (optional)"):
        uri = secret("MONGODB_URI") or st.text_input("MongoDB Atlas URI", type="password")
        phrase = st.text_input("Private memory passphrase (8+ characters)", type="password",
                               help="Anyone who knows it can see this memory. Use a unique one.")
        if st.button("Connect", disabled=not (uri and len(phrase) >= 8)):
            store = MemoryStore(uri, phrase)
            state.memory = store if store.connected else None
            if store.connected:
                prefs = store.load().get("preferences", {})
                state.style = prefs.get("style", state.style)
                if prefs.get("model") in agent.MODELS:
                    state.model = prefs["model"]
            else:
                st.error("Could not connect. The app still works without memory.")
        if state.memory:
            st.success("Memory connected")

    st.selectbox("Explanation level", ["Beginner", "Intermediate", "Expert"], key="style")
    st.selectbox("Preferred model", agent.MODELS, key="model")
    if state.memory:
        if st.button("Save preferences"):
            saved = state.memory.save_preferences(state.style, state.model)
            (st.success if saved else st.warning)("Saved" if saved else "Save failed")
        for item in state.memory.load().get("repositories", [])[:5]:
            st.caption(f"Analyzed before: {item['name']}")
        if st.button("Delete my stored memory"):
            st.info("Deleted" if state.memory.forget() else "Delete failed")

    if st.button("New Chat", width="stretch"):
        state.messages = []
    if st.button("Clear Analysis", width="stretch"):
        state.update(repo=None, data={}, report="", messages=[], activity=[])

url = st.text_input("GitHub repository URL", placeholder="https://github.com/streamlit/streamlit")


def run_agent(question: str, history: list | None = None) -> str | None:
    owner, repo = state.repo
    with st.status("RepositoryAnalystAgent is working…") as status:
        try:
            answer, used = agent.ask_agent(
                question, owner, repo, api_key, state.model, state.activity,
                history, state.style, status.write)
            status.update(label=f"Answered with {used}", state="complete")
            return answer
        except agent.AgentError as exc:
            status.update(label=str(exc), state="error")
            return None


if st.button("Analyze Repository", type="primary"):
    try:
        owner, repo = parse_repo_url(url)
    except GitHubError as exc:
        st.error(str(exc))
    else:
        state.update(repo=None, data={}, report="", messages=[])
        info = run_tool("repository_info", owner, repo, state.activity, "dashboard")
        if "error" in info:
            st.error(info["error"])
        else:
            state.repo = (owner, repo)
            state.data = {"info": info}
            for name in ("language_analyzer", "readme_reader"):
                state.data[name] = run_tool(name, owner, repo, state.activity, "dashboard")
            if state.memory:
                state.memory.add_repository(info["name"])
            if ready:
                state.report = run_agent(agent.ANALYSIS_REQUEST) or ""

main, side = st.columns([3, 1])
with side:
    st.subheader("Agent Activity")
    activity_box = st.container(height=420)

with main:
    if not state.repo:
        st.info("Enter a repository URL and select Analyze Repository to begin.")
    else:
        info = state.data["info"]
        st.subheader(info["name"])
        st.text(info["description"])
        st.link_button("Open on GitHub", info["url"])
        cards = st.columns(4)
        for col, label, value in zip(
                cards, ["Stars", "Forks", "Open issues + PRs", "Owner"],
                [info["stars"], info["forks"], info["open_issues_and_prs"], info["owner"]]):
            col.metric(label, f"{value:,}" if isinstance(value, int) else value)

        overview, langs, readme_tab = st.tabs(["Analysis", "Languages", "README"])
        with overview:
            if state.report:
                st.markdown(state.report)
            else:
                st.info("Validate a Gemini key to generate the summary and technical explanation.")
                if ready and st.button("Generate analysis"):
                    state.report = run_agent(agent.ANALYSIS_REQUEST) or ""
                    if state.report:
                        st.rerun()
        with langs:
            data = state.data["language_analyzer"]
            if "error" in data or not data:
                st.warning(data.get("error", "No languages detected."))
            else:
                frame = pd.DataFrame([{"Language": k, **v} for k, v in data.items()])
                st.altair_chart(alt.Chart(frame).mark_arc(innerRadius=70).encode(
                    theta="bytes:Q", color="Language:N", tooltip=["Language", "percent", "bytes"]))
                st.bar_chart(frame, x="Language", y="percent", horizontal=True)
        with readme_tab:
            doc = state.data["readme_reader"]
            if "error" in doc:
                st.warning(doc["error"])
            else:
                if doc["truncated"]:
                    st.caption("Long README: only the first 12,000 characters are used.")
                st.code(doc["content"], language="markdown", wrap_lines=True)

        st.subheader("Chat")
        for message in state.messages:
            st.chat_message(message["role"]).markdown(message["content"])
        if question := st.chat_input("Ask a follow-up question", disabled=not ready):
            st.chat_message("user").markdown(question)
            if answer := run_agent(question, state.messages):
                state.messages += [{"role": "user", "content": question},
                                   {"role": "assistant", "content": answer}]
                st.chat_message("assistant").markdown(answer)

# Filled last so it includes tools run during this pass.
with activity_box:
    if not state.activity:
        st.caption("No tools have run yet.")
    for e in reversed(state.activity):
        icon = "✅" if e["status"] == "success" else "❌"
        st.markdown(f"{icon} **{e['tool']}**")
        st.caption(f"{e['time']} · {e['caller']} · {e['ms']} ms · {e['repo']}")
