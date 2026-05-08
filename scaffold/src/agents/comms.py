from __future__ import annotations

from src.runtime_context import RuntimeContext
from src.state import AgentState


class CommunicationsAgent:
    """Stakeholder updates via Slack stub."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self.ctx = ctx

    def run(self, state: AgentState) -> AgentState:
        out = state.model_copy(deep=True)
        out.phase = "comms"
        out.last_producer = "communications"
        inc = state.artifacts.get("incident_record") or {}
        action = state.artifacts.get("remediation_action", "n/a")
        text = (
            f"Incident {inc.get('incident_id', 'n/a')}: {state.task.title}\n"
            f"Remediation action: {action}\n"
            f"Status: engineering executing mitigations (automated agent run {state.task.id})"
        )
        msg = self.ctx.slack.post_message(
            channel="#incidents",
            text=text,
            idempotency_key=f"{state.task.id}:slack:{action}",
        )
        out.artifacts["comms_result"] = msg
        out.log(f"Communications: posted slack permalink={msg.get('permalink')}")
        return out
