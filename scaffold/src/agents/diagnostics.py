from __future__ import annotations

from src.runtime_context import RuntimeContext
from src.state import AgentState


class DiagnosticsAgent:
    """RCA loop — confidence grows each iteration until threshold."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self.ctx = ctx

    def run(self, state: AgentState) -> AgentState:
        out = state.model_copy(deep=True)
        out.phase = "rca"
        out.last_producer = "diagnostics"
        out, iter_n = out.bump("rca_iteration")

        base_conf = 0.55 + 0.15 * iter_n
        confidence = min(0.95, base_conf)
        hypothesis = [
            {
                "name": "recent_deploy_regression",
                "confidence": confidence,
                "evidence": [state.artifacts.get("metrics_snapshot", {}).get("deploy_marker", "n/a")],
            },
            {
                "name": "upstream_timeout",
                "confidence": round(confidence - 0.1, 2),
                "evidence": ["Elevated p99 latency in snapshot"],
            },
        ]
        out.artifacts["rca"] = {
            "iteration": iter_n,
            "confidence_max": max(h["confidence"] for h in hypothesis),
            "hypotheses": hypothesis,
        }
        out.retry_counts["rca"] = iter_n
        out.log(f"Diagnostics: iteration={iter_n} confidence_max={out.artifacts['rca']['confidence_max']}")
        return out
