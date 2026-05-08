import "./style.css";

type RunSummary = {
  run_id: string;
  scenario: "dev_feature" | "p1_incident";
  status: "running" | "waiting_approval" | "completed" | "failed";
  event_count: number;
  started_at: number;
  approvals: Record<string, string>;
};

type RunDetails = RunSummary & {
  events: EventItem[];
  final_state: Record<string, unknown> | null;
  staged_final_state: Record<string, unknown> | null;
  approvals: Record<string, string>;
  error: string | null;
};

type EventItem = {
  node: string;
  message: string;
  phase: string;
  lane: string | null;
  validator_ok: boolean;
};

const API = "http://localhost:8000/api";
const GRAPH_NODES = [
  "triage",
  "orchestrator",
  "knowledge",
  "analyzer",
  "detection",
  "diagnostics",
  "remediation",
  "comms",
  "developer",
  "test",
  "reviewer",
  "deploy",
  "post_mortem",
  "escalate",
];
const app = document.querySelector<HTMLDivElement>("#app");
if (!app) throw new Error("Missing #app container");

app.innerHTML = `
  <main class="layout">
    <header class="header">
      <h1>Multi-Agent Control Plane</h1>
      <p>Software delivery + incident response runs with live agent events.</p>
    </header>
    <section class="actions">
      <button id="run-dev" class="btn primary">Run Dev Scenario</button>
      <button id="run-inc" class="btn danger">Run P1 Incident</button>
      <button id="refresh" class="btn">Refresh Runs</button>
    </section>
    <section class="grid">
      <article class="panel">
        <h2>Runs</h2>
        <ul id="runs-list" class="runs"></ul>
      </article>
      <article class="panel">
        <h2>Flow Graph</h2>
        <div id="graph-nodes" class="graph-nodes"></div>
      </article>
      <article class="panel">
        <h2>Live Event Stream</h2>
        <ul id="events-list" class="events"></ul>
      </article>
    </section>
    <section class="panel">
      <h2>Human Checkpoints</h2>
      <ul id="approvals-list" class="runs"></ul>
    </section>
    <section class="panel">
      <h2>Final Artifacts</h2>
      <pre id="final-json" class="json"></pre>
    </section>
  </main>
`;

const runsList = document.querySelector<HTMLUListElement>("#runs-list");
const eventsList = document.querySelector<HTMLUListElement>("#events-list");
const finalJson = document.querySelector<HTMLPreElement>("#final-json");
const approvalsList = document.querySelector<HTMLUListElement>("#approvals-list");
const graphNodes = document.querySelector<HTMLDivElement>("#graph-nodes");
const runDevBtn = document.querySelector<HTMLButtonElement>("#run-dev");
const runIncBtn = document.querySelector<HTMLButtonElement>("#run-inc");
const refreshBtn = document.querySelector<HTMLButtonElement>("#refresh");

if (!runsList || !eventsList || !finalJson || !approvalsList || !graphNodes || !runDevBtn || !runIncBtn || !refreshBtn) {
  throw new Error("UI elements missing");
}

const runsListEl = runsList;
const eventsListEl = eventsList;
const finalJsonEl = finalJson;
const approvalsListEl = approvalsList;
const graphNodesEl = graphNodes;
const runDevBtnEl = runDevBtn;
const runIncBtnEl = runIncBtn;
const refreshBtnEl = refreshBtn;

let activeEventSource: EventSource | null = null;
let activeRunId: string | null = null;

async function fetchJSON<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`);
  }
  return (await response.json()) as T;
}

function renderGraph(events: EventItem[]): void {
  const visited = new Set(events.map((e) => e.node));
  graphNodesEl.innerHTML = "";
  for (const node of GRAPH_NODES) {
    const item = document.createElement("span");
    item.className = `graph-node ${visited.has(node) ? "visited" : ""}`;
    item.textContent = node;
    graphNodesEl.appendChild(item);
  }
}

async function updateApproval(
  runId: string,
  checkpoint: string,
  action: "approve" | "reject"
): Promise<void> {
  await fetchJSON(`${API}/runs/${runId}/approvals/${checkpoint}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action }),
  });
  await inspectRun(runId, false);
  await refreshRuns();
}

function renderApprovals(runId: string, approvals: Record<string, string>): void {
  approvalsListEl.innerHTML = "";
  const entries = Object.entries(approvals);
  if (entries.length === 0) {
    approvalsListEl.innerHTML = "<li class='run-item'>No approval checkpoints for this run.</li>";
    return;
  }
  for (const [checkpoint, status] of entries) {
    const li = document.createElement("li");
    li.className = "run-item";
    li.innerHTML = `
      <div><strong>${checkpoint}</strong> — ${status}</div>
      <div class="actions-inline">
        <button class="btn small approve">Approve</button>
        <button class="btn small reject">Reject</button>
      </div>
    `;
    const approve = li.querySelector<HTMLButtonElement>(".approve");
    const reject = li.querySelector<HTMLButtonElement>(".reject");
    if (approve) {
      approve.disabled = status !== "pending";
      approve.addEventListener("click", () => updateApproval(runId, checkpoint, "approve"));
    }
    if (reject) {
      reject.disabled = status !== "pending";
      reject.addEventListener("click", () => updateApproval(runId, checkpoint, "reject"));
    }
    approvalsListEl.appendChild(li);
  }
}

function renderRuns(runs: RunSummary[]): void {
  runsListEl.innerHTML = "";
  for (const run of runs) {
    const li = document.createElement("li");
    li.className = `run-item status-${run.status}`;
    li.innerHTML = `
      <div><strong>${run.run_id}</strong> <span class="badge">${run.scenario}</span></div>
      <div>Status: ${run.status} | Events: ${run.event_count}</div>
      <button class="btn small" data-run="${run.run_id}">Inspect</button>
    `;
    const btn = li.querySelector<HTMLButtonElement>("button");
    if (btn) {
      btn.addEventListener("click", () => inspectRun(run.run_id, true));
    }
    runsListEl.appendChild(li);
  }
}

function pushEvent(event: EventItem): void {
  const li = document.createElement("li");
  li.className = `event-item ${event.validator_ok ? "ok" : "fail"}`;
  li.textContent = `[${event.node}] ${event.message}`;
  eventsListEl.prepend(li);
}

async function refreshRuns(): Promise<void> {
  const runs = await fetchJSON<RunSummary[]>(`${API}/runs`);
  renderRuns(runs);
}

async function inspectRun(runId: string, connectSSE: boolean): Promise<void> {
  activeRunId = runId;
  const data = await fetchJSON<RunDetails>(`${API}/runs/${runId}`);
  eventsListEl.innerHTML = "";
  for (const event of data.events) pushEvent(event);
  renderGraph(data.events);
  renderApprovals(runId, data.approvals || {});
  const artifact = data.final_state ?? data.staged_final_state ?? { status: data.status, error: data.error };
  finalJsonEl.textContent = JSON.stringify(artifact, null, 2);

  if (connectSSE) {
    if (activeEventSource) {
      activeEventSource.close();
      activeEventSource = null;
    }
    const sse = new EventSource(`${API}/runs/${runId}/events`);
    activeEventSource = sse;
    sse.addEventListener("step", (raw) => {
      const payload = JSON.parse((raw as MessageEvent).data) as EventItem;
      pushEvent(payload);
    });
    sse.addEventListener("done", async () => {
      sse.close();
      activeEventSource = null;
      await inspectRun(runId, false);
      await refreshRuns();
    });
  }
}

async function startRun(scenario: "dev_feature" | "p1_incident"): Promise<void> {
  const result = await fetchJSON<{ run_id: string }>(`${API}/runs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scenario }),
  });
  await refreshRuns();
  await inspectRun(result.run_id, true);
}

runDevBtnEl.addEventListener("click", () => startRun("dev_feature"));
runIncBtnEl.addEventListener("click", () => startRun("p1_incident"));
refreshBtnEl.addEventListener("click", () => refreshRuns());

refreshRuns().catch((err: unknown) => {
  finalJsonEl.textContent = `API error: ${String(err)}`;
});

setInterval(() => {
  if (activeRunId) {
    inspectRun(activeRunId, false).catch(() => {});
  }
}, 2000);
