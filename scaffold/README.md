# Multi-Agent SDLC + Incident Response — Reference Scaffold

Runnable **LangGraph** demo with stub tools (no real GitHub/PagerDuty credentials). Mirrors the architecture in [`../multi_agent_design.md`](../multi_agent_design.md).

## Setup

```bash
cd scaffold
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Unix:
# source .venv/bin/activate

pip install -r requirements.txt
python -m src.main
```

## Backend API (for UI)

```bash
cd scaffold
python -m src.api
```

API base: `http://localhost:8000/api`

- `POST /runs` with `{"scenario":"dev_feature"|"p1_incident"}`
- `GET /runs` list history
- `GET /runs/{run_id}` full details + final artifacts
- `GET /runs/{run_id}/events` SSE stream for live steps
- `GET /runs/{run_id}/approvals` approval checkpoint states
- `POST /runs/{run_id}/approvals/{checkpoint}` with `{"action":"approve"|"reject"}`

Runs move to `waiting_approval` after execution until all checkpoints are approved.

## What it runs

1. **Dev scenario**: Feature request → gather context → developer ↔ test ↔ review loops (bounded) → deploy → post-mortem stub → KB update.
2. **Incident scenario**: P1 alert → detection → diagnostics loop → remediation (hotfix path) → developer subset → deploy with canary retry → comms → post-mortem.

## Graph execution

`src.graph.run_demo` sets LangGraph `recursion_limit=100` so multi-loop dev + incident paths complete (the default 25 is too low).

## Configuration

Optional `.env` (see `src/config.py`):

- `MAX_DEV_TEST_LOOPS`, `MAX_REVIEW_LOOPS`, `MAX_RCA_ITERATIONS`, `MAX_DEPLOY_ATTEMPTS`
- `VALIDATOR_STRICT` (`true`/`false`)

## Replacing stubs

Each module under `src/tools/` documents the **real interface** (methods and expected shapes) to swap in HTTP/SDK clients.

## Layout

- `src/state.py` — `AgentState` (Pydantic)
- `src/graph.py` — LangGraph `StateGraph`
- `src/agents/` — one agent class per file
- `src/tools/` — stub adapters
