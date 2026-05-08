from __future__ import annotations

from src.runtime_context import RuntimeContext
from src.state import AgentState


class TestAgent:
    """Runs CI tests (stub) — demo fails once then passes for dev scenario."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self.ctx = ctx

    def run(self, state: AgentState) -> AgentState:
        out = state.model_copy(deep=True)
        out.phase = "testing"
        out.last_producer = "test"
        out, round_n = out.bump("test_round")
        repo = state.artifacts.get("repo", "acme/checkout-service")
        ref = state.artifacts.get("pull_request", {}).get("number", "local")

        force_fail = None
        if state.scenario == "dev_feature":
            force_fail = 1  # fail first round only

        key = f"{state.task.id}:test:{round_n}"
        result = self.ctx.ci.run_tests(
            repo=str(repo),
            ref=str(ref),
            suite="unit+integration",
            idempotency_key=key,
            force_fail_round=force_fail,
            current_round=round_n,
        )
        out.artifacts["test_result"] = result
        out.retry_counts["test"] = round_n
        out.log(f"Test: status={result['status']} round={round_n}")
        return out
