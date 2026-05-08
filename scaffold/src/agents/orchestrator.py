from __future__ import annotations

from src.runtime_context import RuntimeContext
from src.state import AgentState, Lane, TaskKind


class OrchestratorAgent:
    """Selects lane and seeds plan metadata (DAG stub)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self.ctx = ctx

    def run(self, state: AgentState) -> AgentState:
        out = state.model_copy(deep=True)
        out.phase = "planned"
        out.last_producer = "orchestrator"
        if out.task.kind == TaskKind.INCIDENT:
            out.lane = Lane.INCIDENT
        else:
            out.lane = Lane.DEV
        out.artifacts["plan"] = {
            "lane": out.lane.value,
            "steps": ["validate", "execute", "learn"],
            "token_budget": 50_000,
        }
        out.log(f"Orchestrator: lane={out.lane.value} plan seeded")
        return out
