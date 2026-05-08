"""Runtime configuration for the reference scaffold."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _bool_env(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Config:
    """Bounded retries and policy switches — tune for demos or stress tests."""

    max_dev_test_loops: int = 3
    max_review_loops: int = 3
    max_rca_iterations: int = 4
    max_deploy_attempts: int = 3
    validator_strict: bool = True
    # Confidence threshold for RCA exit (0–1), demo uses deterministic stub
    rca_confidence_threshold: float = 0.85

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            max_dev_test_loops=_int_env("MAX_DEV_TEST_LOOPS", 3),
            max_review_loops=_int_env("MAX_REVIEW_LOOPS", 3),
            max_rca_iterations=_int_env("MAX_RCA_ITERATIONS", 4),
            max_deploy_attempts=_int_env("MAX_DEPLOY_ATTEMPTS", 3),
            validator_strict=_bool_env("VALIDATOR_STRICT", True),
            rca_confidence_threshold=float(os.getenv("RCA_CONFIDENCE_THRESHOLD", "0.85")),
        )


DEFAULT_CONFIG = Config.from_env()
