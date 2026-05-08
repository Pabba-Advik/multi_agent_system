"""
PagerDuty / Opsgenie stub.

Real interface:
- PD REST v2: incidents, notes, escalations
    create_incident(title, service_id, urgency, dedupe_key)
    add_note(incident_id, body)

Stub returns synthetic incident IDs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class PagerDutyClient:
    def open_incident(
        self,
        *,
        title: str,
        severity: str,
        dedupe_key: str,
        body: str,
    ) -> dict[str, Any]:
        print(f"[PagerDuty stub] open_incident dedupe_key={dedupe_key} title={title!r}")
        return {
            "incident_id": "INC-STUB-1001",
            "html_url": "https://pagerduty.example/incidents/INC-STUB-1001",
            "severity": severity,
            "title": title,
            "body": body,
        }

    def add_timeline_note(self, incident_id: str, note: str) -> dict[str, Any]:
        print(f"[PagerDuty stub] note incident={incident_id}")
        return {"incident_id": incident_id, "note": note}
