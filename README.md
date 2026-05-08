---
name: multi-agent sdlc incident system
overview: Design a unified multi-agent AI system that handles both software development tasks and incident response, deliver it as a Markdown design document with Mermaid flowcharts, plus a runnable Python reference scaffold built on LangGraph with typed state, agent stubs, tool adapters, and feedback loops.
todos:
  - id: design_doc
    content: Write multi_agent_design.md with architecture overview, full Mermaid flowchart, and per-agent spec blocks (role, I/O, decision logic, failure modes)
    status: completed
  - id: scaffold_setup
    content: "Create scaffold/ project: requirements.txt, README.md, config.py, and typed AgentState in src/state.py"
    status: completed
  - id: tool_stubs
    content: Implement tool stub adapters in src/tools/ (github, ci, pagerduty, slack, metrics, k8s, vector_kb) with documented real-interface contracts
    status: completed
  - id: agents
    content: Implement all 14 agents in src/agents/ as classes with run(state)->state, including bounded retry loops and validator hook
    status: completed
  - id: graph_wiring
    content: "Wire LangGraph StateGraph in src/graph.py: nodes, conditional edges for dev vs incident lanes, feedback loops, validator-after-producer pattern"
    status: completed
  - id: demo_runner
    content: Build src/main.py with two end-to-end mocked demos (feature request + P1 incident) and verify both runs traverse expected loops
    status: completed
isProject: false
---

# Multi-Agent AI System for Software Development and Incident Response

## 1. Deliverables

- `[multi_agent_design.md](multi_agent_design.md)` — full design document (architecture, agents, flows, failure handling, scaling).
- `[scaffold/](scaffold/)` — runnable Python reference implementation using LangGraph + Pydantic.
  - `[scaffold/README.md](scaffold/README.md)` — how to run the demo.
  - `[scaffold/requirements.txt](scaffold/requirements.txt)` — pinned deps (`langgraph`, `langchain-core`, `pydantic`, `python-dotenv`).
  - `[scaffold/src/state.py](scaffold/src/state.py)` — typed `AgentState` (task, artifacts, history, retries, verdict).
  - `[scaffold/src/config.py](scaffold/src/config.py)` — model routing, retry limits, feature flags.
  - `[scaffold/src/agents/](scaffold/src/agents/)` — one module per agent (each exposes `run(state) -> state`).
  - `[scaffold/src/tools/](scaffold/src/tools/)` — stub adapters: `github`, `ci`, `pagerduty`, `slack`, `metrics`, `k8s`, `vector_kb`.
  - `[scaffold/src/graph.py](scaffold/src/graph.py)` — LangGraph wiring with conditional edges and feedback loops.
  - `[scaffold/src/main.py](scaffold/src/main.py)` — demo runner with two mocked inputs (a feature request and a P1 alert).

## 2. System Architecture (high-level)

A single **Orchestrator** routes any incoming work item — feature request, bug, or production alert — to the right specialist agents. Shared agents (Knowledge, Code Analyzer, Test, Reviewer, Deployer, Validator) serve both domains so we avoid duplication.

```mermaid
flowchart TB
    subgraph Inputs
        UReq[User / Product Request]
        Bug[Bug Report]
        Alert[Monitoring Alert / PagerDuty]
    end

    UReq --> Triage
    Bug --> Triage
    Alert --> Triage

    Triage[Triage Agent<br/>classify + prioritize] --> Orchestrator

    Orchestrator{Orchestrator / Planner<br/>builds task DAG}

    Orchestrator -->|dev path| DevLane
    Orchestrator -->|incident path| IRLane

    subgraph DevLane [Software Development Lane]
        Knowledge1[Knowledge / RAG]
        Analyzer1[Code Analyzer]
        Dev[Developer Agent]
        Test[Test Agent]
        Review[Reviewer / Critic]
        Knowledge1 --> Dev
        Analyzer1 --> Dev
        Dev --> Test
        Test -->|fail| Dev
        Test -->|pass| Review
        Review -->|changes| Dev
        Review -->|approve| Deploy
    end

    subgraph IRLane [Incident Response Lane]
        Detect[Detection / Monitor]
        Diag[Diagnostics / RCA]
        Knowledge2[Knowledge / RAG<br/>runbooks + post-mortems]
        Analyzer2[Code Analyzer<br/>recent diffs + hotspots]
        Remed[Remediation Planner]
        Comms[Comms Agent]
        Detect --> Diag
        Knowledge2 --> Diag
        Analyzer2 --> Diag
        Diag -->|low confidence| Diag
        Diag --> Remed
        Remed -->|hotfix needed| Dev
        Remed -->|ops action| Deploy
        Remed --> Comms
    end

    Deploy[Deployer / SRE Agent<br/>canary + rollback]
    Validator[[Validator / Guardrails<br/>cross-cutting]]
    PostMortem[Post-Mortem / Learning Agent]
    KB[(Knowledge Base<br/>vector + structured)]

    Deploy -->|canary fail| Remed
    Deploy -->|success| PostMortem
    Review --> Validator
    Remed --> Validator
    Deploy --> Validator
    PostMortem --> KB
    KB -.feeds.-> Knowledge1
    KB -.feeds.-> Knowledge2

    Validator -.policy violation.-> Orchestrator
    Orchestrator -.escalate.-> Human[Human-in-the-loop]
```

## 3. Agents — role, I/O, decision logic

Each agent in the doc gets a uniform spec block:
- **Role / Responsibility**
- **Inputs** (typed)
- **Outputs** (typed)
- **Decision logic** (when to loop, when to escalate, exit conditions)
- **Tools** used
- **Failure modes** and retry policy

Agents covered:
1. **Triage Agent** — classifies item (`feature | bug | incident`), assigns severity (P1–P4); decides dev-lane vs incident-lane.
2. **Orchestrator / Planner** — produces a task DAG, picks agents, sets token/time budget; supervises retries.
3. **Knowledge / RAG Agent** — retrieves code, docs, runbooks, prior post-mortems from vector + structured KB.
4. **Code Analyzer Agent** — static analysis, dependency graph, recent-change hotspots; shared by dev and incident.
5. **Developer Agent** — writes patches/PRs; self-reflection loop before handoff.
6. **Test Agent** — generates + runs unit/integration tests; reports pass/fail with diffs.
7. **Reviewer / Critic Agent** — quality gate (style, security, perf, correctness); approve / request changes.
8. **Detection / Monitor Agent** — ingests alerts, dedups, enriches with metrics/logs, opens incident.
9. **Diagnostics / RCA Agent** — hypothesis-generate-and-verify loop; exits when confidence ≥ threshold or max iterations.
10. **Remediation Planner Agent** — picks rollback / hotfix / scale / restart; routes hotfix to Developer.
11. **Communications Agent** — posts status to Slack/statuspage; stakeholder updates on state changes.
12. **Deployer / SRE Agent** — canary deploy, watches SLOs, auto-rollback on regression.
13. **Validator / Guardrail Agent** (cross-cutting) — schema, policy, secret-scan, blast-radius checks on every artifact.
14. **Post-Mortem / Learning Agent** — writes timeline, files action items, updates KB and alert rules.

## 4. Routing, validation, and feedback loops

- **Routing**: Triage → Orchestrator → conditional edges based on `task.kind` and `task.severity`.
- **Validation**: every state transition passes through the **Validator** node (LangGraph hook). Failures push the task back to the previous producer with a structured error.
- **Feedback loops** (with bounded retries `N`, configurable per loop):
  - Dev → Test → Dev (test failures)
  - Dev/Test → Review → Dev (review changes)
  - Diagnostics self-loop (hypothesis refinement)
  - Deploy → Remediation (canary regression)
  - Post-Mortem → KB → future Knowledge retrievals (closing the learning loop)

## 5. Failure handling

- Per-agent **retry with exponential backoff** + **circuit breaker** (after `max_retries`, escalate to Human-in-the-loop).
- **Dead-letter queue** for tasks the Orchestrator cannot route.
- **Model fallback** — cheap model first, escalate to a stronger model on low-confidence output.
- **Idempotency keys** on all external tool calls (deploys, comms) to make retries safe.
- **Human checkpoints** required for: production deploy, rollback of stateful service, customer comms on P1.

## 6. Optimization

- **Caching**: retrieval results, AST analyses, test outcomes keyed by content hash.
- **Parallel fan-out**: Knowledge + Code Analyzer run in parallel before Developer/Diagnostics.
- **Model routing**: small/fast model for Triage and Validator, larger model for Developer/RCA.
- **Token budgets** per task, enforced by Orchestrator; long-context summaries when budget approached.
- **Batching** of similar low-priority tasks (e.g. dependency bumps).

## 7. Scalability

- Stateless agents behind a **queue** (Redis Streams or Kafka); horizontal autoscaling per agent type.
- **Durable state** in Postgres (run history) + vector DB (KB) so any worker can resume a run.
- **Observability**: OpenTelemetry traces, per-agent metrics, LangSmith-style run inspection.
- **Multi-tenant** isolation via tenant-scoped state keys and per-tenant rate limits.
- **Config-driven** agent registry so new agents/tools can be added without graph rewrites.

## 8. Reference scaffold (Python / LangGraph)

- `AgentState` is a Pydantic model holding: `task`, `artifacts` (code, tests, RCA, plan), `history`, `retry_counts`, `verdict`, `escalated`.
- Each agent is `class Agent: def run(self, state: AgentState) -> AgentState`.
- `graph.py` builds a `StateGraph`:
  - Nodes: every agent above.
  - Conditional edges implement Section 4 routing.
  - A `validator` node is wired after every producer.
- `main.py` runs two demo flows end-to-end with mocked tools:
  1. "Add rate limiting to /login" — exercises dev lane + review/test loops.
  2. "P1: 5xx spike on checkout-service" — exercises detection, RCA, hotfix routing back into dev lane, canary rollback path.

Tool adapters are stubs that print + return canned responses so the scaffold runs without real GitHub/PagerDuty/etc. credentials; each stub documents the real interface to swap in.
