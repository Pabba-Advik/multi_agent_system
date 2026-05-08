from __future__ import annotations

from src.runtime_context import RuntimeContext
from src.state import AgentState


class ReviewerAgent:
    """Quality gate — request_changes once then approve (demo determinism)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self.ctx = ctx

    def run(self, state: AgentState) -> AgentState:
        out = state.model_copy(deep=True)
        out.phase = "review"
        out.last_producer = "reviewer"
        out, round_n = out.bump("review_round")

        tests = (state.artifacts.get("test_result") or {}).get("status")
        if tests != "passed":
            decision = "blocked"
            notes = "Tests must pass before approval."
        elif round_n == 1:
            decision = "request_changes"
            notes = "Add explicit test for 429 body schema."
        else:
            decision = "approve"
            notes = "LGTM — security checklist satisfied (stub)."

        out.artifacts["review_result"] = {"decision": decision, "round": round_n, "notes": notes}
        out.retry_counts["review"] = round_n
        out.log(f"Reviewer: decision={decision} round={round_n}")
        return out
