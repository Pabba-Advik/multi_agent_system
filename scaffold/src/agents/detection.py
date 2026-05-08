from __future__ import annotations

from src.runtime_context import RuntimeContext
from src.state import AgentState


class DetectionAgent:
    """Normalize alert + open incident record (PagerDuty stub)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self.ctx = ctx

    def run(self, state: AgentState) -> AgentState:
        out = state.model_copy(deep=True)
        out.phase = "detected"
        out.last_producer = "detection"
        body = f"{state.task.title}\n\n{state.task.description}"
        inc = self.ctx.pagerduty.open_incident(
            title=state.task.title,
            severity=state.task.severity.value,
            dedupe_key=f"{state.task.id}:dedupe",
            body=body,
        )
        health = self.ctx.metrics.query_service_health("checkout-service")
        out.artifacts["incident_record"] = inc
        out.artifacts["metrics_snapshot"] = health
        out.log(f"Detection: incident={inc.get('incident_id')} error_rate={health.get('error_rate_5m')}")
        return out
