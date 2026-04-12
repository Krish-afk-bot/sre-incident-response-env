---
title: SRE Incident Response OpenEnv
emoji: 🚨
colorFrom: red
colorTo: yellow
sdk: docker
pinned: false
tags:
  - openenv
  - reinforcement-learning
  - agent-evaluation
  - sre
  - infrastructure
---

# 🚨 SRE Incident Response Environment

An OpenEnv-compliant training and evaluation environment that simulates real-world Site Reliability Engineering (SRE) incidents. An AI agent acts as an on-call SRE engineer — it receives alerts, metrics, and logs from a simulated production microservices system, must diagnose the root cause, prioritize affected services, and execute fix commands to restore system health.

## Quick Start

### Run Locally

```bash
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 7860
```

### Docker

```bash
docker build -t sre-env .
docker run -p 7860:7860 sre-env
```

### Run Inference

```bash
export ENV_URL=http://localhost:7860
export API_BASE_URL=https://api.openai.com/v1
export OPENAI_API_KEY=your-key
export MODEL_NAME=gpt-4o
python inference.py
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/reset` | Start new episode (`{task_id, seed}`) |
| `POST` | `/step` | Take action |
| `GET` | `/state` | Current episode state |
| `GET` | `/tasks` | List all tasks |
| `GET` | `/health` | Health check |
| `GET` | `/openenv` | OpenEnv metadata |

## Tasks

### Easy — Single Point of Failure
- 1 service failing, clean signals, no red herrings
- 20 scenario variants | Max 10 steps | Score range: [0.0, 1.0]

### Medium — Cascading Failure
- 4 services alerting simultaneously, red herrings present
- 20 scenario variants | Max 12 steps | Score range: [-0.5, 1.0]

### Hard — Multi-Signal Incident
- Multi-signal correlation, red herrings, command execution required
- 20 scenario variants | Max 15 steps | Score range: [-1.0, 1.0]

## Simulated Infrastructure

```
api-gateway → auth-service → database-primary
    │              │                │
    ▼              ▼                ▼
payment-svc  notification-svc  redis-cache
    │                              │
    ▼                              ▼
fraud-detector            database-replica
```

## Scoring

Each task has a deterministic grader with partial credit:
- **Root cause identification** — exact match vs cascade member
- **Category classification** — from 14 root cause categories
- **Severity assessment** — matching severity level
- **Fix execution** (Hard) — command syntax + state recovery

Penalties for destructive actions (FLUSHALL: -0.50), healthy service restarts (-0.20), and looping.

## Architecture

- **Framework:** FastAPI + Pydantic v2
- **Simulator:** Pure Python in-memory state machine
- **Scenarios:** 60 total (20 per difficulty), seeded for reproducibility
- **Graders:** Deterministic scoring with partial credit
- **Commands:** Mock shell supporting redis-cli, kubectl, systemctl, and more
