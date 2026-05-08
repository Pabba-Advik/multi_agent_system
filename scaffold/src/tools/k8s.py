"""
Kubernetes stub.

Real interface:
- kubectl / Kubernetes API client
    rollout_restart(deployment, namespace)
    rollout_status(...)
    scale(deployment, replicas)

Stub prints actions and returns success JSON.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class K8sClient:
    cluster: str = "stub-prod"

    def rollout_canary(self, *, deployment: str, namespace: str, tag: str, attempt: int) -> dict[str, Any]:
        print(f"[K8s stub] canary deployment={deployment} ns={namespace} tag={tag} attempt={attempt}")
        # Demo: first attempt fails health checks
        ok = attempt >= 2
        return {
            "deployment": deployment,
            "namespace": namespace,
            "phase": "rolled_forward" if ok else "rolled_back",
            "attempt": attempt,
            "tag": tag,
        }
