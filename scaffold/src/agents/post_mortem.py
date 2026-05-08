from __future__ import annotations

from src.runtime_context import RuntimeContext
from src.state import AgentState, Verdict


class PostMortemAgent:
    """Writes learning artifact and KB pointer (stub)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self.ctx = ctx

    def run(self, state: AgentState) -> AgentState:
        out = state.model_copy(deep=True)
        out.phase = "post_mortem"
        out.last_producer = "post_mortem"
        timeline = [
            "Triage + orchestration",
            state.lane.value if state.lane else "unknown lane",
            "Mitigation / delivery",
            f"Deploy: {state.artifacts.get('deploy_result', {}).get('phase', 'n/a')}",
        ]
        out.artifacts["post_mortem"] = {
            "title": state.task.title,
            "timeline": timeline,
            "action_items": [
                "Add SLO burn alert on checkout error rate",
                "Extend integration tests for timeout behavior",
            ],
            "kb_pointer": "kb://postmortems/draft/auto-generated",
        }
        # Simulate KB write-through
        self.ctx.kb.search(query=f"postmortem:{state.task.id}", top_k=1)
        out.verdict = Verdict.SUCCESS
        out.log("PostMortem: draft recorded + KB indexed (stub)")
        return out
