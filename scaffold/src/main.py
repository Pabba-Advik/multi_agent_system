"""Run two end-to-end demos: SDLC feature + P1 incident (stub tools)."""

from __future__ import annotations

from src.graph import run_demo
from src.runtime_context import default_context
from src.state import AgentState, Severity, TaskKind, TaskSpec, Verdict


def _initial_dev() -> AgentState:
    return AgentState(
        task=TaskSpec(
            id="demo-dev-001",
            kind=TaskKind.FEATURE,
            severity=Severity.P3,
            title="Add rate limiting to /login",
            description="Protect authentication endpoint from brute force (feature request).",
            source="jira",
        ),
        scenario="dev_feature",
        artifacts={"repo": "acme/checkout-service"},
    )


def _initial_incident() -> AgentState:
    return AgentState(
        task=TaskSpec(
            id="demo-inc-002",
            kind=TaskKind.INCIDENT,
            severity=Severity.P1,
            title="P1: 5xx spike on checkout-service",
            description="Production alert: error rate exceeded SLO; customer impact confirmed.",
            source="pagerduty",
        ),
        scenario="p1_incident",
        artifacts={"repo": "acme/checkout-service"},
    )


def _print_run(title: str, final: AgentState) -> None:
    print("\n" + "=" * 72)
    print(title)
    print("=" * 72)
    print(f"verdict={final.verdict.value} escalated={final.escalated} lane={final.lane}")
    print("--- history ---")
    for line in final.history:
        print(f"  {line}")
    print("--- key artifacts ---")
    print(f"  deploy_result: {final.artifacts.get('deploy_result')}")
    print(f"  test_result: {final.artifacts.get('test_result')}")
    print(f"  review_result: {final.artifacts.get('review_result')}")
    print(f"  rca: {final.artifacts.get('rca')}")
    print()


def main() -> None:
    ctx = default_context()

    dev_final = run_demo(_initial_dev(), ctx)
    _print_run("DEMO 1 — Software development (feature)", dev_final)

    inc_final = run_demo(_initial_incident(), ctx)
    _print_run("DEMO 2 — Incident response (P1)", inc_final)

    # Sanity assertions for bounded loops / outcomes
    dev_hist = "\n".join(dev_final.history)
    assert dev_final.verdict == Verdict.SUCCESS
    assert "Test: status=failed" in dev_hist and "Test: status=passed" in dev_hist
    assert dev_hist.count("Reviewer: decision=request_changes") >= 1
    assert dev_hist.count("Reviewer: decision=approve") >= 1

    inc_hist = "\n".join(inc_final.history)
    assert inc_final.verdict == Verdict.SUCCESS
    assert "Diagnostics: iteration=" in inc_hist
    assert inc_hist.count("Diagnostics: iteration=") >= 2  # RCA refinement loop
    assert any("phase=rolled_back" in x for x in inc_final.history)
    assert any("phase=rolled_forward" in x for x in inc_final.history)

    print("All demo assertions passed.")


if __name__ == "__main__":
    main()
