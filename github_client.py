"""Small cached client for GitHub's public REST API."""
import base64
import os
import re
import time
from datetime import datetime, timezone

import requests

API = "https://api.github.com"
TTL = 600
_cache: dict[str, tuple[float, dict]] = {}


class GitHubError(Exception):
    pass


def parse_repo_url(url: str) -> tuple[str, str]:
    match = re.fullmatch(
        r"(?:(?:https?://)?(?:www\.)?github\.com/|git@github\.com:)?"
        r"([A-Za-z0-9-]+)/([A-Za-z0-9._-]+?)(?:\.git)?(?:[/?#].*)?",
        url.strip(),
    )
    if not match or match[2] in (".", ".."):
        raise GitHubError("Enter a URL like https://github.com/owner/repository")
    return match[1], match[2]


def _get(path: str) -> dict:
    hit = _cache.get(path)
    if hit and time.time() - hit[0] < TTL:
        return hit[1]
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "RepoPilot-AI"}
    # Optional: a server-side token only raises the rate limit.
    if token := os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    try:
        r = requests.get(API + path, headers=headers, timeout=15)
        if r.status_code == 404:
            raise GitHubError("Not found. The repository may be private, or the item does not exist.")
        if r.status_code in (403, 429) and r.headers.get("x-ratelimit-remaining") == "0":
            reset = datetime.fromtimestamp(int(r.headers.get("x-ratelimit-reset", 0)), timezone.utc)
            raise GitHubError(f"GitHub rate limit reached. Try again after {reset:%H:%M} UTC.")
        if not r.ok:
            raise GitHubError(f"GitHub returned HTTP {r.status_code}.")
        data = r.json()
    except (requests.RequestException, ValueError) as exc:
        raise GitHubError("Could not reach GitHub. Please try again.") from exc
    if len(_cache) >= 200:
        _cache.clear()
    _cache[path] = (time.time(), data)
    return data


def repo_info(owner: str, repo: str) -> dict:
    d = _get(f"/repos/{owner}/{repo}")
    if d.get("private"):
        raise GitHubError("Only public repositories are supported.")
    return {
        "name": d["full_name"],
        "description": d.get("description") or "No description",
        "stars": d["stargazers_count"],
        "forks": d["forks_count"],
        "open_issues_and_prs": d["open_issues_count"],
        "owner": d["owner"]["login"],
        "url": d["html_url"],
    }


def languages(owner: str, repo: str) -> dict:
    data = _get(f"/repos/{owner}/{repo}/languages")
    total = sum(data.values()) or 1
    return {k: {"bytes": v, "percent": round(v * 100 / total, 1)} for k, v in data.items()}


def readme(owner: str, repo: str, limit: int = 12000) -> dict:
    d = _get(f"/repos/{owner}/{repo}/readme")
    text = base64.b64decode(d.get("content", "")).decode("utf-8", errors="replace")
    text = re.sub(r"<!--.*?-->|!\[[^\]]*\]\([^)]*\)|<img[^>]*>", "", text, flags=re.S)
    return {"file": d.get("name"), "truncated": len(text) > limit, "content": text[:limit]}
