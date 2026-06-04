from __future__ import annotations

import json
import os
import re

import requests

from ..config import FIXTURES_DIR, get_repo


def _issue_number(ref: str) -> int:
    m = re.search(r"(\d+)\s*$", str(ref).strip().rstrip("/"))
    if not m:
        raise ValueError(f"Could not parse an issue number from {ref!r}")
    return int(m.group(1))


def _owner_repo(clone_url: str) -> tuple[str, str]:
    m = re.search(r"github\.com[/:]([^/]+)/([^/.]+)", clone_url)
    if not m:
        raise ValueError(f"Cannot derive owner/repo from {clone_url}")
    return m.group(1), m.group(2)


def _fixture_path(repo_key: str, number: int):
    return FIXTURES_DIR / f"{repo_key}-issue-{number}.json"


def load_issue(ref: str, repo_key: str, offline: bool = False) -> dict:
    number = _issue_number(ref)
    spec = get_repo(repo_key)

    if offline:
        path = _fixture_path(repo_key, number)
        if not path.exists():
            raise FileNotFoundError(
                f"--offline set but no fixture at {path}. Run online once to cache it."
            )
        return json.loads(path.read_text(encoding="utf-8"))

    owner, name = _owner_repo(spec.clone_url)
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    url = f"https://api.github.com/repos/{owner}/{name}/issues/{number}"
    resp = requests.get(url, headers=headers, timeout=30)
    if resp.status_code >= 400:
        raise RuntimeError(f"GitHub API {resp.status_code}: {resp.text[:300]}")
    raw = resp.json()

    issue = {
        "number": raw["number"],
        "title": raw["title"],
        "body": raw.get("body") or "",
        "labels": [l["name"] for l in raw.get("labels", [])],
        "url": raw.get("html_url"),
        "state": raw.get("state"),
    }
    # Cache as a fixture so the same issue runs offline later.
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    _fixture_path(repo_key, number).write_text(json.dumps(issue, indent=2), encoding="utf-8")
    return issue
