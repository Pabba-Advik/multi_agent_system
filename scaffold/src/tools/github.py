"""
Git / GitHub stub.

Real interface (swap-in):
- REST: https://docs.github.com/en/rest
- Typical methods:
    - create_pull(title, body, head, base, idempotency_key) -> { html_url, number }
    - get_file(repo, path, ref) -> content
    - create_commit / apply_patch via git CLI in sandbox

This stub logs actions and returns canned URLs for demos.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class GitHubClient:
    token: str = "stub-token"

    def create_pull_request(
        self,
        *,
        repo: str,
        title: str,
        body: str,
        patch_summary: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        print(f"[GitHub stub] PR idempotency_key={idempotency_key} repo={repo} title={title!r}")
        return {
            "html_url": f"https://github.example/{repo}/pull/42",
            "number": 42,
            "title": title,
            "body": body,
            "patch_summary": patch_summary,
        }

    def get_recent_commits(self, repo: str, limit: int = 5) -> list[dict[str, Any]]:
        print(f"[GitHub stub] recent_commits repo={repo} limit={limit}")
        return [
            {"sha": "abc123", "message": "feat: checkout latency"},
            {"sha": "def456", "message": "fix: retry budget"},
        ]
