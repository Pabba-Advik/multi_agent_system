"""LangGraph wiring: lanes, validators after producers, bounded feedback loops."""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from src.agents import (
    CodeAnalyzerAgent,
    CommunicationsAgent,
    DeployerAgent,
    DetectionAgent,
    DeveloperAgent,
    DiagnosticsAgent,
    KnowledgeAgent,
    OrchestratorAgent,
    PostMortemAgent,
    RemediationAgent,
    ReviewerAgent,
    TestAgent,
    TriageAgent,
    ValidatorAgent,
)
from src.runtime_context import RuntimeContext
from src.state import AgentState, Lane, Verdict


def _validate_fn(validator: ValidatorAgent):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        s = AgentState.model_validate(state["payload"])
        out = validator.run(s)
        return {"payload": out.model_dump(mode="json")}

    return node


def _wrap(agent):
    def node(state: dict[str, Any]) -> dict[str, Any]:
        s = AgentState.model_validate(state["payload"])
        out = agent.run(s)
        return {"payload": out.model_dump(mode="json")}

    return node


def build_graph(ctx: RuntimeContext):
    """Compile graph; each validation stage has its own node (LangGraph: one conditional router per node)."""
    triage = TriageAgent(ctx)
    orchestrator = OrchestratorAgent(ctx)
    knowledge = KnowledgeAgent(ctx)
    analyzer = CodeAnalyzerAgent(ctx)
    developer = DeveloperAgent(ctx)
    tester = TestAgent(ctx)
    reviewer = ReviewerAgent(ctx)
    detection = DetectionAgent(ctx)
    diagnostics = DiagnosticsAgent(ctx)
    remediation = RemediationAgent(ctx)
    comms = CommunicationsAgent(ctx)
    deployer = DeployerAgent(ctx)
    post_mortem = PostMortemAgent(ctx)
    validator = ValidatorAgent(ctx)

    v = _validate_fn(validator)

    def escalate(state: dict[str, Any]) -> dict[str, Any]:
        s = AgentState.model_validate(state["payload"])
        out = s.model_copy(deep=True)
        out.escalated = True
        out.verdict = Verdict.ESCALATED
        out.log("Escalate: human-in-the-loop (policy or retry exhaustion)")
        return {"payload": out.model_dump(mode="json")}

    builder = StateGraph(dict)

    # Core agents
    builder.add_node("triage", _wrap(triage))
    builder.add_node("orchestrator", _wrap(orchestrator))
    builder.add_node("knowledge", _wrap(knowledge))
    builder.add_node("analyzer", _wrap(analyzer))
    builder.add_node("developer", _wrap(developer))
    builder.add_node("test", _wrap(tester))
    builder.add_node("reviewer", _wrap(reviewer))
    builder.add_node("detection", _wrap(detection))
    builder.add_node("diagnostics", _wrap(diagnostics))
    builder.add_node("remediation", _wrap(remediation))
    builder.add_node("comms", _wrap(comms))
    builder.add_node("deploy", _wrap(deployer))
    builder.add_node("post_mortem", _wrap(post_mortem))
    builder.add_node("escalate", escalate)

    # Per-stage validators (same logic, distinct graph nodes)
    for name in (
        "validate_kb",
        "validate_analyzer",
        "validate_dev",
        "validate_test",
        "validate_review",
        "validate_deploy",
        "validate_pm",
        "validate_det",
        "validate_diag",
        "validate_remed",
        "validate_comms",
    ):
        builder.add_node(name, v)

    builder.add_edge(START, "triage")
    builder.add_edge("triage", "orchestrator")

    def route_lane(state: dict[str, Any]) -> str:
        s = AgentState.model_validate(state["payload"])
        return "incident" if s.lane == Lane.INCIDENT else "dev"

    builder.add_conditional_edges(
        "orchestrator",
        route_lane,
        {"incident": "detection", "dev": "knowledge"},
    )

    # ========== Dev lane gather ==========
    builder.add_edge("knowledge", "validate_kb")

    def route_kb(state: dict[str, Any]) -> str:
        s = AgentState.model_validate(state["payload"])
        return "analyzer" if s.last_validator_ok else "escalate"

    builder.add_conditional_edges("validate_kb", route_kb, {"analyzer": "analyzer", "escalate": "escalate"})

    builder.add_edge("analyzer", "validate_analyzer")

    def route_analyzer(state: dict[str, Any]) -> str:
        s = AgentState.model_validate(state["payload"])
        return "developer" if s.last_validator_ok else "escalate"

    builder.add_conditional_edges(
        "validate_analyzer",
        route_analyzer,
        {"developer": "developer", "escalate": "escalate"},
    )

    # ========== Incident lane prefix ==========
    builder.add_edge("detection", "validate_det")

    def route_det(state: dict[str, Any]) -> str:
        s = AgentState.model_validate(state["payload"])
        return "diagnostics" if s.last_validator_ok else "escalate"

    builder.add_conditional_edges(
        "validate_det",
        route_det,
        {"diagnostics": "diagnostics", "escalate": "escalate"},
    )

    builder.add_edge("diagnostics", "validate_diag")

    def route_diag(state: dict[str, Any]) -> str:
        s = AgentState.model_validate(state["payload"])
        cfg = ctx.config
        if not s.last_validator_ok:
            if s.counter_value("rca_iteration") >= cfg.max_rca_iterations:
                return "escalate"
            return "diagnostics"
        rca = s.artifacts.get("rca") or {}
        conf = float(rca.get("confidence_max") or 0)
        if conf < cfg.rca_confidence_threshold and s.counter_value("rca_iteration") < cfg.max_rca_iterations:
            return "diagnostics"
        return "remediation"

    builder.add_conditional_edges(
        "validate_diag",
        route_diag,
        {"diagnostics": "diagnostics", "remediation": "remediation", "escalate": "escalate"},
    )

    builder.add_edge("remediation", "validate_remed")

    def route_remed(state: dict[str, Any]) -> str:
        s = AgentState.model_validate(state["payload"])
        return "comms" if s.last_validator_ok else "escalate"

    builder.add_conditional_edges(
        "validate_remed",
        route_remed,
        {"comms": "comms", "escalate": "escalate"},
    )

    builder.add_edge("comms", "validate_comms")

    def route_comms(state: dict[str, Any]) -> str:
        s = AgentState.model_validate(state["payload"])
        if not s.last_validator_ok:
            return "escalate"
        return "deploy" if s.artifacts.get("skip_dev") else "developer"

    builder.add_conditional_edges(
        "validate_comms",
        route_comms,
        {"deploy": "deploy", "developer": "developer", "escalate": "escalate"},
    )

    # ========== Shared SDLC tail ==========
    builder.add_edge("developer", "validate_dev")

    def route_dev(state: dict[str, Any]) -> str:
        s = AgentState.model_validate(state["payload"])
        cfg = ctx.config
        if not s.last_validator_ok:
            if s.counter_value("developer_round") >= cfg.max_dev_test_loops:
                return "escalate"
            return "developer"
        return "test"

    builder.add_conditional_edges(
        "validate_dev",
        route_dev,
        {"developer": "developer", "test": "test", "escalate": "escalate"},
    )

    builder.add_edge("test", "validate_test")

    def route_test(state: dict[str, Any]) -> str:
        s = AgentState.model_validate(state["payload"])
        cfg = ctx.config
        if not s.last_validator_ok:
            return "test"
        tr = s.artifacts.get("test_result") or {}
        if tr.get("status") != "passed":
            if s.counter_value("developer_round") >= cfg.max_dev_test_loops:
                return "escalate"
            return "developer"
        return "reviewer"

    builder.add_conditional_edges(
        "validate_test",
        route_test,
        {"developer": "developer", "test": "test", "reviewer": "reviewer", "escalate": "escalate"},
    )

    builder.add_edge("reviewer", "validate_review")

    def route_review(state: dict[str, Any]) -> str:
        s = AgentState.model_validate(state["payload"])
        cfg = ctx.config
        if not s.last_validator_ok:
            return "reviewer"
        rr = s.artifacts.get("review_result") or {}
        dec = rr.get("decision")
        if dec == "blocked":
            return "escalate"
        if dec == "request_changes":
            if s.counter_value("review_round") >= cfg.max_review_loops:
                return "escalate"
            return "developer"
        if dec == "approve":
            return "deploy"
        return "escalate"

    builder.add_conditional_edges(
        "validate_review",
        route_review,
        {"developer": "developer", "reviewer": "reviewer", "deploy": "deploy", "escalate": "escalate"},
    )

    builder.add_edge("deploy", "validate_deploy")

    def route_deploy(state: dict[str, Any]) -> str:
        s = AgentState.model_validate(state["payload"])
        cfg = ctx.config
        if not s.last_validator_ok:
            if s.counter_value("deploy_attempt") >= cfg.max_deploy_attempts:
                return "escalate"
            return "deploy"
        dr = s.artifacts.get("deploy_result") or {}
        if dr.get("phase") == "rolled_back":
            if s.counter_value("remediation_round") >= cfg.max_deploy_attempts:
                return "escalate"
            return "remediation"
        return "post_mortem"

    builder.add_conditional_edges(
        "validate_deploy",
        route_deploy,
        {
            "deploy": "deploy",
            "remediation": "remediation",
            "post_mortem": "post_mortem",
            "escalate": "escalate",
        },
    )

    builder.add_edge("post_mortem", "validate_pm")

    def route_pm(state: dict[str, Any]) -> str:
        s = AgentState.model_validate(state["payload"])
        return "done" if s.last_validator_ok else "escalate"

    builder.add_conditional_edges("validate_pm", route_pm, {"done": END, "escalate": "escalate"})

    builder.add_edge("escalate", END)

    return builder.compile()


def run_demo(initial: AgentState, ctx: RuntimeContext) -> AgentState:
    graph = build_graph(ctx)
    # Default LangGraph recursion_limit (25) is too low for multi-loop SDLC + IR demos.
    final = graph.invoke(
        {"payload": initial.model_dump(mode="json")},
        config={"recursion_limit": 100},
    )
    return AgentState.model_validate(final["payload"])


def stream_demo_events(initial: AgentState, ctx: RuntimeContext) -> tuple[AgentState, list[dict[str, Any]]]:
    """Run graph and return ordered step events suitable for UI streaming."""
    graph = build_graph(ctx)
    events: list[dict[str, Any]] = []
    seen_history = 0
    final_state = initial

    for chunk in graph.stream(
        {"payload": initial.model_dump(mode="json")},
        config={"recursion_limit": 100},
        stream_mode="updates",
    ):
        if not isinstance(chunk, dict):
            continue
        for node_name, node_payload in chunk.items():
            if not isinstance(node_payload, dict) or "payload" not in node_payload:
                continue
            state = AgentState.model_validate(node_payload["payload"])
            final_state = state
            new_lines = state.history[seen_history:]
            if new_lines:
                for line in new_lines:
                    events.append(
                        {
                            "node": node_name,
                            "message": line,
                            "phase": state.phase,
                            "lane": state.lane.value if state.lane else None,
                            "validator_ok": state.last_validator_ok,
                        }
                    )
                seen_history = len(state.history)

    return final_state, events
