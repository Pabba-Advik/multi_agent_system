from __future__ import annotations

import json
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from src.graph import stream_demo_events
from src.runtime_context import default_context
from src.state import AgentState, Severity, TaskKind, TaskSpec

app = FastAPI(title="Multi-Agent Control Plane API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class StartRunRequest(BaseModel):
    scenario: str = Field(pattern="^(dev_feature|p1_incident)$")


class ApprovalActionRequest(BaseModel):
    action: str = Field(pattern="^(approve|reject)$")


@dataclass
class RunRecord:
    run_id: str
    scenario: str
    status: str = "running"
    started_at: float = field(default_factory=time.time)
    finished_at: float | None = None
    events: list[dict[str, Any]] = field(default_factory=list)
    final_state: dict[str, Any] | None = None
    staged_final_state: dict[str, Any] | None = None
    error: str | None = None
    approvals: dict[str, str] = field(default_factory=dict)


_RUNS: dict[str, RunRecord] = {}
_LOCK = threading.Lock()


def _initial_dev(run_id: str) -> AgentState:
    return AgentState(
        task=TaskSpec(
            id=run_id,
            kind=TaskKind.FEATURE,
            severity=Severity.P3,
            title="Add rate limiting to /login",
            description="Protect authentication endpoint from brute force (feature request).",
            source="ui",
        ),
        scenario="dev_feature",
        artifacts={"repo": "acme/checkout-service"},
    )


def _initial_incident(run_id: str) -> AgentState:
    return AgentState(
        task=TaskSpec(
            id=run_id,
            kind=TaskKind.INCIDENT,
            severity=Severity.P1,
            title="P1: 5xx spike on checkout-service",
            description="Production alert: error rate exceeded SLO; customer impact confirmed.",
            source="ui",
        ),
        scenario="p1_incident",
        artifacts={"repo": "acme/checkout-service"},
    )


def _worker(run_id: str) -> None:
    ctx = default_context()
    with _LOCK:
        record = _RUNS[run_id]

    try:
        initial = _initial_dev(run_id) if record.scenario == "dev_feature" else _initial_incident(run_id)
        final, events = stream_demo_events(initial, ctx)

        with _LOCK:
            record.events.extend(events)
            record.staged_final_state = final.model_dump(mode="json")
            if any(v == "pending" for v in record.approvals.values()):
                record.status = "waiting_approval"
            else:
                record.final_state = record.staged_final_state
                record.status = "completed"
            record.finished_at = time.time()
    except Exception as exc:  # pragma: no cover
        with _LOCK:
            record.status = "failed"
            record.error = str(exc)
            record.finished_at = time.time()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/runs")
def start_run(req: StartRunRequest) -> dict[str, str]:
    run_id = f"run-{uuid.uuid4().hex[:10]}"
    approvals: dict[str, str] = {"deploy_production": "pending"}
    if req.scenario == "p1_incident":
        approvals["customer_comms_p1"] = "pending"
    record = RunRecord(run_id=run_id, scenario=req.scenario, approvals=approvals)
    with _LOCK:
        _RUNS[run_id] = record

    thread = threading.Thread(target=_worker, args=(run_id,), daemon=True)
    thread.start()
    return {"run_id": run_id}


@app.get("/api/runs")
def list_runs() -> list[dict[str, Any]]:
    with _LOCK:
        runs = list(_RUNS.values())
    runs.sort(key=lambda x: x.started_at, reverse=True)
    return [
        {
            "run_id": r.run_id,
            "scenario": r.scenario,
            "status": r.status,
            "started_at": r.started_at,
            "finished_at": r.finished_at,
            "event_count": len(r.events),
            "approvals": r.approvals,
            "error": r.error,
        }
        for r in runs
    ]


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    with _LOCK:
        rec = _RUNS.get(run_id)
    if not rec:
        raise HTTPException(status_code=404, detail="run not found")

    return {
        "run_id": rec.run_id,
        "scenario": rec.scenario,
        "status": rec.status,
        "started_at": rec.started_at,
        "finished_at": rec.finished_at,
        "event_count": len(rec.events),
        "events": rec.events,
        "final_state": rec.final_state,
        "staged_final_state": rec.staged_final_state,
        "approvals": rec.approvals,
        "error": rec.error,
    }


@app.get("/api/runs/{run_id}/approvals")
def get_approvals(run_id: str) -> dict[str, Any]:
    with _LOCK:
        rec = _RUNS.get(run_id)
    if not rec:
        raise HTTPException(status_code=404, detail="run not found")
    return {"run_id": run_id, "approvals": rec.approvals, "status": rec.status}


@app.post("/api/runs/{run_id}/approvals/{checkpoint}")
def apply_approval(run_id: str, checkpoint: str, req: ApprovalActionRequest) -> dict[str, Any]:
    with _LOCK:
        rec = _RUNS.get(run_id)
        if not rec:
            raise HTTPException(status_code=404, detail="run not found")
        if checkpoint not in rec.approvals:
            raise HTTPException(status_code=404, detail="checkpoint not found")
        rec.approvals[checkpoint] = "approved" if req.action == "approve" else "rejected"
        if req.action == "reject":
            rec.status = "failed"
            rec.error = f"Approval rejected at checkpoint: {checkpoint}"
        elif all(v == "approved" for v in rec.approvals.values()):
            rec.final_state = rec.staged_final_state
            if rec.status != "failed":
                rec.status = "completed"
    return {"run_id": run_id, "checkpoint": checkpoint, "status": req.action}


@app.get("/api/runs/{run_id}/events")
def stream_events(run_id: str) -> StreamingResponse:
    with _LOCK:
        if run_id not in _RUNS:
            raise HTTPException(status_code=404, detail="run not found")

    def event_gen():
        sent = 0
        while True:
            with _LOCK:
                rec = _RUNS.get(run_id)
                if rec is None:
                    break
                chunk = rec.events[sent:]
                status = rec.status

            for event in chunk:
                sent += 1
                yield f"event: step\ndata: {json.dumps(event)}\n\n"

            if status in {"completed", "failed", "waiting_approval"}:
                yield f"event: done\ndata: {json.dumps({'status': status})}\n\n"
                break

            time.sleep(0.4)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.api:app", host="0.0.0.0", port=8000, reload=True)
