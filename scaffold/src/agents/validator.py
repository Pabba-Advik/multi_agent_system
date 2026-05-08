from __future__ import annotations

import re

from src.runtime_context import RuntimeContext
from src.state import AgentState


class ValidatorAgent:
    """Cross-cutting guardrails on artifacts produced by last_producer."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self.ctx = ctx

    def run(self, state: AgentState) -> AgentState:
        validated_target = state.last_producer or ""
        out = state.model_copy(deep=True)
        out.phase = "validated"
        out.last_producer = "validator"
        out.artifacts = {**out.artifacts, "last_validated": validated_target}
        errors: list[str] = []
        producer = validated_target

        if producer == "knowledge":
            if not state.artifacts.get("kb_hits"):
                errors.append("kb_empty")

        if producer == "code_analyzer":
            if not state.artifacts.get("analyzer_report"):
                errors.append("analyzer_missing")

        if producer == "detection":
            if "incident_record" not in state.artifacts:
                errors.append("missing_incident_record")

        if producer == "diagnostics":
            if "rca" not in state.artifacts:
                errors.append("missing_rca")

        if producer == "communications":
            if "comms_result" not in state.artifacts:
                errors.append("missing_comms")

        if producer == "developer":
            patch = state.artifacts.get("patch") or ""
            if re.search(r"(?i)BEGIN\\s+PRIVATE\\s+KEY", patch):
                errors.append("blocked_secret_pattern")
            if len(patch) < 20:
                errors.append("patch_too_small")

        if producer == "test":
            tr = state.artifacts.get("test_result") or {}
            if "status" not in tr:
                errors.append("test_result_malformed")

        if producer == "reviewer":
            rr = state.artifacts.get("review_result") or {}
            if "decision" not in rr:
                errors.append("review_malformed")

        if producer == "remediation":
            if "remediation_plan" not in state.artifacts:
                errors.append("remediation_missing_plan")

        if producer == "deployer":
            dr = state.artifacts.get("deploy_result") or {}
            if "phase" not in dr:
                errors.append("deploy_malformed")

        if producer == "post_mortem":
            pm = state.artifacts.get("post_mortem") or {}
            if not pm.get("timeline"):
                errors.append("postmortem_missing_timeline")

        strict = self.ctx.config.validator_strict
        if not strict and producer in {"detection", "diagnostics", "communications"}:
            errors = []

        out.validation_errors = errors
        out.last_validator_ok = len(errors) == 0
        if errors:
            out.log(f"Validator: FAIL on {producer} -> {errors}")
        else:
            out.log(f"Validator: PASS (producer={producer})")
        return out
