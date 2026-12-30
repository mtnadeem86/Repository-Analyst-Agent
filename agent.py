"""CrewAI repository analyst powered by Groq."""
from __future__ import annotations

import os
import random
import time
from typing import Callable

from crewai import Agent, Crew, Process, Task, LLM

from tools import build_repository_tools

DEFAULT_MODEL = "llama-3.3-70b-versatile"
FALLBACK_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "openai/gpt-oss-20b",
]


def _is_transient(exc: Exception) -> bool:
    message = str(exc).lower()
    return any(token in message for token in (
        "429", "503", "rate limit", "service unavailable", "temporarily unavailable",
        "overloaded", "capacity", "timeout",
    ))


def run_repository_analysis(
    repo_url: str,
    question: str,
    api_key: str,
    activity_callback: Callable[[str], None] | None = None,
    conversation_context: str = "",
) -> str:
    """Run one analyst agent; retry transient provider errors with model fallback."""
    if not api_key or not api_key.strip():
        raise ValueError("Enter your Groq API key in the sidebar.")
    tools = build_repository_tools(activity_callback)
    models = list(dict.fromkeys([os.getenv("GROQ_MODEL", DEFAULT_MODEL), *FALLBACK_MODELS]))
    last_error: Exception | None = None

    for model_index, model_name in enumerate(models):
        for attempt in range(3):
            try:
                llm = LLM(
                    model=f"groq/{model_name}",
                    api_key=api_key.strip(),
                    temperature=0.2,
                    max_retries=1,
                )
                analyst = Agent(
                    role="RepositoryAnalystAgent",
                    goal=(
                        "Accurately analyze public GitHub repositories using the supplied GitHub tools, "
                        "then explain architecture, technologies, setup, and implementation clearly."
                    ),
                    backstory=(
                        "You are a senior software repository analyst. You ground repository facts in tool "
                        "results, distinguish evidence from inference, and never invent files or capabilities."
                    ),
                    tools=tools,
                    llm=llm,
                    verbose=False,
                    allow_delegation=False,
                    max_iter=7,
                )
                task = Task(
                    description=(
                        f"Analyze this public GitHub repository: {repo_url}\n\n"
                        f"User request: {question}\n\n"
                        f"Conversation context (may be empty): {conversation_context[-5000:]}\n\n"
                        "Use the Repository Info Tool, Language Analyzer Tool, and README Reader Tool as "
                        "needed. For an initial analysis, use all three. For follow-up questions, use tools "
                        "to verify current repository facts. Summarize the README in your own words, explain "
                        "the language mix, and answer the user's question. Cite evidence in prose by naming "
                        "the tool/data used. If information is unavailable, say so. Do not claim to inspect "
                        "source files that these tools did not fetch."
                    ),
                    expected_output=(
                        "A clear Markdown answer with a concise repository overview, verified facts, "
                        "README/documentation summary where relevant, and a direct technical answer."
                    ),
                    agent=analyst,
                )
                crew = Crew(agents=[analyst], tasks=[task], process=Process.sequential, verbose=False)
                result = crew.kickoff()
                return str(getattr(result, "raw", result))
            except Exception as exc:
                last_error = exc
                if not _is_transient(exc):
                    raise RuntimeError(f"Groq/CrewAI request failed: {exc}") from exc
                if attempt < 2:
                    delay = min(2 ** attempt + random.random(), 8)
                    if activity_callback:
                        activity_callback(
                            f"Groq returned a temporary 429/503-style error; retrying {model_name} "
                            f"in {delay:.1f}s (attempt {attempt + 2}/3)."
                        )
                    time.sleep(delay)
                else:
                    break
        if activity_callback and model_index < len(models) - 1:
            activity_callback(f"Switching to Groq fallback model: {models[model_index + 1]}")
    raise RuntimeError(
        "All configured Groq models failed after retries. Check your key, model availability, "
        f"quota and network. Last error: {last_error}"
    ) from last_error


def validate_groq_key(api_key: str) -> tuple[bool, str]:
    """Validate a Groq key with a lightweight models-list request."""
    import requests

    if not api_key or not api_key.strip():
        return False, "Please enter a Groq API key."
    try:
        response = requests.get(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": f"Bearer {api_key.strip()}"},
            timeout=15,
        )
        if response.status_code == 200:
            return True, "Groq API key validated."
        if response.status_code in (401, 403):
            return False, "Groq rejected this API key. Check that it is correct."
        if response.status_code == 429:
            return False, "Groq key accepted by endpoint, but the account is rate-limited. Try later."
        return False, f"Groq validation returned HTTP {response.status_code}: {response.text[:200]}"
    except requests.RequestException as exc:
        return False, f"Could not reach Groq to validate the key: {exc}"
