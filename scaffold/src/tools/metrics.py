"""
Metrics backend stub (Prometheus / Datadog).

Real interface:
- query_range(metric_query, start, end)
- anomaly_detect(series)

Stub returns canned latency + error rate for demo RCA.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class MetricsClient:
    def query_service_health(self, service: str) -> dict[str, Any]:
        print(f"[Metrics stub] service_health service={service}")
        return {
            "service": service,
            "error_rate_5m": 0.041,
            "p99_latency_ms": 1820,
            "deploy_marker": "checkout-service v1.8.3 @ T-25m",
        }
