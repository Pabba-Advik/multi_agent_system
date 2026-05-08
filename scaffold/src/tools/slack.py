"""
Slack / Teams stub.

Real interface:
- chat.postMessage with blocks
- Required: bot token, channel ID

Methods:
    post_message(channel, text, idempotency_key) -> { ts, permalink }
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class SlackClient:
    workspace: str = "stub-workspace"

    def post_message(self, *, channel: str, text: str, idempotency_key: str) -> dict[str, Any]:
        print(f"[Slack stub] post channel={channel} key={idempotency_key}\n  {text[:200]}...")
        return {
            "channel": channel,
            "ts": "1710000000.000100",
            "permalink": f"https://{self.workspace}.slack.com/archives/C012345/p1710000000000100",
            "text": text,
        }
