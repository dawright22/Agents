# SaaS Backend Agent

A custom engine agent that periodically polls a SaaS backend for pending tasks, processes them, and reports results back. The agent also exposes conversational commands so users can check backend health and trigger manual task polls.

## Features

- **Background polling** — a background loop checks `GET /api/tasks/pending` on a configurable interval
- **Heartbeat** — sends `POST /api/agent/heartbeat` so the SaaS backend knows the agent is alive
- **Task completion** — reports processed tasks via `POST /api/tasks/{task_id}/complete`
- **Conversational commands**
  - `status` — check if the SaaS backend is reachable
  - `check tasks` — manually poll and process pending tasks

## Prerequisites

- Python 3.10+
- A Microsoft 365 Agents SDK app registration (client ID, secret, tenant ID)
- A SaaS backend that implements the expected REST endpoints (see below)

## Expected SaaS API contract

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/tasks/pending` | Returns a JSON array of `{ "task_id": "...", "payload": { ... } }` objects |
| `POST` | `/api/tasks/{task_id}/complete` | Accepts a JSON body with the processing result |
| `POST` | `/api/agent/heartbeat` | Acknowledges the agent is online (returns 200/204) |

## Setup

1. Copy `env.TEMPLATE` to `.env` and fill in the values:

   ```text
   CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTID=<your-app-client-id>
   CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTSECRET=<your-app-client-secret>
   CONNECTIONS__SERVICE_CONNECTION__SETTINGS__TENANTID=<your-tenant-id>

   SAAS_BACKEND_URL=https://api.example.com
   SAAS_API_KEY=<your-api-key>
   SAAS_POLL_INTERVAL_SECONDS=10
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Run the agent:

   ```bash
   python -m src.main
   ```

   The agent starts on `http://localhost:3978` and immediately begins polling the SaaS backend.

## Architecture

```text
┌─────────────┐  poll/heartbeat   ┌─────────────────┐
│  Agent      │ ───────────────► │  SaaS Backend   │
│  (aiohttp)  │ ◄─────────────── │  REST API       │
│             │  tasks / ack      └─────────────────┘
│             │
│  /api/messages ◄──── Teams / Bot Framework
└─────────────┘
```

## Customization

- Edit `saas_client.py` to change the endpoints or authentication scheme
- Edit `agent.py` to modify how tasks are processed or add richer conversational flows
- Adjust `SAAS_POLL_INTERVAL_SECONDS` in `.env` to control how often the backend is checked
