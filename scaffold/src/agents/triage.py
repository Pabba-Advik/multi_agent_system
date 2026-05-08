from __future__ import annotations

from src.runtime_context import RuntimeContext
from src.state import AgentState, Severity, TaskKind


class TriageAgent:
    """Classifies and prioritizes incoming work (stub: trusts TaskSpec from demo runner)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self.ctx = ctx

    def run(self, state: AgentState) -> AgentState:
        out = state.model_copy(deep=True)
        out.phase = "triaged"
        out.last_producer = "triage"
        # Stub enrichment: bump severity if description mentions production outage
        desc = (out.task.description or "").lower()
        if "p1" in desc or "production" in desc and "down" in desc:
            if out.task.kind != TaskKind.INCIDENT:
                out.task = out.task.model_copy(update={"severity": Severity.P2})
        out.log(f"Triage: kind={out.task.kind.value} severity={out.task.severity.value}")
        return out
