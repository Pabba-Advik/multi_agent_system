"""Stub tool adapters — swap with real SDK/HTTP clients."""

from .ci import CIClient
from .github import GitHubClient
from .k8s import K8sClient
from .metrics import MetricsClient
from .pagerduty import PagerDutyClient
from .slack import SlackClient
from .vector_kb import VectorKBClient

__all__ = [
    "CIClient",
    "GitHubClient",
    "K8sClient",
    "MetricsClient",
    "PagerDutyClient",
    "SlackClient",
    "VectorKBClient",
]
