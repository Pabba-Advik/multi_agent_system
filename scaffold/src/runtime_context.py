"""Shared dependencies for agents (config + tool stubs)."""

from __future__ import annotations

from dataclasses import dataclass

from src.config import Config
from src.tools import CIClient, GitHubClient, K8sClient, MetricsClient, PagerDutyClient, SlackClient, VectorKBClient


@dataclass
class RuntimeContext:
    config: Config
    github: GitHubClient
    ci: CIClient
    pagerduty: PagerDutyClient
    slack: SlackClient
    metrics: MetricsClient
    k8s: K8sClient
    kb: VectorKBClient


def default_context(config: Config | None = None) -> RuntimeContext:
    cfg = config or Config.from_env()
    return RuntimeContext(
        config=cfg,
        github=GitHubClient(),
        ci=CIClient(),
        pagerduty=PagerDutyClient(),
        slack=SlackClient(),
        metrics=MetricsClient(),
        k8s=K8sClient(),
        kb=VectorKBClient(),
    )
