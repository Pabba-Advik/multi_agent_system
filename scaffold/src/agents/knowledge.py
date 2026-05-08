from __future__ import annotations

from src.runtime_context import RuntimeContext
from src.state import AgentState


class KnowledgeAgent:
    """Retrieves KB snippets (vector stub)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self.ctx = ctx

    def run(self, state: AgentState) -> AgentState:
        out = state.model_copy(deep=True)
        out.phase = "kb_retrieval"
        out.last_producer = "knowledge"
        q = f"{state.task.title} {state.task.description}"[:500]
        hits = self.ctx.kb.search(query=q, top_k=3, tenant_id=state.task.tenant_id)
        out.artifacts["kb_hits"] = hits
        out.log(f"Knowledge: retrieved {len(hits)} passages")
        return out
