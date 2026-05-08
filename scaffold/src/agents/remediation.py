from __future__ import annotations

from src.runtime_context import RuntimeContext
from src.state import AgentState


class RemediationAgent:
    """
    Chooses mitigation path.
    Demo: first remediation proposes hotfix; after deploy rollback path, prefer ops stabilization.
    """

    def __init__(self, ctx: RuntimeContext) -> None:
        self.ctx = ctx

    def run(self, state: AgentState) -> AgentState:
        out = state.model_copy(deep=True)
        out.phase = "remediation_planned"
        out.last_producer = "remediation"
        out, n = out.bump("remediation_round")

        prior_deploy = state.artifacts.get("deploy_result") or {}
        skip_dev = False
        if prior_deploy.get("phase") == "rolled_back":
            action = "ops_roll_forward_retry"
            plan = "Adjust canary traffic weight + extend health probe; redeploy previous known-good then re-apply hotfix."
            skip_dev = True
        elif n == 1:
            action = "hotfix"
            plan = "Implement defensive timeout + rate limit guard in login/checkout paths; canary deploy."
        else:
            action = "hotfix"
            plan = "Continue hotfix iteration based on latest failure signals."

        out.artifacts["remediation_action"] = action
        out.artifacts["skip_dev"] = skip_dev
        out.artifacts["remediation_plan"] = {
            "round": n,
            "action": action,
            "summary": plan,
            "verification": ["error_rate < 1%", "p99 < 800ms"],
        }
        out.retry_counts["remediation"] = n
        out.log(f"Remediation: action={action} round={n}")
        return out
