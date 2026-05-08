"""
Vector + structured KB stub.

Real interface:
- embeddings + hybrid search (e.g. Pinecone, Weaviate, pgvector)
    search(query, filters, top_k) -> [{ text, source_uri, score }]

Stub returns canned passages for rate-limit runbook + login handler path.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class VectorKBClient:
    collection: str = "engineering_kb"

    def search(self, *, query: str, top_k: int = 3, tenant_id: str = "default") -> list[dict[str, Any]]:
        print(f"[VectorKB stub] search tenant={tenant_id} top_k={top_k} query={query[:80]!r}...")
        return [
            {
                "text": "Runbook: Enable token-bucket rate limiting on /login via middleware.",
                "source_uri": "kb://runbooks/auth-rate-limit",
                "score": 0.92,
            },
            {
                "text": "Code reference: handlers/login.go implements LoginPOST without throttle.",
                "source_uri": "git://repo/handlers/login.go",
                "score": 0.88,
            },
            {
                "text": "Post-mortem 2024-11: checkout 5xx spike traced to upstream timeout — check retries.",
                "source_uri": "kb://postmortems/2024-11-checkout",
                "score": 0.71,
            },
        ][:top_k]
