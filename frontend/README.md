# Multi-Agent Control Plane UI

Simple TypeScript + Vite frontend for the multi-agent backend.

## Run

```bash
cd frontend
npm install
npm run dev
```

The UI expects backend API at `http://localhost:8000/api`.

## Features

- Start `dev_feature` and `p1_incident` scenarios
- Live step stream over SSE
- Run history and status
- Graph node progress view (visited nodes highlighted)
- Human approval checkpoints with Approve/Reject actions
- Final artifact JSON viewer (released after approvals)
