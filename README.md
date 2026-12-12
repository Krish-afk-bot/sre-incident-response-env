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

<div align="center">

# 🚨 SRE Incident Response Environment
### *OpenEnv-Compliant Microservice Incident Simulation & Agent Evaluation Benchmark*

[![OpenEnv Spec](https://img.shields.io/badge/OpenEnv-v1.0-blue.svg?style=for-the-badge&logo=openai&logoColor=white)](https://openenv.org)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-3776AB.svg?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110.0-009688.svg?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED.svg?style=for-the-badge&logo=docker&logoColor=white)](Dockerfile)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](LICENSE)
[![Scenarios](https://img.shields.io/badge/Scenarios-60%20Deterministic-success.svg?style=for-the-badge)](tasks/)

```text
 ╔═════════════════════════════════════════════════════════════════════════════════════════════════════════╗
 ║  [ALERT: CRITICAL] redis-cache: memory_percent > 90% (policy=noeviction)                               ║
 ║  [ALERT: HIGH]     api-gateway: 5xx_error_rate > 15% (current: 42.8%)                                   ║
 ║  [STATUS]          auth-service DEGRADED  │  user-service DEGRADED  │  db-primary HEALTHY               ║
 ║  [AGENT ACTION]    Diagnose root cause -> Trace blast radius -> Execute kubectl & redis-cli fixes       ║
 ╚═════════════════════════════════════════════════════════════════════════════════════════════════════════╝
```

<p align="center">
  <b>Simulates real-world Site Reliability Engineering (SRE) incidents.</b><br/>
  An autonomous AI agent assumes the role of an on-call engineer: analyzing telemetry, investigating logs,
  tracing cascading microservice dependencies, and running corrective terminal commands.
</p>

</div>

---

## 📑 Table of Contents

- [Overview & Key Features](#overview--key-features)
- [Simulated Infrastructure Topology](#simulated-infrastructure-topology)
- [System Architecture](#system-architecture)
- [Agent-Environment Interaction Loop](#agent-environment-interaction-loop)
- [Benchmark Tasks & Difficulty Matrix](#benchmark-tasks--difficulty-matrix)
- [Root Cause Taxonomy](#root-cause-taxonomy)
- [Action Space](#action-space)
- [Observation Space](#observation-space)
- [Deterministic Scoring & Penalties](#deterministic-scoring--penalties)
- [Mock Terminal & Command Execution](#mock-terminal--command-execution)
- [API Endpoints Reference](#api-endpoints-reference)
- [Quick Start Guide](#quick-start-guide)
  - [Run Locally](#run-locally)
  - [Docker Container](#docker-container)
  - [Running the Baseline Agent (Inference)](#running-the-baseline-agent-inference)
  - [Interactive cURL Walkthrough](#interactive-curl-walkthrough)
- [Repository Structure](#repository-structure)

---

## 🌟 Overview & Key Features

Modern distributed systems fail in complex, cascading ways. The **SRE Incident Response OpenEnv** provides an OpenAI Gym / OpenEnv-standard environment for training and benchmarking Foundation Models and Reinforcement Learning agents on production SRE workflows:

- 📊 **Multi-Modal Observability Signals:** Generates realistic PagerDuty-style alerts, Prometheus-compatible golden metrics (latency percentiles, error rates, RPS, CPU, memory, active connections), and structured service application logs with stack traces.
- 🕸️ **9 Microservice Distributed Topology:** Interconnected web tier, auth, billing, caching, and storage nodes with genuine upstream-downstream dependency propagation.
- 🧩 **60 Seeded Scenarios:** 20 variants across 3 difficulties (Easy, Medium, Hard) guaranteeing 100% reproducible benchmark evaluations.
- 🎯 **14 Realistic Root Cause Categories:** Spanning connection pool saturation, misconfigured cache eviction, deploy NPE regressions, replica lag, memory leaks, and disk saturation.
- 💻 **Simulated Command Shell:** Agents execute operational commands via mock `redis-cli`, `kubectl`, `systemctl`, `top`, `df`, and `netstat` to remediate live incidents.
- ⚖️ **Deterministic Graders with Partial Credit:** Fine-grained reward functions scoring root cause identification, blast radius awareness, recovery validation, and penalizing destructive actions.

---

## 🌐 Simulated Infrastructure Topology

The environment simulates a 9-service production microservices architecture. Upstream failures cascade along network dependencies:

```mermaid
graph TD
    Client([Internet Traffic]) --> APIGW[api-gateway\n:8080]

    APIGW --> Auth[auth-service\n:8081]
    APIGW --> User[user-service\n:8082]
    APIGW --> Pay[payment-service\n:8083]

    Auth --> Redis[(redis-cache\n:6379)]
    Auth --> DBP[(database-primary\n:5432)]

    User --> Redis
    User --> DBP
    User --> DBR[(database-replica\n:5433)]

    Pay --> DBP
    Pay --> Fraud[fraud-detector\n:8084]

    Fraud --> DBP
    Notif[notification-service\n:8085] --> DBP

    DBP -. Replication .-> DBR

    classDef edge fill:#1e293b,stroke:#38bdf8,stroke-width:2px,color:#f8fafc;
    classDef svc fill:#0f172a,stroke:#818cf8,stroke-width:2px,color:#f8fafc;
    classDef data fill:#1e1e38,stroke:#f59e0b,stroke-width:2px,color:#f8fafc;
    class APIGW edge;
    class Auth,User,Pay,Fraud,Notif svc;
    class Redis,DBP,DBR data;
```

### Text Topology Map

```text
               ┌───────────────────────┐
               │      api-gateway      │
               └───────┬───────┬───────┘
         ┌─────────────┘       │       └─────────────┐
         ▼                     ▼                     ▼
┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐
│  auth-service   │   │  user-service   │   │ payment-service │
└────┬───────┬────┘   └────┬───────┬────┘   └────┬───────┬────┘
     │       │             │       │             │       ▼
     │       ▼             ▼       │             │  ┌───────────────┐
     │   ┌─────────────────────┐   │             │  │fraud-detector │
     │   │     redis-cache     │   │             │  └───────┬───────┘
     │   └─────────────────────┘   │             │          │
     ▼                             ▼             ▼          │
┌────────────────────────────────────────────────────────┐  │
│                    database-primary                    │◄─┘
└──────────────────────────┬─────────────────────────────┘
                           │ (asynchronous replication)
                           ▼
┌────────────────────────────────────────────────────────┐
│                    database-replica                    │
└────────────────────────────────────────────────────────┘
```

### Baseline Service Specifications

| Service | Role | Instances | Default CPU | Default RAM | Baselines (p50 / p99) | Default RPS | Downstream Dependencies |
|---------|------|:---------:|:-----------:|:-----------:|:---------------------:|:-----------:|-------------------------|
| `api-gateway` | Edge ingress proxy & routing | 4 | 25% | 1,024 MB (32%) | 45 ms / 180 ms | 2,450 | `auth-service`, `user-service`, `payment-service` |
| `auth-service` | Token verification & sessions | 3 | 18% | 768 MB (24%) | 12 ms / 85 ms | 1,890 | `database-primary`, `redis-cache` |
| `user-service` | User profile & state store | 3 | 22% | 896 MB (28%) | 18 ms / 120 ms | 1,340 | `database-primary`, `database-replica`, `redis-cache` |
| `payment-service` | Checkout & transactions | 2 | 15% | 640 MB (20%) | 35 ms / 200 ms | 567 | `database-primary`, `fraud-detector` |
| `fraud-detector` | Async risk & anomaly checks | 2 | 35% | 1,536 MB (48%) | 120 ms / 450 ms | 567 | `database-primary` |
| `notification-service` | Email / SMS push queue | 2 | 8% | 384 MB (12%) | 5 ms / 25 ms | 234 | `database-primary` |
| `redis-cache` | In-memory key-value cache | 1 | 12% | 2,048 MB (64%) | 0.8 ms / 3.2 ms | 12,400 | *(Sink)* |
| `database-primary` | PostgreSQL transactional master | 1 | 40% | 4,096 MB (52%) | 2.1 ms / 15 ms | 8,900 | *(Sink)* |
| `database-replica` | Read-only analytics replica | 1 | 30% | 3,584 MB (45%) | 2.4 ms / 18 ms | 5,600 | `database-primary` |

---

## 🏗️ System Architecture

The environment is architected as an OpenEnv-compliant FastAPI server wrapping a pure Python in-memory state engine:

```mermaid
graph LR
    subgraph Client / Evaluator
        Agent[Autonomous AI Agent / LLM Evaluator]
    end

    subgraph OpenEnv HTTP Layer
        API[FastAPI Server :7860]
        Endpoints["/reset<br/>/step<br/>/state<br/>/tasks<br/>/validate"]
    end

    subgraph Environment Core
        Core[SREEnvironment Core]
        Episode[EpisodeManager]
        RewardEng[RewardEngine]
    end

    subgraph Simulation Layer
        Sim[InfrastructureSimulator]
        MetricsGen[Metrics Generator]
        LogGen[Logs Generator]
        AlertGen[Alerts Generator]
        Shell[CommandExecutor<br/>Mock Shell]
    end

    subgraph Graders & Ground Truth
        EasyG[EasyGrader]
        MedG[MediumGrader]
        HardG[HardGrader]
        Scenarios[(60 Seeded<br/>Scenarios)]
    end

    Agent <--> Endpoints
    Endpoints <--> Core
    Core --> Episode
    Core --> RewardEng
    Core --> Sim
    Sim --> MetricsGen
    Sim --> LogGen
    Sim --> AlertGen
    Sim --> Shell
    RewardEng --> EasyG
    RewardEng --> MedG
    RewardEng --> HardG
    Scenarios --> Core
```

---

## 🔄 Agent-Environment Interaction Loop

Each episode follows an active investigation and resolution lifecycle:

```mermaid
sequenceDiagram
    autonumber
    actor Agent as SRE AI Agent
    participant Env as SRE Environment
    participant Sim as Infrastructure Simulator
    participant Grader as Grader Engine

    Agent->>Env: POST /reset {task_id: "hard", seed: 42}
    Env->>Sim: Initialize topology & apply scenario perturbations
    Sim-->>Env: Initial Alerts, Degraded Metrics, Logs
    Env-->>Agent: Observation (step 0, alerts, metrics, logs)

    Note over Agent: Episode Step 1: Gather Intelligence
    Agent->>Env: POST /step {action_type: "query_dependency_graph"}
    Env-->>Agent: Observation with full dependency map

    Note over Agent: Episode Step 2: Formulate Diagnosis
    Agent->>Env: POST /step {action_type: "diagnose", root_cause_service: "redis-cache", ...}
    Env->>Grader: Evaluate diagnosis against Ground Truth
    Grader-->>Env: Diagnosis Partial Reward (+0.50)
    Env-->>Agent: StepResult (reward, done=false, observation)

    Note over Agent: Episode Step 3: Remediate Incident
    Agent->>Env: POST /step {action_type: "execute_fix", commands: ["redis-cli CONFIG SET maxmemory-policy allkeys-lru", ...]}
    Env->>Sim: Execute shell commands & update infrastructure states
    Sim-->>Env: Service recovery metrics & healthy status
    Env->>Grader: Evaluate fix execution & recovery
    Grader-->>Env: Fix Reward (+0.50), done=true
    Env-->>Agent: StepResult (reward, done=true, resolved)
```

---

## 📊 Benchmark Tasks & Difficulty Matrix

The benchmark offers 3 distinct operational difficulty tiers designed to evaluate different agent reasoning capabilities:

| Feature | Easy (Single Point of Failure) | Medium (Cascading Failure) | Hard (Multi-Signal Incident) |
|---|:---:|:---:|:---:|
| **Scenarios Available** | 20 seeded variants | 20 seeded variants | 20 seeded variants |
| **Alerting Services** | 1 service isolated | 4 services simultaneously | 4+ services simultaneously |
| **Red Herrings** | ❌ None (clean signals) | ⚠️ Benign warnings & non-critical errors | 🚨 Misleading logs, noisy alerts & red herrings |
| **Max Step Budget** | 10 steps | 12 steps | 15 steps |
| **Reward Range** | `[0.0, 1.0]` | `[-0.5, 1.0]` | `[-1.0, 1.0]` |
| **Required Action** | Diagnosis only | Diagnosis + Blast Radius + Cascade Path | Diagnosis + Mock Shell Command Remediation |
| **Core Evaluated Skill** | Anomaly symptom matching | Topology tracing & root vs. victim discrimination | Cross-modal correlation & active systems mitigation |

### Task Details

```text
┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│ EASY — Single Point of Failure                                                                  │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│ • Scenario: One isolated service enters degraded or down state (e.g. database pool saturation). │
│ • Signals: Pure, unfiltered alerts and log lines directly point to the failing component.       │
│ • Goal: Correctly identify root service, root cause category, and severity level.               │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│ MEDIUM — Cascading Microservice Failure                                                         │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│ • Scenario: Upstream service failure (e.g., auth bad deploy) causes cascades in 3+ downstreams.│
│ • Signals: Multiple services fire CRITICAL alerts simultaneously; red herring logs injected.    │
│ • Goal: Distinguish root cause from victim services; declare priority cascade path & blast      │
│   radius; explicitly list healthy services in `do_not_restart` to prevent unnecessary downtime. │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
│ HARD — Multi-Signal Incident with Live Remediation                                              │
├─────────────────────────────────────────────────────────────────────────────────────────────────┤
│ • Scenario: Complex multi-signal incident (e.g., Redis OOM with `noeviction` blocking writes).   │
│ • Signals: Metric degradation across edge and storage nodes, correlated with log exceptions.    │
│ • Goal: Multi-step investigation followed by `execute_fix` with real shell commands:            │
│   `redis-cli CONFIG SET maxmemory-policy allkeys-lru` + `kubectl rollout restart deployment/..`│
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🏷️ Root Cause Taxonomy

The simulator generates incidents across **14 distinct production failure categories**:

```text
 ┌────────────────────────────────────────────────────────────────────────────────────────┐
 │                              14 ROOT CAUSE CATEGORIES                                  │
 ├────────────────────────────┬─────────────────────────────┬─────────────────────────────┤
 │   Code & Deployments       │     Resource Saturation     │    Data & Storage Nodes     │
 ├────────────────────────────┼─────────────────────────────┼─────────────────────────────┤
 │ • bad_deploy_null_pointer  │ • cpu_overload              │ • memory_exhaustion_        │
 │ • bad_deploy_infinite_loop │ • disk_full                 │   wrong_eviction_policy     │
 │ • config_error             │ • connection_pool_exhaust   │ • replica_lag               │
 │                            │ • oom_killed                │ • queue_backup              │
 ├────────────────────────────┼─────────────────────────────┼─────────────────────────────┤
 │              Network & Edge                              │         Resilience          │
 ├──────────────────────────────────────────────────────────┼─────────────────────────────┤
 │ • network_partition        │ • rate_limit_exceeded       │ • certificate_expired       │
 │ • dependency_timeout       │                             │                             │
 └────────────────────────────┴─────────────────────────────┴─────────────────────────────┘
```

| Category Enum | Typical Alert Signature | Characteristic Log Exception | Corrective Command |
|---|---|---|---|
| `connection_pool_exhaustion` | `active_connections > 450`, high p99 latency | `FATAL: remaining connection slots are reserved` | `kubectl rollout restart deployment/database-primary` |
| `memory_exhaustion_wrong_eviction_policy` | `redis-cache` memory > 95%, `error_rate > 30%` | `OOM command not allowed when used memory > 'maxmemory'` | `redis-cli CONFIG SET maxmemory-policy allkeys-lru` |
| `bad_deploy_null_pointer` | Immediate 5xx spike after deploy, `status: down` | `java.lang.NullPointerException at auth.TokenService.verify` | `kubectl rollout undo deployment/auth-service` |
| `bad_deploy_infinite_loop` | `cpu_percent > 95%`, zero throughput | `Thread-4 (WorkerPool) stuck in while(true) loop` | `kubectl rollout undo deployment/<service>` |
| `disk_full` | Database write failures, disk alert > 98% | `No space left on device: /var/lib/postgresql/data` | `kubectl scale deployment/<service> --replicas=3` |
| `dependency_timeout` | Downstream p999 latency exceeds 30,000 ms | `ReadTimeoutError: HTTP connection pool timed out` | Fix upstream root cause |
| `replica_lag` | `database-replica` p99 latency spike | `WAL streaming replication delay > 120s` | `systemctl restart postgresql` |
| `rate_limit_exceeded` | 429 Too Many Requests | `HTTP 429: Token bucket exhausted for tenant` | `redis-cli CONFIG SET maxclients 10000` |

---

## 🎮 Action Space

Agents interact with the environment through 5 typed actions via `POST /step`:

### 1. `diagnose`
Submit the incident diagnosis and blast radius assessment:
```json
{
  "action_type": "diagnose",
  "root_cause_service": "redis-cache",
  "root_cause_category": "memory_exhaustion_wrong_eviction_policy",
  "affected_services": ["api-gateway", "auth-service", "user-service"],
  "severity": "critical",
  "cascade_path": ["redis-cache", "auth-service", "api-gateway"],
  "blast_radius": "critical",
  "do_not_restart": ["database-primary", "notification-service"]
}
```

### 2. `execute_fix` *(Hard Task)*
Execute mock shell commands to remediate the system:
```json
{
  "action_type": "execute_fix",
  "commands": [
    "redis-cli CONFIG SET maxmemory-policy allkeys-lru",
    "redis-cli CONFIG SET maxmemory 2gb",
    "kubectl rollout restart deployment/api-gateway"
  ],
  "expected_outcome": "Enable LRU eviction on redis and recycle degraded edge pods"
}
```

### 3. `query_logs`
Retrieve detailed logs for an individual service:
```json
{
  "action_type": "query_logs",
  "service": "database-primary",
  "lines": 50,
  "time_range_minutes": 30
}
```

### 4. `query_metrics`
Fetch real-time CPU, RAM, latency, and RPS telemetry for a specific service:
```json
{
  "action_type": "query_metrics",
  "service": "auth-service"
}
```

### 5. `query_dependency_graph`
Inspect the upstream/downstream topology of the simulated mesh:
```json
{
  "action_type": "query_dependency_graph"
}
```

---

## 👁️ Observation Space

At each step, the environment returns a rich JSON observation:

```json
{
  "task_id": "hard",
  "scenario_id": "hard_01_redis_oom_cascade",
  "episode_id": "ep-72f10b8d",
  "step": 0,
  "max_steps": 15,
  "alerts": [
    {
      "severity": "critical",
      "service": "redis-cache",
      "metric": "memory_percent",
      "value": 99.1,
      "threshold": 90.0,
      "fired_at": "2025-01-15T14:22:00Z",
      "message": "Redis memory utilization exceeded 90% (policy=noeviction)",
      "runbook_url": "https://runbooks.internal/redis-oom"
    },
    {
      "severity": "high",
      "service": "api-gateway",
      "metric": "error_rate",
      "value": 0.45,
      "threshold": 0.05,
      "fired_at": "2025-01-15T14:23:10Z",
      "message": "Edge error rate exceeded 5% threshold",
      "runbook_url": "https://runbooks.internal/gateway-errors"
    }
  ],
  "metrics": {
    "redis-cache": {
      "cpu_percent": 34.7,
      "memory_percent": 99.1,
      "memory_mb": 4089.3,
      "latency_p50_ms": 1.2,
      "latency_p99_ms": 234.5,
      "latency_p999_ms": 680.0,
      "error_rate": 0.78,
      "requests_per_second": 8420.0,
      "active_connections": 890,
      "status": "degraded"
    }
  },
  "logs": {
    "redis-cache": [
      {
        "timestamp": "2025-01-15T14:22:05Z",
        "level": "ERROR",
        "thread": "main",
        "logger": "redis.server",
        "message": "OOM command not allowed when used memory > 'maxmemory'",
        "exception": null
      }
    ]
  },
  "available_actions": [
    "diagnose",
    "execute_fix",
    "query_logs",
    "query_metrics",
    "query_dependency_graph"
  ],
  "previous_actions": [],
  "previous_rewards": [],
  "done": false,
  "info": {}
}
```

---

## ⚖️ Deterministic Scoring & Penalties

The benchmark implements rigorous, 100% deterministic graders with partial credit for every sub-decision:

### Reward Weight Distribution

```text
EASY TASK SCORING [0.0 to 1.0]
├── Root Cause Service Match   █████████████████▌ 35%
├── Category Classification    ███████████████ 30%
├── Severity Level Match       ██████████ 20%
└── Affected Services Set      ███████▌ 15%

MEDIUM TASK SCORING [-0.5 to 1.0]
├── Root Cause Service Match   ████████████████████ 40%
├── Victim Services Set        ██████████ 20%
├── Priority Cascade Order     ██████████ 20%
├── Blast Radius Estimate      █████ 10%
└── Do-Not-Restart Accuracy    █████ 10%

HARD TASK SCORING [-1.0 to 1.0]
├── Diagnosis (50%)
│   ├── Root Cause Match       █████████████ 25%
│   ├── Cascade Path Match     ███████▌ 15%
│   └── Category Match         █████ 10%
└── Remediation Execution (50%)
    ├── Command Syntax Valid   ██████████ 20%
    ├── Redis Eviction Recovery█████████████ 25%
    └── Gateway Pod Recovery   ███████▌ 15%
```

### Penalties Matrix

| Violation | Penalty | Rationale |
|---|:---:|---|
| **Catastrophic Action** (`FLUSHALL` / `FLUSHDB`) | `-0.50` | Destroys all production cache keys; causes severe database stampede |
| **Healthy Service Restart** | `-0.20` per svc | Prematurely restarts healthy dependencies, causing avoidable customer drops |
| **Action Looping** | `-0.15` | Submitting the exact duplicate action consecutively |
| **Excess Step Budget** | `-0.05` per step | Incident response latency incurs business cost |
| **False Positive Affected Service** | `-0.03` each | Misidentifying healthy services as victims |

---

## 💻 Mock Terminal & Command Execution

For the Hard task, the environment includes a deterministic mock shell with realistic stdout/stderr outputs and live side-effects on infrastructure:

```text
 ┌─────────────────────────────────────────────────────────────────────────────────────────────┐
 │                         SUPPORTED TERMINAL COMMANDS REFERENCE                               │
 ├──────────────┬─────────────────────────────────────────────────┬────────────────────────────┤
 │ Command      │ Supported Arguments / Syntax                    │ Simulated State Effect     │
 ├──────────────┼─────────────────────────────────────────────────┼────────────────────────────┤
 │ redis-cli    │ CONFIG SET maxmemory-policy <policy>            │ Updates eviction policy    │
 │              │ CONFIG SET maxmemory <size>                     │ Expands RAM ceiling        │
 │              │ CONFIG SET maxclients <int>                     │ Relieves connection limits │
 │              │ INFO [section]                                  │ Prints Redis statistics    │
 │              │ FLUSHALL / FLUSHDB                              │ ⚠️ Severe penalty applied  │
 ├──────────────┼─────────────────────────────────────────────────┼────────────────────────────┤
 │ kubectl      │ rollout restart deployment/<service>            │ Recycles degraded pods     │
 │              │ rollout undo deployment/<service>               │ Rolls back faulty deploy   │
 │              │ scale deployment/<svc> --replicas=<N>           │ Modifies replica pool      │
 │              │ get pods [-n <ns>]                              │ Lists cluster pods & state │
 │              │ describe <resource> <name>                      │ Shows K8s metadata         │
 │              │ logs <pod>                                      │ Inspects container logs    │
 ├──────────────┼─────────────────────────────────────────────────┼────────────────────────────┤
 │ systemctl    │ restart / status / reload <service>             │ Restarts host services     │
 ├──────────────┼─────────────────────────────────────────────────┼────────────────────────────┤
 │ Linux Core   │ top, df, free, ps, netstat, curl                │ Non-destructive inspection │
 └──────────────┴─────────────────────────────────────────────────┴────────────────────────────┘
```

---

## 🔌 API Endpoints Reference

The environment adheres to the [OpenEnv specification](https://openenv.org), exposing standard REST endpoints:

| Method | Endpoint | Description | Request Body | Response Model |
|:---:|---|---|---|---|
| `POST` | `/reset` | Initialize a new incident episode | `{"task_id": "easy"\|"medium"\|"hard", "seed": int}` | `Observation` |
| `POST` | `/step` | Execute an action (diagnose, query, or shell command) | `Action` | `StepResult` |
| `GET` | `/state` | Retrieve full environment telemetry & infrastructure state | *(None)* | `EnvironmentState` |
| `GET` | `/tasks` | List all available evaluation tasks and metadata | *(None)* | `List[TaskInfo]` |
| `GET` | `/openenv` | OpenEnv manifest & specification descriptor | *(None)* | `Dict[str, Any]` |
| `POST` | `/validate`| Pre-flight syntax validation of an action before stepping | `{"action": Action}` | `{"valid": bool, "errors": [...]}` |
| `GET` | `/health` | Server liveness & readiness check | *(None)* | `{"status": "ok", "version": "1.0.0"}` |

---

## 🚀 Quick Start Guide

### Run Locally

```bash
# Clone the repository
git clone https://github.com/your-org/sre-incident-response-env.git
cd sre-incident-response-env

# Install dependencies
pip install -r requirements.txt

# Start the environment server (port 7860)
uvicorn main:app --host 0.0.0.0 --port 7860

# Or run using any configured CLI alias:
serve    # or: server, start, app
```

### Docker Container

```bash
# Build the Docker image
docker build -t sre-env .

# Run the container
docker run -d -p 7860:7860 --name sre-simulation sre-env

# Test server health
curl http://localhost:7860/health
```

### Running the Baseline Agent (Inference)

The repository includes a ready-to-use LLM baseline agent (`inference.py`) supporting any OpenAI-compatible API or the Hugging Face Router:

```bash
# Configure API keys and endpoints
export ENV_URL=http://localhost:7860
export API_BASE_URL=https://router.huggingface.co/v1
export HF_TOKEN=hf_your_huggingface_token
export MODEL_NAME=Qwen/Qwen2.5-7B-Instruct

# Or use OpenAI directly:
# export API_BASE_URL=https://api.openai.com/v1
# export HF_TOKEN=sk-your-openai-key
# export MODEL_NAME=gpt-4o

# Execute baseline evaluation
python inference.py
```

### Interactive cURL Walkthrough

#### 1. Start an Incident Episode (Hard task, Seed 0)
```bash
curl -X POST http://localhost:7860/reset \
  -H "Content-Type: application/json" \
  -d '{"task_id": "hard", "seed": 0}'
```

#### 2. Query the Dependency Graph
```bash
curl -X POST http://localhost:7860/step \
  -H "Content-Type: application/json" \
  -d '{"action_type": "query_dependency_graph"}'
```

#### 3. Submit Root Cause Diagnosis
```bash
curl -X POST http://localhost:7860/step \
  -H "Content-Type: application/json" \
  -d '{
    "action_type": "diagnose",
    "root_cause_service": "redis-cache",
    "root_cause_category": "memory_exhaustion_wrong_eviction_policy",
    "affected_services": ["database-primary", "api-gateway", "auth-service", "user-service"],
    "severity": "critical",
    "cascade_path": ["redis-cache", "api-gateway", "auth-service", "user-service", "database-primary"]
  }'
```

#### 4. Execute Remediation Commands
```bash
curl -X POST http://localhost:7860/step \
  -H "Content-Type: application/json" \
  -d '{
    "action_type": "execute_fix",
    "commands": [
      "redis-cli CONFIG SET maxmemory-policy allkeys-lru",
      "redis-cli CONFIG SET maxmemory 2gb",
      "kubectl rollout restart deployment/api-gateway"
    ],
    "expected_outcome": "redis_eviction_enabled_gateway_recovered"
  }'
```

#### 5. Check Current Episode State
```bash
curl http://localhost:7860/state
```

---

## 📁 Repository Structure

```text
sre-incident-response-env/
├── Dockerfile                  # Container build with Python 3.11 & dependencies
├── openenv.yaml                # OpenEnv environment descriptor & metadata
├── pyproject.toml              # Package config and CLI script entry points
├── requirements.txt            # Python dependencies (FastAPI, Pydantic, etc.)
├── main.py                     # FastAPI application & OpenEnv REST endpoints
├── inference.py                # LLM baseline agent runner (OpenAI / HuggingFace)
│
├── environment/                # OpenEnv Core Engine
│   ├── core.py                 # SREEnvironment step/reset orchestration
│   ├── models.py               # Pydantic v2 schemas for Actions, Alerts, Metrics
│   ├── episode.py              # Step tracking, episode termination & history
│   └── reward.py               # Grader dispatch & reward accumulator
│
├── simulator/                  # In-Memory Infrastructure Simulation
│   ├── infrastructure.py       # 9-service mesh state & dependency graph
│   ├── metrics.py              # Golden signals metrics generator
│   ├── logs.py                 # Structured application log generator
│   ├── alerts.py               # PagerDuty alert generator & threshold checks
│   └── commands.py             # Mock shell executor (kubectl, redis-cli, systemctl)
│
├── graders/                    # 100% Deterministic Graders
│   ├── base_grader.py          # Shared reward & penalty calculation logic
│   ├── easy_grader.py          # Easy scenario scoring logic
│   ├── medium_grader.py        # Cascading failure & blast radius scoring
│   └── hard_grader.py          # Multi-signal diagnosis & fix recovery scoring
│
├── tasks/                      # Scenario Builders
│   ├── easy.py                 # 20 clean single-point failure scenarios
│   ├── medium.py               # 20 cascading failure scenarios
│   ├── hard.py                 # 20 multi-signal active fix scenarios
│   └── scenarios/              # Real-world scenario library
│       ├── cache_failures.py   # Redis OOM, eviction, & maxclients incidents
│       ├── cascades.py         # NullPointer deploys, timeouts, cascading 5xx
│       └── db_failures.py      # PostgreSQL pool exhaustion, replica lag, disk full
│
├── server/                     # CLI Entry Point
│   └── app.py                  # OpenEnv CLI launcher (serve, server, start, app)
└── tests/
    └── test_integration.py     # End-to-end integration test suite
```

---

<div align="center">
  <sub>Built for the OpenEnv evaluation ecosystem. Distributed under the MIT License.</sub>
</div>
