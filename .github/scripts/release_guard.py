"""Verify a release tag without modifying repository state."""

import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from depicdocs import DepicPipeline
from depicdocs.tables import parse_html_table

# M1a temporarily shared the hotfix version. Keep the dev2 target explicit
# so the local preflight can distinguish the intended historical commit.
_DEV2_COMMIT = "aaa3a40c8a5dc204c72cac6fcd56323184772e51"

REQUIRED_CHECKS = {
    "lint",
    "test (ubuntu-latest, 3.11)",
    "test (ubuntu-latest, 3.12)",
    "test (ubuntu-latest, 3.13)",
    "test (ubuntu-latest, 3.14)",
    "test (windows-latest, 3.12)",
}


def github_get(endpoint: str, **params: str | int) -> dict:
    base = os.environ["GITHUB_API_URL"]
    repo = os.environ["GITHUB_REPOSITORY"]
    request = Request(
        f"{base}/repos/{repo}/{endpoint}?{urlencode(params)}",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
        },
    )
    with urlopen(request, timeout=20) as response:
        return json.load(response)


def verify_ci(sha: str) -> None:
    runs = github_get("actions/workflows/ci.yml/runs", head_sha=sha, event="push")["workflow_runs"]
    if not runs:
        raise RuntimeError(f"CI push run missing for {sha}; rerun the guard after CI finishes.")

    run = max(runs, key=lambda item: item["id"])
    if run["conclusion"] != "success":
        raise RuntimeError(f"CI run must succeed before release: {run['html_url']}")

    suite = run["check_suite_id"]
    checks = github_get(f"check-suites/{suite}/check-runs", per_page=100, filter="latest")
    outcomes = {
        check["name"]: check["conclusion"]
        for check in checks["check_runs"]
        if check["app"]["slug"] == "github-actions" and check["head_sha"] == sha
    }
    failures = sorted(name for name in REQUIRED_CHECKS if outcomes.get(name) != "success")
    if failures:
        raise RuntimeError(f"CI checks missing or unsuccessful: {', '.join(failures)}")


def verify_hotfix() -> None:
    document = "Intro line\x0cpage two text\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\nAfter."
    content = "\n".join(chunk.content for chunk in DepicPipeline().process(document))
    if not all(fragment in content for fragment in ("page two text", "A: 1 | B: 2", "After.")):
        raise RuntimeError("C16 smoke check failed: content was lost after a form feed.")

    table = parse_html_table("<table><tr><th>A</th></tr><tr><td>Line<br>Two</td></tr></table>")
    if table is None or table.rows != [["Line Two"]]:
        raise RuntimeError("C17 smoke check failed: HTML line break did not separate cell text.")


def main() -> None:
    tag = os.environ["GITHUB_REF_NAME"]
    project = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))["project"]
    version = project["version"]
    if tag != f"v{version}":
        raise RuntimeError(f"Tag {tag} does not match pyproject.toml version {version}.")

    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if tag == "v0.2.0.dev2" and sha != _DEV2_COMMIT:
        raise RuntimeError(f"Tag {tag} must point to hotfix commit {_DEV2_COMMIT}, found {sha}.")
    if subprocess.run(["git", "merge-base", "--is-ancestor", sha, "origin/main"]).returncode:
        raise RuntimeError(f"Tagged commit {sha} is not on origin/main.")

    verify_ci(sha)
    verify_hotfix()
    print(f"{tag} passed release verification for {sha}.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
