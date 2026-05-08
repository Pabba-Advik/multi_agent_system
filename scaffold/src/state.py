"""Typed graph state for LangGraph — validated via Pydantic at boundaries."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class TaskKind(str, Enum):
    FEATURE = "feature"
    BUG = "bug"
    INCIDENT = "incident"


class Severity(str, Enum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"


class TaskSpec(BaseModel):
    """Work item entering Triage."""

    id: str
    kind: TaskKind
    severity: Severity
    title: str
    description: str = ""
    source: str = "unknown"
    tenant_id: str = "default"


class Lane(str, Enum):
    DEV = "dev"
    INCIDENT = "incident"


class Verdict(str, Enum):
    PENDING = "pending"
    SUCCESS = "success"
    ESCALATED = "escalated"
    FAILED = "failed"


class AgentState(BaseModel):
    """
    Full state passed between agents. LangGraph stores this as a dict;
    use model_validate / model_dump at node boundaries.
    """

    task: TaskSpec
    lane: Lane | None = None
    phase: str = "init"

    artifacts: dict[str, Any] = Field(default_factory=dict)
    """Structured outputs: patch, test_result, rca, plan, deploy, comms, etc."""

    history: list[str] = Field(default_factory=list)
    retry_counts: dict[str, int] = Field(default_factory=dict)

    verdict: Verdict = Verdict.PENDING
    escalated: bool = False
    escalation_reason: str | None = None

    validation_errors: list[str] = Field(default_factory=list)
    last_producer: str | None = None
    last_validator_ok: bool = True

    # Demo / scenario flags (set by main.py)
    scenario: Literal["dev_feature", "p1_incident"] = "dev_feature"

    def bump(self, key: str) -> tuple["AgentState", int]:
        """Increment and return (new_state, n) — counters live under artifacts['_counters']."""
        c = dict(self.artifacts.get("_counters") or {})
        n = int(c.get(key, 0)) + 1
        c[key] = n
        out = self.model_copy(deep=True)
        out.artifacts = {**out.artifacts, "_counters": c}
        return out, n

    def counter_value(self, key: str) -> int:
        return int((self.artifacts.get("_counters") or {}).get(key, 0))

    def log(self, msg: str) -> None:
        self.history.append(msg)

    model_config = ConfigDict(extra="allow")


def merge_dict(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    """Shallow merge for artifact updates."""
    out = {**a, **b}
    return out
