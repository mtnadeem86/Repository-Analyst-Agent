"""Three real CrewAI tools backed by the public GitHub REST API."""
from __future__ import annotations

from typing import Callable

from crewai.tools import tool

from github_client import get_languages, get_readme, get_repository_info


def build_repository_tools(activity_callback: Callable[[str], None] | None = None):
    """Create tools with an optional callback for live UI activity logging."""
    def log(message: str) -> None:
        if activity_callback:
            activity_callback(message)

    @tool("Repository Info Tool")
    def repository_info_tool(repo_url: str) -> str:
        """Fetch repository name, description, stars, forks, open issues and owner.
        Args:
            repo_url: Full public GitHub repository URL.
        """
        log(f"Repository Info Tool — GET /repos/{repo_url.strip().rstrip('/').split('/')[-2:]}")
        info = get_repository_info(repo_url)
        return str(info)

    @tool("Language Analyzer Tool")
    def language_analyzer_tool(repo_url: str) -> str:
        """Retrieve programming languages and their byte usage from GitHub.
        Args:
            repo_url: Full public GitHub repository URL.
        """
        log("Language Analyzer Tool — GET /languages")
        languages = get_languages(repo_url)
        total = sum(languages.values())
        if not total:
            return "GitHub reports no language byte data for this repository."
        rows = [
            f"{name}: {size:,} bytes ({size / total * 100:.1f}%)"
            for name, size in sorted(languages.items(), key=lambda item: item[1], reverse=True)
        ]
        return "\n".join(rows)

    @tool("README Reader Tool")
    def readme_reader_tool(repo_url: str) -> str:
        """Fetch and decode the repository README. Return its text for analysis.
        Args:
            repo_url: Full public GitHub repository URL.
        """
        log("README Reader Tool — GET /readme, decode Base64 content")
        readme = get_readme(repo_url)
        return f"README file: {readme['name']}\nSource: {readme['html_url']}\n\n{readme['content']}"

    return [repository_info_tool, language_analyzer_tool, readme_reader_tool]
