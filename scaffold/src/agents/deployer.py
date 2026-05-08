from __future__ import annotations

from src.runtime_context import RuntimeContext
from src.state import AgentState


class DeployerAgent:
    """Canary deploy stub — fails first attempt then succeeds (demo)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self.ctx = ctx

    def run(self, state: AgentState) -> AgentState:
        out = state.model_copy(deep=True)
        out.phase = "deploy"
        out.last_producer = "deployer"
        out, attempt = out.bump("deploy_attempt")

        tag = f"build-{state.task.id}-{attempt}"
        if state.scenario == "dev_feature":
            # Smooth path for SDLC demo — still increments attempts for observability
            res = {
                "deployment": "checkout-service",
                "namespace": "prod",
                "phase": "rolled_forward",
                "attempt": attempt,
                "tag": tag,
            }
        else:
            res = self.ctx.k8s.rollout_canary(
                deployment="checkout-service",
                namespace="prod",
                tag=tag,
                attempt=attempt,
            )
        out.artifacts["deploy_result"] = res
        out.retry_counts["deploy"] = attempt
        out.log(f"Deployer: phase={res.get('phase')} attempt={attempt}")
        return out
