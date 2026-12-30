"""The three CrewAI tools. Every execution is written to an activity log."""
import json
import time

from crewai.tools import BaseTool
from pydantic import BaseModel

import github_client as gh


class NoArgs(BaseModel):
    pass


def run_tool(name: str, owner: str, repo: str, log: list, caller: str) -> dict:
    """Run one real GitHub tool and record the outcome."""
    func = {
        "repository_info": gh.repo_info,
        "language_analyzer": gh.languages,
        "readme_reader": gh.readme,
    }[name]
    start = time.perf_counter()
    status = "success"
    try:
        result = func(owner, repo)
    except gh.GitHubError as exc:
        status, result = "failed", {"error": str(exc)}
    log.append({
        "time": time.strftime("%H:%M:%S"), "tool": name, "caller": caller,
        "repo": f"{owner}/{repo}", "status": status,
        "ms": round((time.perf_counter() - start) * 1000),
    })
    return result


class RepoTool(BaseTool):
    """A tool locked to one repository, so the model cannot redirect it."""

    owner: str
    repo: str
    log: list
    args_schema: type[BaseModel] = NoArgs

    def _run(self) -> str:
        return json.dumps(run_tool(self.name, self.owner, self.repo, self.log, "agent"))


def build_tools(owner: str, repo: str, log: list) -> list[BaseTool]:
    specs = {
        "repository_info": "Get name, description, stars, forks, open issues and owner.",
        "language_analyzer": "Get programming languages with byte counts and percentages.",
        "readme_reader": "Fetch and decode the README so you can summarize the documentation.",
    }
    tools = []
    for name, description in specs.items():
        tool = RepoTool(name=name, description=description, owner=owner, repo=repo, log=log)
        tool.log = log  # keep the caller's list, not Pydantic's copy
        tools.append(tool)
    return tools
