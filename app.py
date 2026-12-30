"""RepoPilot AI — GitHub Repository Analyst Agent."""
from __future__ import annotations

import os
import re
import uuid
from datetime import datetime

import pandas as pd
import plotly.express as px
import streamlit as st

from agent import run_repository_analysis, validate_groq_key
from github_client import GitHubAPIError, get_languages, get_repository_info, parse_repo_url
from memory_store import MongoMemoryStore

st.set_page_config(
    page_title="RepoPilot AI | GitHub Repository Analyst",
    page_icon="🐙",
    layout="wide",
    initial_sidebar_state="expanded",
)

CSS = """
<style>
:root { --rp-bg:#0d1117; --rp-panel:#161b22; --rp-border:#30363d; --rp-text:#e6edf3; --rp-muted:#8b949e; --rp-green:#238636; }
.stApp { background:var(--rp-bg); color:var(--rp-text); }
[data-testid="stHeader"] { background:rgba(13,17,23,.92); }
[data-testid="stSidebar"] { background:#010409; border-right:1px solid var(--rp-border); }
.block-container { padding-top:1.5rem; max-width:1500px; }
.rp-hero { padding:1.25rem 1.4rem; border:1px solid var(--rp-border); border-radius:14px; background:linear-gradient(115deg,#161b22,#0d1117); margin-bottom:1rem; }
.rp-title { font-size:2rem; font-weight:750; letter-spacing:-.04em; color:#f0f6fc; }
.rp-sub { color:#8b949e; margin-top:.25rem; }
.rp-card { background:#161b22; border:1px solid #30363d; border-radius:12px; padding:1rem; min-height:105px; }
.rp-k { color:#8b949e; font-size:.82rem; } .rp-v { color:#f0f6fc; font-size:1.65rem; font-weight:700; margin-top:.3rem; }
.rp-panel { background:#161b22; border:1px solid #30363d; border-radius:12px; padding:1rem; }
.rp-activity { color:#c9d1d9; font-size:.85rem; padding:.35rem 0; border-bottom:1px solid #21262d; }
.stButton>button[kind="primary"] { background:#238636; border-color:#238636; }
a { color:#58a6ff !important; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "analysis" not in st.session_state:
    st.session_state.analysis = None
if "repo_url" not in st.session_state:
    st.session_state.repo_url = ""
if "activity" not in st.session_state:
    st.session_state.activity = []
if "user_id" not in st.session_state:
    st.session_state.user_id = str(uuid.uuid4())
if "groq_valid" not in st.session_state:
    st.session_state.groq_valid = False


def add_activity(message: str) -> None:
    st.session_state.activity.append(f"{datetime.now().strftime('%H:%M:%S')}  {message}")
    st.session_state.activity = st.session_state.activity[-40:]


def clear_analysis() -> None:
    st.session_state.analysis = None
    st.session_state.repo_url = ""
    st.session_state.messages = []
    st.session_state.activity = []
    st.rerun()


with st.sidebar:
    st.markdown("## 🐙 RepoPilot AI")
    st.caption("Repository intelligence, powered by Groq + CrewAI")
    st.divider()
    st.markdown("### Groq configuration")
    default_key = ""
    try:
        default_key = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        default_key = os.getenv("GROQ_API_KEY", "")
    api_key = st.text_input(
        "Groq API key",
        value=default_key,
        type="password",
        help="Stored only in this Streamlit session unless configured in Streamlit Secrets.",
    )
    if st.button("Validate API key", use_container_width=True):
        with st.spinner("Validating key with Groq..."):
            ok, message = validate_groq_key(api_key)
        st.session_state.groq_valid = ok
        (st.success if ok else st.error)(message)
    if st.session_state.groq_valid:
        st.success("Groq key validated")
    st.divider()
    st.markdown("### Optional long-term memory")
    mongo_uri = st.text_input(
        "MongoDB Atlas connection string",
        value="",
        type="password",
        help="Optional. Leave blank to use session-only memory.",
    )
    memory_profile_id = st.text_input(
        "Memory profile ID (optional)",
        value="",
        help="Reuse the same private profile ID in later sessions to retrieve your saved repositories and preferences.",
    )
    memory_preferences = st.text_area(
        "Long-term preferences (optional)",
        placeholder="Example: Prefer concise architecture explanations and Python examples.",
        height=75,
    )
    if mongo_uri.strip() and st.button("Save preferences to MongoDB", use_container_width=True):
        try:
            profile = memory_profile_id.strip() or st.session_state.user_id
            MongoMemoryStore(mongo_uri).save_preferences(profile, memory_preferences)
            st.success("Preferences saved.")
        except Exception as exc:
            st.error(f"Could not save preferences: {exc}")
    if mongo_uri:
        st.caption("MongoDB is optional. Reuse the same profile ID to retrieve saved memory across sessions.")
    st.divider()
    st.caption("Public repositories only · No GitHub token required")


st.markdown(
    '<div class="rp-hero"><div class="rp-title">🐙 RepoPilot AI</div>'
    '<div class="rp-sub">Your intelligent GitHub repository analyst. Inspect repository signals, '
    'understand the technology stack, and ask technical follow-up questions.</div></div>',
    unsafe_allow_html=True,
)

left, right = st.columns([3, 1])
with left:
    repo_input = st.text_input(
        "GitHub repository URL",
        value=st.session_state.repo_url,
        placeholder="https://github.com/owner/repository",
        label_visibility="visible",
    )
with right:
    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    analyze_clicked = st.button("🔎 Analyze Repository", type="primary", use_container_width=True)

action_cols = st.columns([1, 1, 4])
with action_cols[0]:
    if st.button("＋ New Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()
with action_cols[1]:
    if st.button("Clear Analysis", use_container_width=True):
        clear_analysis()

if analyze_clicked:
    try:
        owner, repo = parse_repo_url(repo_input)
        if not api_key.strip():
            st.error("Add your Groq API key in the sidebar first.")
        else:
            st.session_state.repo_url = f"https://github.com/{owner}/{repo}"
            st.session_state.activity = []
            st.session_state.messages = []
            with st.spinner("Connecting to GitHub and asking RepositoryAnalystAgent to analyze..."):
                info = get_repository_info(st.session_state.repo_url)
                languages = get_languages(st.session_state.repo_url)
                # The README is fetched and summarized by the CrewAI README Reader tool.
                add_activity("Repository Info Tool — GitHub repository metadata fetched.")
                add_activity("Language Analyzer Tool — GitHub language byte counts fetched.")
                prompt = (
                    "Provide the initial repository analysis. Summarize the README, explain the "
                    "programming language distribution and likely technology stack, describe the "
                    "repository purpose and key setup/use instructions. Separate verified facts "
                    "from reasonable inferences."
                )
                answer = run_repository_analysis(
                    st.session_state.repo_url, prompt, api_key, add_activity
                )
                st.session_state.analysis = {
                    "info": info,
                    "languages": languages,
                    "answer": answer,
                    "analyzed_at": datetime.now().isoformat(timespec="seconds"),
                }
                st.session_state.messages.append({"role": "assistant", "content": answer})
                add_activity("RepositoryAnalystAgent — initial analysis completed.")
                if mongo_uri.strip():
                    try:
                        MongoMemoryStore(mongo_uri).save_analysis(
                            memory_profile_id.strip() or st.session_state.user_id,
                        st.session_state.repo_url, answer
                        )
                        add_activity("MongoDB Atlas — analysis saved to long-term memory.")
                    except Exception as exc:
                        add_activity(f"MongoDB unavailable; continuing with session memory ({exc}).")
                st.success("Repository analysis completed.")
    except (ValueError, GitHubAPIError, RuntimeError) as exc:
        st.error(str(exc))
    except Exception as exc:
        st.error(f"Unexpected analysis error: {exc}")

analysis = st.session_state.analysis
if analysis:
    info = analysis["info"]
    st.markdown(f"### [{info['name']}]({info['html_url']})")
    st.caption(info["description"])
    metrics = [
        ("⭐ Stars", f"{info['stars']:,}"),
        ("🍴 Forks", f"{info['forks']:,}"),
        ("🐛 Open issues", f"{info['open_issues']:,}"),
        ("👤 Owner", info["owner"]),
    ]
    metric_cols = st.columns(4)
    for col, (label, value) in zip(metric_cols, metrics):
        with col:
            st.markdown(
                f'<div class="rp-card"><div class="rp-k">{label}</div>'
                f'<div class="rp-v">{value}</div></div>',
                unsafe_allow_html=True,
            )
    st.write("")
    overview_col, lang_col = st.columns([1.1, 1])
    with overview_col:
        st.markdown("#### Repository details")
        st.markdown(
            f"- **Default branch:** `{info['default_branch']}`\n"
            f"- **License:** {info['license']}\n"
            f"- **Last updated:** {info['updated_at']}\n"
            f"- **Repository:** [{info['name']}]({info['html_url']})"
        )
    with lang_col:
        st.markdown("#### Programming languages")
        language_data = analysis["languages"]
        if language_data:
            total = sum(language_data.values())
            df = pd.DataFrame([
                {"Language": name, "Bytes": count, "Share": count / total * 100}
                for name, count in sorted(language_data.items(), key=lambda x: x[1], reverse=True)
            ])
            fig = px.pie(df, names="Language", values="Bytes", hole=0.55)
            fig.update_layout(
                height=300, margin=dict(t=10, b=10, l=5, r=5),
                paper_bgcolor="#0d1117", plot_bgcolor="#0d1117",
                font_color="#e6edf3", legend_title_text="",
            )
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(df[["Language", "Share"]].style.format({"Share": "{:.1f}%"}),
                         hide_index=True, use_container_width=True)
        else:
            st.info("GitHub did not report language byte counts for this repository.")

    st.markdown("#### README summary & technical analysis")
    st.markdown(analysis["answer"])

    st.divider()
    st.markdown("### Ask RepositoryAnalystAgent")
    for item in st.session_state.messages:
        with st.chat_message(item["role"]):
            st.markdown(item["content"])
    user_question = st.chat_input("Ask about architecture, setup, dependencies, code conventions...")
    if user_question:
        st.session_state.messages.append({"role": "user", "content": user_question})
        with st.chat_message("user"):
            st.markdown(user_question)
        history = "\n".join(
            f"{m['role'].upper()}: {m['content']}" for m in st.session_state.messages[-8:]
        )
        with st.chat_message("assistant"):
            with st.spinner("RepositoryAnalystAgent is thinking..."):
                try:
                    answer = run_repository_analysis(
                        st.session_state.repo_url,
                        user_question,
                        api_key,
                        add_activity,
                        conversation_context=history,
                    )
                    st.markdown(answer)
                    st.session_state.messages.append({"role": "assistant", "content": answer})
                except Exception as exc:
                    st.error(str(exc))
    st.divider()
    activity_col, memory_col = st.columns([1.2, 1])
    with activity_col:
        st.markdown("#### Agent Activity")
        if st.session_state.activity:
            for event in reversed(st.session_state.activity[-15:]):
                st.markdown(f'<div class="rp-activity">• {event}</div>', unsafe_allow_html=True)
        else:
            st.caption("Tool activity will appear here when the agent runs.")
    with memory_col:
        st.markdown("#### Memory")
        st.caption(f"Short-term memory: {len(st.session_state.messages)} chat messages in this session.")
        if mongo_uri.strip():
            if st.button("Load recent repository memories"):
                try:
                    profile = memory_profile_id.strip() or st.session_state.user_id
                    store = MongoMemoryStore(mongo_uri)
                    saved_preferences = store.get_preferences(profile)
                    if saved_preferences:
                        st.markdown("**Saved preferences**")
                        st.caption(saved_preferences)
                    records = store.get_recent(profile)
                    if records:
                        for record in records:
                            st.markdown(f"**{record.get('repo_url', 'Repository')}**")
                            st.caption((record.get("summary") or "")[:500])
                    else:
                        st.info("No saved repository memories for this session user.")
                except Exception as exc:
                    st.error(f"MongoDB memory could not be loaded: {exc}")
else:
    st.info("Paste a public GitHub repository URL and select **Analyze Repository** to begin.")
    st.markdown(
        '<div class="rp-panel"><b>What RepoPilot can do</b><br/>'
        '• Fetch live repository metadata and language byte counts from GitHub.<br/>'
        '• Read and decode the README using the GitHub REST API.<br/>'
        '• Use one CrewAI analyst to explain the repository and answer follow-up questions.<br/>'
        '• Keep session chat context, with optional MongoDB Atlas persistence.</div>',
        unsafe_allow_html=True,
    )
