from __future__ import annotations

from src.runtime_context import RuntimeContext
from src.state import AgentState


class DeveloperAgent:
    """Produces patch + PR metadata using GitHub stub."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self.ctx = ctx

    def run(self, state: AgentState) -> AgentState:
        out = state.model_copy(deep=True)
        out.phase = "coding"
        out.last_producer = "developer"
        out, n = out.bump("developer_round")
        repo = state.artifacts.get("repo", "acme/checkout-service")

        # Patch content evolves slightly per round (demo)
        patch = (
            f"--- a/handlers/login.go\n+++ b/handlers/login.go\n"
            f"+ // round {n}: add token-bucket limiter (stub)\n"
            f"+ limiter := NewRateLimiter(100, time.Minute)\n"
        )
        if state.scenario == "p1_incident" and state.artifacts.get("remediation_action") == "hotfix":
            patch += "+ // hotfix: reduce upstream timeout\n+ client.Timeout = 5s\n"

        key = f"{state.task.id}:dev:{n}"
        pr = self.ctx.github.create_pull_request(
            repo=repo,
            title=f"[bot] {state.task.title} (round {n})",
            body="Automated patch — see patch_summary.",
            patch_summary=patch[:200],
            idempotency_key=key,
        )
        out.artifacts["patch"] = patch
        out.artifacts["pull_request"] = pr
        out.retry_counts["developer"] = n
        out.log(f"Developer: PR draft round={n} url={pr.get('html_url')}")
        return out
