from __future__ import annotations

from src.runtime_context import RuntimeContext
from src.state import AgentState


class CodeAnalyzerAgent:
    """Static analysis / recent-change hotspot stub."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self.ctx = ctx

    def run(self, state: AgentState) -> AgentState:
        out = state.model_copy(deep=True)
        out.phase = "analyzed"
        out.last_producer = "code_analyzer"
        repo = state.artifacts.get("repo", "acme/checkout-service")
        commits = self.ctx.github.get_recent_commits(repo, limit=5)
        out.artifacts["analyzer_report"] = {
            "repo": repo,
            "risk_score": 0.35,
            "recent_commits": commits,
            "hotspots": ["handlers/login.go", "middleware/auth.go"],
            "notes": "Recent deploy touched checkout timeouts — correlate with incident if any.",
        }
        out.log("CodeAnalyzer: report generated")
        return out
