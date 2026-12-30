"""Small, unauthenticated GitHub REST API client for public repositories."""
from __future__ import annotations

import base64
import re
from typing import Any
from urllib.parse import urlparse

import requests

API_ROOT = "https://api.github.com"
TIMEOUT = 20
USER_AGENT = "RepoPilot-AI/1.0"


class GitHubAPIError(RuntimeError):
    """Raised when GitHub returns an unusable response."""


def parse_repo_url(repo_url: str) -> tuple[str, str]:
    """Return (owner, repo) from a public GitHub repository URL."""
    value = (repo_url or "").strip()
    parsed = urlparse(value if "://" in value else f"https://{value}")
    if parsed.netloc.lower() not in {"github.com", "www.github.com"}:
        raise ValueError("Enter a GitHub repository URL, for example https://github.com/owner/repo.")
    parts = [p for p in parsed.path.strip("/").split("/") if p]
    if len(parts) < 2:
        raise ValueError("The URL must include both an owner and repository name.")
    owner, repo = parts[0], re.sub(r"\.git$", "", parts[1])
    if not owner or not repo or any(ch in owner + repo for ch in "?#"):
        raise ValueError("The GitHub repository URL is invalid.")
    return owner, repo


def _get(path: str) -> Any:
    url = f"{API_ROOT}{path}"
    try:
        response = requests.get(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": USER_AGENT,
            },
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        raise GitHubAPIError(f"Could not connect to GitHub: {exc}") from exc

    if response.status_code == 404:
        raise GitHubAPIError("Repository or README not found. Check that the repository is public.")
    if response.status_code == 403:
        remaining = response.headers.get("X-RateLimit-Remaining", "unknown")
        raise GitHubAPIError(
            f"GitHub API access was rate-limited or forbidden (remaining requests: {remaining}). "
            "Wait a little and try again."
        )
    if not response.ok:
        raise GitHubAPIError(f"GitHub API returned HTTP {response.status_code}: {response.text[:300]}")
    try:
        return response.json()
    except ValueError as exc:
        raise GitHubAPIError("GitHub returned an invalid JSON response.") from exc


def get_repository_info(repo_url: str) -> dict[str, Any]:
    owner, repo = parse_repo_url(repo_url)
    data = _get(f"/repos/{owner}/{repo}")
    return {
        "name": data.get("full_name", f"{owner}/{repo}"),
        "description": data.get("description") or "No description provided.",
        "stars": int(data.get("stargazers_count", 0)),
        "forks": int(data.get("forks_count", 0)),
        "open_issues": int(data.get("open_issues_count", 0)),
        "owner": (data.get("owner") or {}).get("login", owner),
        "html_url": data.get("html_url", repo_url),
        "default_branch": data.get("default_branch", "main"),
        "license": ((data.get("license") or {}).get("spdx_id") or "Not specified"),
        "updated_at": data.get("updated_at", "Unknown"),
    }


def get_languages(repo_url: str) -> dict[str, int]:
    owner, repo = parse_repo_url(repo_url)
    data = _get(f"/repos/{owner}/{repo}/languages")
    return {str(name): int(byte_count) for name, byte_count in data.items()}


def get_readme(repo_url: str) -> dict[str, str]:
    owner, repo = parse_repo_url(repo_url)
    data = _get(f"/repos/{owner}/{repo}/readme")
    encoded = data.get("content", "")
    if not encoded:
        raise GitHubAPIError("The repository has no readable README content.")
    try:
        content = base64.b64decode(encoded).decode("utf-8", errors="replace")
    except (ValueError, TypeError) as exc:
        raise GitHubAPIError("GitHub returned README content that could not be decoded.") from exc
    return {
        "name": data.get("name", "README"),
        "html_url": data.get("html_url", ""),
        "content": content[:18000],
    }
