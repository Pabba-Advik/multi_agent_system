"""
CI / test runner stub.

Real interface:
- Trigger workflow (GitHub Actions / CircleCI / Buildkite API)
- Poll job status
- Fetch logs artifact URL

Methods expected by agents:
    run_tests(repo, ref, suite, idempotency_key) -> { status: passed|failed|error, log_snippet }
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal


@dataclass
class CIClient:
    api_base: str = "https://ci.example"

    def run_tests(
        self,
        *,
        repo: str,
        ref: str,
        suite: str,
        idempotency_key: str,
        force_fail_round: int | None = None,
        current_round: int = 1,
    ) -> dict[str, Any]:
        """
        force_fail_round: if set and equals current_round, return failed (demo hook).
        """
        print(f"[CI stub] tests repo={repo} ref={ref} suite={suite} key={idempotency_key}")
        status: Literal["passed", "failed", "error"] = "passed"
        log = "All tests green."
        if force_fail_round is not None and current_round == force_fail_round:
            status = "failed"
            log = "AssertionError: expected 429, got 200 in test_login_rate_limit"
        return {"status": status, "log_snippet": log, "job_url": f"{self.api_base}/job/999"}
