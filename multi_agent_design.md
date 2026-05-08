# Multi-Agent AI System for Software Development and Incident Response

This document specifies a **unified** multi-agent architecture where one orchestrator routes work across shared specialist agents for both normal software delivery and production incident response.

---

## 1. Goals and principles

| Principle | Description |
|-----------|-------------|
| **Single entry** | All work items (feature, bug, alert) enter through Triage + Orchestrator. |
| **Shared specialists** | Knowledge, Code Analyzer, Developer, Test, Reviewer, Deployer, Validator serve both lanes. |
| **Bounded feedback** | Every loop has `max_retries` and escalation to human-in-the-loop. |
| **Validate outputs** | Guardrails run on artifacts before irreversible actions (merge, deploy, customer comms). |
| **Durable + observable** | Runs are logged; tools use idempotency keys; traces tie steps to business outcomes. |

---

## 2. End-to-end architecture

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

---

## 3. Control flow (routing, validation, refinement)

```mermaid
flowchart LR
    START([Start]) --> Triage
    Triage --> Plan[Orchestrator]
    Plan -->|kind in feature, bug| GatherDev[Gather context<br/>Knowledge + Analyzer]
    Plan -->|kind incident| Detect[Detection]

    GatherDev --> DevWork[Developer]
    DevWork --> V1[Validator]
    V1 -->|fail| DevWork
    V1 --> Test[Test]
    Test --> V2[Validator]
    V2 -->|fail| Test
    V2 -->|tests fail| DevWork
    V2 --> Review[Reviewer]
    Review --> V3[Validator]
    V3 -->|fail| Review
    V3 -->|request changes| DevWork
    V3 --> Deploy[Deployer]

    Detect --> Diag[Diagnostics]
    Diag -->|confidence low| Diag
    Diag --> Remed[Remediation]
    Remed --> Comms[Communications]
    Remed -->|hotfix| DevWork
    Remed -->|ops only| Deploy

    Deploy --> V4[Validator]
    V4 -->|fail| Remed
    V4 -->|canary bad| Remed
    V4 --> Learn[Post-Mortem]
    Learn --> END_NODE([Done / Escalated])
```

**Routing rules (Orchestrator)**

| Condition | Route |
|-----------|--------|
| `kind == incident` OR severity P1–P2 from alert | Incident lane (Detection → …) |
| `kind in {feature, bug}` AND not active prod incident | Development lane |
| Validator reports policy violation ≥ N times | Re-plan or escalate human |
| Human checkpoint flags (deploy to prod, customer-visible P1 comms) | Pause until approval token present |

**Validation**

- Runs after each **producer** node (Developer, Test output packaging, Review decision, Remediation plan, Deploy artifact).
- Checks: schema validity, secret patterns, allowed blast radius, required citations for prod changes, roll-forward/rollback plan presence.

**Feedback loops (bounded)**

| Loop | Max retries (typical) | Backoff |
|------|----------------------|---------|
| Dev ↔ Test | `config.max_dev_test_loops` | Linear |
| Dev ↔ Review | `config.max_review_loops` | Linear |
| Diagnostics self-loop | `config.max_rca_iterations` | Cap by token budget |
| Deploy ↔ Remediation (canary) | `config.max_deploy_attempts` | Exponential |

---

## 4. Agent specifications

### 4.1 Triage Agent

| Field | Detail |
|-------|--------|
| **Role** | Classify work item; assign severity; attach SLA metadata. |
| **Inputs** | Raw ticket text, source channel, optional trace IDs, tenant ID. |
| **Outputs** | `TaskSpec`: `kind` ∈ {feature, bug, incident}, `severity` P1–P4, `title`, `constraints`. |
| **Decision logic** | If keywords + alert correlation indicate customer impact → incident + P1/P2; else map to feature/bug by template. |
| **Tools** | Ticketing API, on-call calendar (optional), lightweight classifier model. |
| **Failures** | Ambiguous input → default to bug + low severity + flag `needs_clarification`; retry LLM once with structured JSON schema. |

### 4.2 Orchestrator / Planner Agent

| Field | Detail |
|-------|--------|
| **Role** | Build DAG, budgets, checkpoints; supervise retries and escalation. |
| **Inputs** | `TaskSpec`, org policies, available tools, run history. |
| **Outputs** | `Plan`: ordered steps, parallel groups, token/time budgets, human gates. |
| **Decision logic** | Choose lane; inject Validator gates; cap parallelism by cost policy. |
| **Tools** | Policy store, cost estimator, workflow engine. |
| **Failures** | Unroutable task → dead-letter queue + alert; partial plan → degrade to single-lane linear graph. |

### 4.3 Knowledge / RAG Agent

| Field | Detail |
|-------|--------|
| **Role** | Retrieve code, docs, runbooks, prior incidents from vector + structured KB. |
| **Inputs** | Query string, repo refs, time window, access scope. |
| **Outputs** | Ranked passages + citations + cached retrieval keys. |
| **Decision logic** | Expand query if recall low; stop when MMR diversity threshold met or budget hit. |
| **Tools** | Vector DB, source control search, wiki/confluence, incident DB. |
| **Failures** | Empty retrieval → broaden window once; still empty → flag `no_kb_match` to downstream. |

### 4.4 Code Analyzer Agent

| Field | Detail |
|-------|--------|
| **Role** | Static analysis, dependency graph, change hotspots, recent diffs. |
| **Inputs** | Repo snapshot or API, target paths, commit range. |
| **Outputs** | Issues list, call graph slice, risk score. |
| **Decision logic** | Prioritize files touched in last N commits for incidents. |
| **Tools** | Linter API, SCIP/LSIF, git history, code search. |
| **Failures** | Tool timeout → partial analysis + explicit `incomplete` flag. |

### 4.5 Developer Agent

| Field | Detail |
|-------|--------|
| **Role** | Produce patches/PRs from spec + context. |
| **Inputs** | Spec, KB snippets, analyzer notes, failing test logs. |
| **Outputs** | Patch diff, PR URL (or bundle), rationale. |
| **Decision logic** | Self-check against acceptance criteria before handoff; if tests provided, align patch to failures. |
| **Tools** | GitHub/GitLab, sandbox CI, LLM code editor. |
| **Failures** | Merge conflict → rebase instruction to orchestrator; repeated failure → escalate. |

### 4.6 Test Agent

| Field | Detail |
|-------|--------|
| **Role** | Generate/run tests; report failures with minimal repro. |
| **Inputs** | Patch, test framework hints, target coverage policy. |
| **Outputs** | `pass | fail`, logs, suggested fixes. |
| **Decision logic** | On fail, shrink repro; cap flaky retries. |
| **Tools** | CI runner, container sandbox, test DB seed. |
| **Failures** | Infra failure vs test failure classification; only loop on genuine test failure. |

### 4.7 Reviewer / Critic Agent

| Field | Detail |
|-------|--------|
| **Role** | Quality gate: correctness, security, performance, style. |
| **Inputs** | Diff, test results, threat model hints. |
| **Outputs** | `approve | request_changes` + checklist. |
| **Decision logic** | Request changes if any blocking finding; else approve. |
| **Tools** | SAST dependency, policy rules, second LLM critic (optional). |
| **Failures** | Non-deterministic critic → quorum or rule-only mode. |

### 4.8 Detection / Monitor Agent

| Field | Detail |
|-------|--------|
| **Role** | Ingest alerts; dedupe; correlate; open incident record. |
| **Inputs** | Alert payload, metric queries, trace IDs. |
| **Outputs** | Normalized incident context, dedupe key, severity suggestion. |
| **Decision logic** | Same root symptom within window → attach to existing incident. |
| **Tools** | PagerDuty/Opsgenie, Prometheus/Datadog, log index. |
| **Failures** | Missing data → partial enrichment + schedule backfill. |

### 4.9 Diagnostics / RCA Agent

| Field | Detail |
|-------|--------|
| **Role** | Hypothesize causes; verify with data; narrow to likely root cause. |
| **Inputs** | Metrics, logs, traces, recent deploys, KB runbooks. |
| **Outputs** | Hypothesis ranked list, confidence score, evidence pointers. |
| **Decision logic** | Iterate until `confidence ≥ threshold` OR max iterations; prefer hypotheses matching recent change. |
| **Tools** | Query APIs, distributed tracing, feature flag audit, deploy history. |
| **Failures** | Tool errors → mark hypothesis unverified; never fabricate data. |

### 4.10 Remediation Planner Agent

| Field | Detail |
|-------|--------|
| **Role** | Choose rollback, hotfix, scale-out, restart, config toggle; define verification. |
| **Inputs** | RCA output, SLOs, change policies, maintenance windows. |
| **Outputs** | Action plan, rollback steps, comms draft triggers. |
| **Decision logic** | Prefer fastest safe mitigation; hotfix if code defect confirmed; else ops actions first. |
| **Tools** | Deploy pipeline, feature flags, k8s, runbooks. |
| **Failures** | Conflicting policies → escalate human with options scored. |

### 4.11 Communications Agent

| Field | Detail |
|-------|--------|
| **Role** | Stakeholder updates: Slack, status page, ticket timeline. |
| **Inputs** | Incident state machine transitions, templates, audience map. |
| **Outputs** | Posted messages (with message IDs), audit trail. |
| **Decision logic** | P1/P2: frequent updates; suppress noise on duplicates; human approval for external text if configured. |
| **Tools** | Slack API, Statuspage, email gateway. |
| **Failures** | Idempotent resend; never leak secrets—Validator preflight on text. |

### 4.12 Deployer / SRE Agent

| Field | Detail |
|-------|--------|
| **Role** | Progressive delivery: canary, health checks, auto-rollback. |
| **Inputs** | Artifact digest, environment, prior baseline metrics. |
| **Outputs** | Deploy ID, phase status, rollback recommendation. |
| **Decision logic** | Abort canary on SLO burn or error budget; require green smoke tests. |
| **Tools** | CD system, k8s, service mesh metrics. |
| **Failures** | Partial deploy → automated rollback + incident tag `deploy_reverted`. |

### 4.13 Validator / Guardrail Agent

| Field | Detail |
|-------|--------|
| **Role** | Cross-cutting policy enforcement on all artifacts. |
| **Inputs** | Latest artifact blob, policy version, tenant rules. |
| **Outputs** | `pass | fail` + violation codes. |
| **Decision logic** | Secret scan, license blocklist, required sections for prod PRs, blast-radius cap. |
| **Tools** | Regex + entropy detectors, OPA-style policy bundle. |
| **Failures** | Validator outage → fail-closed for prod, fail-open for dev sandbox (configurable). |

### 4.14 Post-Mortem / Learning Agent

| Field | Detail |
|-------|--------|
| **Role** | Timeline, root cause narrative, action items, KB and alert rule updates. |
| **Inputs** | Full run log, chat ops thread, metrics snapshots. |
| **Outputs** | Post-mortem doc, action items queue, proposed alert/rule diffs. |
| **Decision logic** | Only propose automated rule changes below risk threshold; else human review queue. |
| **Tools** | Docs repo, ticketing, monitoring-as-code repo. |
| **Failures** | Partial narrative allowed with `draft` status; never auto-merge prod rule changes without approval. |

---

## 5. Failure handling

- **Retries**: Exponential backoff per tool; jitter; global deadline per run.
- **Circuit breaker**: After `max_retries`, set `escalated=True` and notify human.
- **Dead-letter queue**: Orchestrator cannot route or Validator blocks irreconcilably.
- **Model fallback**: Fast/cheap model first; escalate model on low self-reported confidence or validator mismatch.
- **Idempotency**: All deploy/comms/ticketing calls carry idempotency keys derived from `run_id + step_id`.
- **Human checkpoints**: Production deploy, destructive rollback, customer-visible P1 messaging.

---

## 6. Optimization

- **Caching**: Hash-based cache for retrieval, static analysis, and test results per commit tree.
- **Parallelism**: Knowledge ∥ Code Analyzer before Developer/Diagnostics heavy steps.
- **Model routing**: Small models for Triage/Validator classification; large models for patch and RCA authoring.
- **Token budgets**: Orchestrator trims context via summarization and citation folding.
- **Batching**: Low-priority homogeneous tasks (e.g., dependency bumps) share one context bundle.

---

## 7. Scalability and operations

- **Workers**: Stateless agent workers consume partitioned queues (Kafka/Redis Streams); scale per agent type.
- **State store**: Postgres (or equivalent) for run state; object store for large artifacts; vector DB for KB.
- **Multi-tenant**: Keys prefixed by `tenant_id`; isolated credentials and rate limits.
- **Observability**: OpenTelemetry traces (`run_id`, `step_id`, `agent` attributes); SLOs on time-to-mitigate and time-to-green-tests.
- **Extensibility**: Agent registry (config-driven) maps `agent_name → image/command/model`; graph edges driven by config version pinned per tenant.

---

## 8. Reference implementation

See [`scaffold/`](scaffold/) for a **runnable** LangGraph-based demo with stub tools, bounded loops, and two scripted scenarios (feature delivery and P1 incident). It mirrors this document’s lanes and validation pattern while remaining safe to run without production credentials.
