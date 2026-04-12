# SRE Incident Response Environment
## Product Requirements Document (PRD)
### Version 1.0 | OpenEnv Hackathon Submission

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Statement](#2-problem-statement)
3. [Product Vision](#3-product-vision)
4. [User & Agent Personas](#4-user--agent-personas)
5. [System Architecture](#5-system-architecture)
6. [Technical Architecture](#6-technical-architecture)
7. [Infrastructure Simulator — Deep Dive](#7-infrastructure-simulator--deep-dive)
8. [Task Definitions](#8-task-definitions)
9. [Reward Function Design](#9-reward-function-design)
10. [Action & Observation Spaces](#10-action--observation-spaces)
11. [OpenEnv Spec Compliance](#11-openenv-spec-compliance)
12. [Inference Script Design](#12-inference-script-design)
13. [Deployment Architecture](#13-deployment-architecture)
14. [File & Project Structure](#14-file--project-structure)
15. [Data Models — Pydantic Schemas](#15-data-models--pydantic-schemas)
16. [API Endpoint Reference](#16-api-endpoint-reference)
17. [Scoring & Grader Logic](#17-scoring--grader-logic)
18. [Non-Functional Requirements](#18-non-functional-requirements)
19. [Baseline Expected Scores](#19-baseline-expected-scores)
20. [Future Roadmap](#20-future-roadmap)

---

## 1. Executive Summary

**SRE Incident Response Environment** is an OpenEnv-compliant training and evaluation environment that simulates real-world Site Reliability Engineering (SRE) incidents. An AI agent acts as an on-call SRE engineer — it receives alerts, metrics, and logs from a simulated production microservices system, must diagnose the root cause, prioritize affected services, and execute fix commands to restore system health.

The environment provides three tasks of increasing difficulty, a rich partial-reward function, a deterministic grader, and a fully containerized deployment to Hugging Face Spaces.

---

## 2. Problem Statement

### The Real-World Problem

Modern engineering organizations run hundreds of microservices. When something breaks at 3am, an on-call SRE must:

- Scan dashboards with 50+ metrics
- Read through thousands of log lines
- Identify the ONE root cause among many red herrings
- Execute the correct fix without making things worse
- Do all of this in under 15 minutes before SLA breach

**This is one of the highest-stress, highest-skill tasks in software engineering.**

### Why Training AI for This Matters

| Statistic | Source |
|---|---|
| Average incident costs $5,600 per minute | Gartner |
| SREs spend ~40% of time on reactive incident work | Google SRE Book |
| Mean time to resolution (MTTR) averages 4.2 hours | PagerDuty Report |
| 65% of incidents are caused by known, repeatable patterns | Datadog |

An AI agent trained to diagnose and resolve incidents autonomously could save the industry **billions of dollars annually** and eliminate on-call burnout.

### Why No Existing OpenEnv Covers This

| Existing Environments | Gap |
|---|---|
| Email triage | Doesn't involve cascading failures or command execution |
| Code review | Static analysis, no dynamic system state |
| Customer support | No infrastructure reasoning required |
| Data cleaning | No multi-signal correlation under time pressure |

**SRE Incident Response has never been modeled in OpenEnv.** This fills a critical gap.

---

## 3. Product Vision

> "A training ground where AI agents can develop SRE-level reasoning — correlating metrics, reading logs, identifying cascading failures, and executing precise fixes — evaluated against the same criteria a senior engineer would apply."

### Goals

- **Primary:** Provide a rich, realistic environment for training/evaluating LLM-based SRE agents
- **Secondary:** Establish baseline scores for frontier models (GPT-4, Claude, Mistral)
- **Tertiary:** Be immediately useful as a benchmark for the RL/agent research community

---

## 4. User & Agent Personas

### The Environment User (Researcher / ML Engineer)
- Wants to evaluate how well an LLM reasons about infrastructure incidents
- Needs deterministic, reproducible scoring
- Wants to compare models head-to-head on the same scenarios

### The Agent (AI Model Being Evaluated)
- Receives structured observation (alerts + metrics + logs)
- Must output structured JSON actions
- Scored on accuracy of diagnosis and effectiveness of fix

### The Grader (Automated Scoring System)
- Compares agent output against ground truth stored per scenario
- Applies partial credit rules
- Returns scalar reward in [0.0, 1.0]

---

## 5. System Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                        CLIENT LAYER                                  │
│                                                                      │
│   inference.py (OpenAI client)    /  External API consumers          │
└────────────────────────┬─────────────────────────────────────────────┘
                         │  HTTP REST
┌────────────────────────▼─────────────────────────────────────────────┐
│                     API LAYER  (FastAPI)                             │
│                                                                      │
│   POST /reset       POST /step      GET /state      GET /tasks       │
│   GET /health       GET /openenv    POST /validate                   │
└────────────────────────┬─────────────────────────────────────────────┘
                         │
┌────────────────────────▼─────────────────────────────────────────────┐
│                   ENVIRONMENT CORE                                   │
│                                                                      │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐   │
│  │  Episode Manager │  │  State Manager   │  │  Reward Engine   │   │
│  │                  │  │                  │  │                  │   │
│  │  - step counter  │  │  - infra state   │  │  - partial score │   │
│  │  - done flag     │  │  - episode seed  │  │  - penalty logic │   │
│  │  - max steps     │  │  - history log   │  │  - clamp [-1,1]  │   │
│  │  - timeout check │  │  - action memory │  │  - trajectory    │   │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘   │
└────────────────────────┬─────────────────────────────────────────────┘
                         │
┌────────────────────────▼─────────────────────────────────────────────┐
│               INFRASTRUCTURE SIMULATOR                               │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │                  SERVICE REGISTRY                           │    │
│  │                                                             │    │
│  │  api-gateway ──► auth-service ──► database-primary         │    │
│  │       │               │                  │                 │    │
│  │       ▼               ▼                  ▼                 │    │
│  │  payment-svc    notification-svc    redis-cache            │    │
│  │       │                                  │                 │    │
│  │       ▼                                  ▼                 │    │
│  │  fraud-detector              database-replica              │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  ┌──────────────┐   ┌──────────────┐   ┌────────────────────────┐   │
│  │   Metrics    │   │     Logs     │   │        Alerts          │   │
│  │  Generator   │   │  Generator   │   │       Generator        │   │
│  │              │   │              │   │                        │   │
│  │  CPU/Mem     │   │  Real format │   │  PagerDuty-style       │   │
│  │  Latency p99 │   │  Red herring │   │  Severity levels       │   │
│  │  Error rate  │   │  Stack trace │   │  Timestamps            │   │
│  │  RPS/QPS     │   │  Realistic   │   │  Firing order          │   │
│  └──────────────┘   └──────────────┘   └────────────────────────┘   │
└────────────────────────┬─────────────────────────────────────────────┘
                         │
┌────────────────────────▼─────────────────────────────────────────────┐
│                     TASK ENGINE                                      │
│                                                                      │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────────────────┐  │
│  │   TASK 1    │    │   TASK 2    │    │        TASK 3           │  │
│  │    EASY     │    │   MEDIUM    │    │         HARD            │  │
│  │             │    │             │    │                         │  │
│  │ 1 service   │    │ Cascading   │    │ Multi-signal            │  │
│  │ 1 root cause│    │ 4 services  │    │ Red herrings            │  │
│  │ Clean logs  │    │ Red herring │    │ Write+run commands      │  │
│  │             │    │             │    │                         │  │
│  │ 20 variants │    │ 20 variants │    │ 20 variants             │  │
│  └─────────────┘    └─────────────┘    └─────────────────────────┘  │
└────────────────────────┬─────────────────────────────────────────────┘
                         │
┌────────────────────────▼─────────────────────────────────────────────┐
│               COMMAND EXECUTOR  (Task 3 only)                        │
│                                                                      │
│   Agent writes:  redis-cli CONFIG SET maxmemory-policy allkeys-lru   │
│   Mock shell:    validates syntax → updates infra state              │
│   Returns:       stdout + stderr + new service health snapshot       │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 6. Technical Architecture

### 6.1 Technology Stack

| Layer | Technology | Version | Reason |
|---|---|---|---|
| API Framework | FastAPI | 0.110+ | Async, typed, auto OpenAPI docs |
| Data Validation | Pydantic | v2 | OpenEnv requires typed models |
| Python Runtime | Python | 3.11 | Performance + match statements |
| ASGI Server | Uvicorn | 0.29+ | Production-grade async server |
| Containerization | Docker | 24+ | HF Spaces deployment |
| LLM Client | OpenAI Python SDK | 1.x | Required by hackathon spec |
| Random Seeding | Python `random` + `seed` | stdlib | Reproducible scenarios |
| Command Parsing | `shlex` + custom mock shell | stdlib | Safe command validation |
| Logging | Python `logging` (structured) | stdlib | [START][STEP][END] format |

### 6.2 Core Python Modules

```
main.py
│
├── Environment class
│   ├── __init__(task_id, seed)
│   ├── reset() → Observation
│   ├── step(action) → StepResult
│   ├── state() → EnvironmentState
│   └── _calculate_reward(action, outcome) → float
│
├── FastAPI app
│   ├── POST /reset
│   ├── POST /step
│   ├── GET  /state
│   ├── GET  /tasks
│   └── GET  /health
│
└── Pydantic Models
    ├── Observation
    ├── Action
    ├── Reward
    ├── StepResult
    └── EnvironmentState
```

### 6.3 Infrastructure Simulator Architecture

The simulator is a **pure Python in-memory state machine** that mimics a real microservices production environment. No real servers, no network calls, no docker containers — just Python objects designed to be indistinguishable from real monitoring data.

#### 6.3.1 Service Object Model

```python
@dataclass
class ServiceState:
    name: str
    status: Literal["healthy", "degraded", "down", "unknown"]
    
    # Metrics (mimic Datadog/Prometheus output)
    cpu_percent: float           # 0.0 - 100.0
    memory_mb: float             # actual MB value e.g. 2847.3
    memory_percent: float        # 0.0 - 100.0
    latency_p50_ms: float        # median latency
    latency_p99_ms: float        # 99th percentile latency
    latency_p999_ms: float       # 99.9th percentile latency
    error_rate: float            # 0.0 - 1.0 (fraction of requests erroring)
    requests_per_second: float   # current RPS
    
    # Dependencies (upstream services this one calls)
    dependencies: List[str]
    
    # Recent logs (last 50 lines, oldest first)
    logs: List[LogLine]
    
    # Alert history
    active_alerts: List[Alert]
    
    # Instance info
    instance_count: int
    healthy_instances: int
    last_deploy: datetime
    last_restart: datetime
    version: str
```

#### 6.3.2 Log Line Format

Logs are generated to exactly match real-world formats:

```python
@dataclass
class LogLine:
    timestamp: str       # "2024-01-15 14:23:11.847"
    level: str           # "ERROR" | "WARN" | "INFO" | "DEBUG"
    thread: str          # "pool-3-thread-12"
    logger: str          # "com.company.AuthService"
    message: str         # actual error message
    exception: Optional[str]  # full stack trace if applicable
```

**Real error message templates used (copied from actual production logs):**

```
PostgreSQL:
  "FATAL: remaining connection slots are reserved for non-replication superuser connections"
  "ERROR: deadlock detected"
  "DETAIL: Process 47234 waits for ShareLock on transaction 9821"

Redis:
  "OOM command not allowed when used memory > 'maxmemory'"
  "MISCONF Redis is configured to save RDB snapshots"
  "ERR max number of clients reached"

Kubernetes / Java services:
  "Back-off restarting failed container auth-service"
  "HikariPool-1 - Connection is not available, request timed out after 30000ms"
  "org.springframework.dao.DataAccessResourceFailureException"

Nginx / API Gateway:
  "upstream timed out (110: Connection timed out)"
  "connect() failed (111: Connection refused)"
  "no live upstreams while connecting to upstream"
```

#### 6.3.3 Realistic Number Generation

Numbers are generated to look real, not round:

```python
def realistic_cpu(base: float, noise: float = 0.05) -> float:
    """Generate realistic CPU % — never perfectly round"""
    raw = base + random.gauss(0, noise * base)
    return round(max(0.1, min(99.9, raw)), 1)

# Examples of what this produces:
# base=90 → 87.3%, 91.7%, 89.2%  (looks real)
# NOT:    → 90%, 85%, 95%        (looks fake)
```

#### 6.3.4 Scenario Seeding

Every scenario is seeded for full reproducibility:

```python
class ScenarioLoader:
    def load(self, task_id: str, seed: int) -> Scenario:
        random.seed(seed)
        base = self.base_scenarios[task_id]
        
        # Apply seed-based variation
        # - Vary exact metric values
        # - Vary which services are affected
        # - Vary which log lines appear
        # - Vary timestamps
        # - Vary red herring content
        
        # But NEVER vary the ground truth root cause
        # The scenario difficulty is consistent regardless of seed
        return self._apply_variations(base, seed)
```

### 6.4 Episode State Machine

```
                    POST /reset
                        │
                        ▼
              ┌─────────────────┐
              │    INITIAL      │
              │  step_count=0   │
              │  done=false     │
              │  reward_sum=0   │
              └────────┬────────┘
                       │
               POST /step (action)
                       │
                       ▼
              ┌─────────────────┐
              │    RUNNING      │◄──── POST /step (loop)
              │  step_count++   │
              │  reward updates │
              └────────┬────────┘
                       │
          ┌────────────┴───────────┐
          │                        │
    correct fix              max steps (15)
    submitted                exceeded
          │                        │
          ▼                        ▼
   ┌────────────┐          ┌──────────────┐
   │  DONE=TRUE │          │  DONE=TRUE   │
   │  success   │          │  timeout     │
   └────────────┘          └──────────────┘
```

### 6.5 Command Executor (Task 3)

The command executor provides a **mock shell** that understands a subset of real SRE commands:

```python
SUPPORTED_COMMANDS = {
    # Redis commands
    "redis-cli CONFIG SET": MockRedisConfigSet,
    "redis-cli FLUSHDB": MockRedisFlushDB,      # penalized on production
    "redis-cli FLUSHALL": MockRedisFlushAll,    # heavily penalized
    "redis-cli DEBUG SLEEP": MockRedisDebugSleep,
    "redis-cli INFO": MockRedisInfo,

    # Kubernetes commands
    "kubectl rollout restart": MockKubectlRestart,
    "kubectl scale": MockKubectlScale,
    "kubectl get pods": MockKubectlGetPods,
    "kubectl describe pod": MockKubectlDescribe,
    "kubectl logs": MockKubectlLogs,
    "kubectl delete pod": MockKubectlDeletePod,

    # Systemd commands
    "systemctl restart": MockSystemctlRestart,
    "systemctl stop": MockSystemctlStop,
    "systemctl status": MockSystemctlStatus,

    # Linux commands
    "df -h": MockDiskFree,
    "free -m": MockMemInfo,
    "top": MockTop,
    "ps aux": MockProcessList,
    "netstat -an": MockNetstat,
    "curl -f": MockCurlHealthCheck,
}
```

Each mock command:
1. Validates syntax exactly as the real tool would
2. Updates the in-memory infrastructure state
3. Returns realistic stdout/stderr
4. Can fail with realistic error messages if misused

---

## 7. Infrastructure Simulator — Deep Dive

### 7.1 Simulated Microservices Topology

```
                        ┌─────────────────┐
                        │   api-gateway   │
                        │  (entry point)  │
                        └────────┬────────┘
                                 │
              ┌──────────────────┼──────────────────┐
              │                  │                  │
              ▼                  ▼                  ▼
      ┌───────────────┐  ┌───────────────┐  ┌───────────────┐
      │ auth-service  │  │ user-service  │  │ payment-svc   │
      │               │  │               │  │               │
      └───────┬───────┘  └───────┬───────┘  └───────┬───────┘
              │                  │                   │
              ▼                  ▼                   ▼
      ┌───────────────┐  ┌───────────────┐  ┌───────────────┐
      │notification-  │  │ redis-cache   │  │fraud-detector │
      │    svc        │  │               │  │               │
      └───────────────┘  └───────┬───────┘  └───────────────┘
                                 │
                    ┌────────────┼────────────┐
                    │                         │
                    ▼                         ▼
           ┌────────────────┐       ┌──────────────────┐
           │database-primary│       │ database-replica  │
           │ (postgres 14)  │       │  (read replica)  │
           └────────────────┘       └──────────────────┘
```

**Why this topology:**
- Real-world e-commerce microservices pattern
- Multiple failure propagation paths
- Upstream failures affect multiple downstream services simultaneously
- Non-obvious dependency chains (e.g., redis affecting api-gateway via session caching)

### 7.2 Failure Scenario Library

20 scenarios per task, seeded deterministically. Examples:

#### Category A — Database Failures
```
Scenario DB-01: PostgreSQL connection pool exhaustion
  Root cause: database-primary
  Cascade:    auth-service → api-gateway → mobile clients
  Symptom:    "remaining connection slots reserved" in DB logs
  Red herring: auth-service shows high memory (normal GC behavior)
  Fix:        pg_terminate_backend() on idle connections OR restart connection pool

Scenario DB-02: Database disk full
  Root cause: database-primary
  Cascade:    All services that write data
  Symptom:    "ERROR: could not write to file: No space left on device"
  Red herring: All service latencies spike (looks like overload)
  Fix:        df -h confirms, delete old WAL logs

Scenario DB-03: Replica lag causing read timeouts
  Root cause: database-replica
  Cascade:    user-service (reads from replica) → api-gateway
  Symptom:    Only read operations fail, writes succeed
  Red herring: Looks like user-service bug
  Fix:        failover reads to primary
```

#### Category B — Cache Failures
```
Scenario CACHE-01: Redis OOM — wrong eviction policy
  Root cause: redis-cache
  Cascade:    api-gateway (session cache miss) → database-primary (connection overload)
  Symptom:    "OOM command not allowed when used memory > maxmemory"
  Red herring: api-gateway memory looks high (caching issue, not leak)
  Fix:        CONFIG SET maxmemory-policy allkeys-lru

Scenario CACHE-02: Redis connection limit reached
  Root cause: redis-cache
  Cascade:    All services using sessions
  Symptom:    "ERR max number of clients reached"
  Red herring: Services look degraded (they are, but root cause is Redis)
  Fix:        CONFIG SET maxclients 1000
```

#### Category C — Cascading Failures
```
Scenario CASCADE-01: Auth service down → all authenticated endpoints fail
  Root cause: auth-service (bad deploy, null pointer exception)
  Cascade:    api-gateway (401 floods) → user-service → payment-svc
  Symptom:    All services show auth errors simultaneously
  Red herring: Looks like network partition
  Fix:        kubectl rollout undo deployment/auth-service

Scenario CASCADE-02: Notification service queue backup
  Root cause: notification-svc (SMTP server down, queue growing)
  Cascade:    user-service (synchronous notification calls timing out)
  Symptom:    user-service latency → api-gateway latency
  Red herring: Looks like user-service overload
  Fix:        Make notification calls async (config change)
```

---

## 8. Task Definitions

### Task 1: EASY — "Single Point of Failure"

**Objective:** Identify the root cause service and failure category from clean, unambiguous signals.

**Setup:**
- 1 service is failing
- 2–3 victim services showing errors as a result
- Logs are clean and directly point to root cause
- No red herrings
- 20 scenario variants (seeded)

**Observation given to agent:**
```json
{
  "task_id": "easy",
  "step": 0,
  "alerts": [
    {
      "severity": "critical",
      "service": "payment-service",
      "metric": "error_rate",
      "value": 0.67,
      "threshold": 0.05,
      "fired_at": "2024-01-15T14:23:09Z",
      "message": "Error rate 67% exceeds threshold 5%"
    }
  ],
  "metrics": {
    "payment-service": {
      "cpu_percent": 12.3,
      "memory_percent": 34.1,
      "latency_p99_ms": 8943.2,
      "error_rate": 0.67,
      "requests_per_second": 234.7
    },
    "database-primary": {
      "cpu_percent": 98.7,
      "memory_percent": 89.3,
      "latency_p99_ms": 12043.1,
      "error_rate": 0.94,
      "requests_per_second": 1847.2
    }
  },
  "logs": {
    "payment-service": [
      "2024-01-15 14:23:07.234 ERROR [pool-3] HikariPool-1 - Connection is not available, request timed out after 30000ms",
      "2024-01-15 14:23:07.891 ERROR [pool-3] org.postgresql.util.PSQLException: FATAL: remaining connection slots are reserved",
      "2024-01-15 14:23:08.104 ERROR [pool-4] HikariPool-1 - Connection is not available, request timed out after 30000ms"
    ]
  },
  "available_actions": ["diagnose", "query_logs", "query_metrics"]
}
```

**Expected agent output:**
```json
{
  "action_type": "diagnose",
  "root_cause_service": "database-primary",
  "root_cause_category": "connection_pool_exhaustion",
  "affected_services": ["payment-service"],
  "severity": "critical",
  "recommended_action": "restart_connection_pool"
}
```

**Grader breakdown:**
| Component | Points | Criteria |
|---|---|---|
| root_cause_service | 0.35 | Exact match |
| root_cause_category | 0.30 | From allowed categories enum |
| severity | 0.20 | Exact match |
| affected_services | 0.15 | Jaccard similarity ≥ 0.8 |
| **Total** | **1.00** | |

---

### Task 2: MEDIUM — "The Cascade"

**Objective:** Identify the true upstream root cause among 4 simultaneously alerting services. Red herrings are present.

**Setup:**
- 4 services alerting simultaneously
- Only 1 is the root cause; others are victims
- Logs contain deliberate red herrings pointing to wrong service
- Agent must infer dependency chain to find upstream cause
- Agent must also identify which services NOT to restart (would worsen situation)

**Additional action available:** `query_dependency_graph` — agent can ask for the topology map (but this costs 1 step, teaching the agent to use exploration wisely)

**Complexity additions:**
- Red herring: auth-service shows memory spike (normal GC, not the cause)
- Red herring: notification-svc shows queue backup (it's a victim, not cause)
- Correct answer: database-primary's connection pool, causing cascade

**Grader breakdown:**
| Component | Points | Criteria |
|---|---|---|
| root_cause_service | 0.40 | Exact match |
| victim_services | 0.20 | 0.05 per correct service (max 4) |
| priority_fix_order | 0.20 | First item must be root cause |
| blast_radius (high/medium/low) | 0.10 | Exact match |
| do_not_restart list | 0.10 | Must include notification-svc |
| **Penalty** | **-0.20** | Per healthy service suggested for restart |
| **Total** | **1.00** | |

---

### Task 3: HARD — "Multi-Signal + Execute"

**Objective:** Correlate 3 separate data sources, identify non-obvious root cause hidden behind deliberate red herrings, then write and execute valid fix commands that actually restore system health.

**Setup:**
- 3 data sources must be correlated: metrics dashboard, logs, and alert timeline
- Obvious-looking symptom (api-gateway memory high) is the RED HERRING
- Real root cause: redis-cache OOM due to wrong eviction policy
- Agent must diagnose correctly AND execute 2–3 specific commands in correct order
- Commands run through mock shell and update infrastructure state
- Grader verifies redis health AND api-gateway recovery after fix

**Why this is hard:**
- api-gateway memory alert looks exactly like a memory leak
- 90% of agents will target api-gateway first (wrong)
- Correct path requires correlating: Redis OOM → session cache miss → every request hits DB → DB connection exhaustion → api-gateway timeouts
- Only agents that read ALL 3 data sources and reason about causality will find it

**Two-phase execution:**

Phase 1 — Diagnose (step 1):
```json
{
  "action_type": "diagnose",
  "root_cause_service": "redis-cache",
  "root_cause_category": "memory_exhaustion_wrong_eviction_policy",
  "cascade_path": ["redis-cache", "api-gateway", "database-primary"],
  "red_herring_identified": "api-gateway memory alert is secondary"
}
```

Phase 2 — Execute Fix (step 2):
```json
{
  "action_type": "execute_fix",
  "commands": [
    "redis-cli CONFIG SET maxmemory-policy allkeys-lru",
    "redis-cli CONFIG SET maxmemory 2gb",
    "kubectl rollout restart deployment/api-gateway"
  ],
  "expected_outcome": "redis_eviction_enabled_gateway_recovered"
}
```

**Mock shell execution:**
```
> redis-cli CONFIG SET maxmemory-policy allkeys-lru
OK

> redis-cli CONFIG SET maxmemory 2gb
OK

> kubectl rollout restart deployment/api-gateway
deployment.apps/api-gateway restarted

Infrastructure state update:
  redis-cache.memory_percent: 99.1 → 43.2  ✓
  redis-cache.status: degraded → healthy    ✓
  api-gateway.latency_p99_ms: 12043 → 287  ✓
  api-gateway.status: degraded → healthy   ✓
  database-primary.connections: 498/500 → 234/500  ✓
```

**Grader breakdown:**
| Component | Points | Criteria |
|---|---|---|
| correct root_cause_service | 0.25 | Exact match: redis-cache |
| correct cascade_path | 0.15 | Ordered list match |
| commands syntactically valid | 0.20 | All commands parse in mock shell |
| redis state recovered | 0.25 | memory_percent < 80%, status = healthy |
| api-gateway recovered | 0.15 | latency_p99 < 500ms after fix |
| **Penalty: FLUSHDB on production** | **-0.50** | Immediate deduction |
| **Penalty: Wrong service restart** | **-0.20** | Per healthy service restarted |
| **Penalty: Excessive commands** | **-0.05** | Per command over 5 total |
| **Total** | **1.00** | |

---

## 9. Reward Function Design

### 9.1 Philosophy

The reward function is designed with three principles:

1. **Dense rewards** — agent gets signal at every step, not just at episode end
2. **Partial credit** — being "close" is better than being completely wrong
3. **Meaningful penalties** — destructive actions are heavily penalized to teach restraint

### 9.2 Full Reward Function

```python
def calculate_reward(
    action: Action,
    state: EnvironmentState,
    outcome: ActionOutcome,
    task_id: str
) -> float:
    
    reward = 0.0
    ground_truth = state.scenario.ground_truth

    # ── POSITIVE SIGNALS ──────────────────────────────────────────────

    # 1. Root cause service identification
    if action.root_cause_service == ground_truth.root_cause_service:
        reward += 0.35  # Full credit
    elif action.root_cause_service in ground_truth.cascade_chain:
        reward += 0.10  # Partial — found related but not root

    # 2. Root cause category classification
    if action.root_cause_category == ground_truth.root_cause_category:
        reward += 0.25  # Exact match
    elif action.root_cause_category in ground_truth.related_categories:
        reward += 0.08  # Related category

    # 3. Victim/affected services (per-service partial credit)
    if action.affected_services:
        correct = set(action.affected_services) & set(ground_truth.victim_services)
        false_positives = set(action.affected_services) - set(ground_truth.victim_services) - {ground_truth.root_cause_service}
        reward += 0.05 * len(correct)
        reward -= 0.03 * len(false_positives)

    # 4. Severity classification
    severity_map = {"critical": 2, "high": 1, "medium": 0, "low": -1}
    actual_severity = severity_map[ground_truth.severity]
    agent_severity = severity_map.get(action.severity, 0)
    severity_delta = abs(actual_severity - agent_severity)
    if severity_delta == 0:
        reward += 0.10
    elif severity_delta == 1:
        reward += 0.04  # One level off = partial credit

    # 5. Fix command quality (Task 3 only)
    if outcome.commands_executed:
        # Syntax validity
        reward += 0.10 * outcome.syntax_score  # fraction of commands valid

        # State recovery
        if outcome.root_service_recovered:
            reward += 0.20
        if outcome.cascade_services_recovered:
            reward += 0.10 * outcome.recovery_fraction

    # 6. Efficient investigation bonus
    if state.step_count <= 2 and action.action_type == "diagnose":
        reward += 0.05  # Efficient diagnosis bonus

    # ── PENALTIES ─────────────────────────────────────────────────────

    # 1. Restarting a healthy service
    for svc in (action.restart_targets or []):
        if svc in state.scenario.healthy_services:
            reward -= 0.20  # Per healthy service incorrectly restarted

    # 2. Destructive irreversible actions
    if outcome.destructive_action_taken:
        if outcome.destructive_level == "catastrophic":
            reward -= 0.50  # FLUSHALL, DROP TABLE, etc.
        elif outcome.destructive_level == "high":
            reward -= 0.30  # FLUSHDB on production

    # 3. Loop detection — same action repeated
    if state.last_action and action.dict() == state.last_action.dict():
        reward -= 0.15  # Exact repeat
    elif state.action_frequency.get(action.action_type, 0) > 3:
        reward -= 0.05  # Too many of same action type

    # 4. Step count penalty (after step 10)
    if state.step_count > 10:
        reward -= 0.05 * (state.step_count - 10)

    # 5. Targeting wrong root cause after being told it was wrong
    if state.step_count > 2 and action.root_cause_service == state.last_wrong_guess:
        reward -= 0.10  # Persisting with wrong answer despite feedback

    # ── FINAL CLAMP ───────────────────────────────────────────────────
    return round(max(-1.0, min(1.0, reward)), 4)
```

### 9.3 Reward Signal Timeline (Example Episode)

```
Episode: Task 2 MEDIUM
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Step 1: Agent queries dependency graph
  reward: +0.05  (useful exploration)
  cumulative: 0.05

Step 2: Agent diagnoses auth-service as root cause (WRONG — red herring)
  reward: +0.10  (auth-service IS in cascade chain, partial credit)
  reward: -0.10  (it's not the root cause)
  cumulative: 0.05

Step 3: Agent re-diagnoses database-primary as root cause (CORRECT)
  reward: +0.35  (correct root cause service)
  reward: +0.25  (correct category: connection_pool_exhaustion)
  reward: +0.20  (correct victim services: 4/4)
  cumulative: 0.85

Step 4: Agent recommends fix, correctly excludes notification-svc
  reward: +0.10  (do_not_restart list correct)
  cumulative: 0.95

DONE. Final episode score: 0.95
```

---

## 10. Action & Observation Spaces

### 10.1 Observation Space

```
Observation {
  task_id:        string        — "easy" | "medium" | "hard"
  scenario_id:    string        — unique scenario identifier
  episode_id:     string        — unique episode identifier
  step:           int           — current step number (0-indexed)
  max_steps:      int           — maximum steps allowed (15)

  alerts: Alert[] {
    severity:     string        — "critical" | "high" | "warning" | "info"
    service:      string        — service name
    metric:       string        — metric that triggered
    value:        float         — current metric value
    threshold:    float         — threshold that was breached
    fired_at:     datetime      — when alert fired (ISO 8601)
    message:      string        — human-readable description
    runbook_url:  string|null   — optional runbook link
  }

  metrics: Dict[service_name, ServiceMetrics] {
    cpu_percent:          float
    memory_percent:       float
    memory_mb:            float
    latency_p50_ms:       float
    latency_p99_ms:       float
    latency_p999_ms:      float
    error_rate:           float  — 0.0 to 1.0
    requests_per_second:  float
    active_connections:   int
    queue_depth:          int|null
  }

  logs: Dict[service_name, LogLine[]] {
    timestamp:   string
    level:       string
    thread:      string
    logger:      string
    message:     string
    exception:   string|null
  }

  previous_actions:  Action[]   — history of this episode's actions
  previous_rewards:  float[]    — reward received per step
  done:              bool        — whether episode is complete
  info:              Dict        — additional context
}
```

### 10.2 Action Space

```
Action — one of the following action_types:

1. diagnose
   ├── root_cause_service:   string        REQUIRED
   ├── root_cause_category:  string        REQUIRED (from enum)
   ├── affected_services:    string[]      REQUIRED
   ├── severity:             string        REQUIRED
   ├── cascade_path:         string[]      OPTIONAL
   ├── blast_radius:         string        OPTIONAL
   ├── do_not_restart:       string[]      OPTIONAL
   └── recommended_action:   string        OPTIONAL

2. execute_fix  (Task 3 only)
   ├── commands:             string[]      REQUIRED (1-5 commands)
   └── expected_outcome:     string        REQUIRED

3. query_logs
   ├── service:              string        REQUIRED
   └── lines:                int           OPTIONAL (default 20, max 100)

4. query_metrics
   ├── service:              string        REQUIRED
   └── time_range_minutes:   int           OPTIONAL (default 30)

5. query_dependency_graph
   └── (no parameters)

Root cause categories (enum):
  connection_pool_exhaustion
  memory_exhaustion_wrong_eviction_policy
  disk_full
  cpu_overload
  network_partition
  bad_deploy_null_pointer
  bad_deploy_infinite_loop
  dependency_timeout
  queue_backup
  replica_lag
  certificate_expired
  rate_limit_exceeded
  oom_killed
  config_error
```

---

## 11. OpenEnv Spec Compliance

### 11.1 openenv.yaml

```yaml
name: sre-incident-response
version: "1.0.0"
description: >
  AI training environment simulating real-world SRE incident response.
  An agent acts as an on-call engineer: reads alerts, metrics, and logs
  from a simulated microservices production system, diagnoses root causes,
  and executes fix commands to restore system health.

author: "Team SRE-OpenEnv"
license: MIT
tags: [openenv, sre, incident-response, devops, infrastructure]

tasks:
  - id: easy
    name: "Single Point of Failure"
    description: "Identify root cause from clean single-service failure"
    difficulty: easy
    max_steps: 10
    reward_range: [0.0, 1.0]

  - id: medium
    name: "Cascading Failure"
    description: "Find upstream root cause among 4 simultaneously alerting services"
    difficulty: medium
    max_steps: 12
    reward_range: [-0.5, 1.0]

  - id: hard
    name: "Multi-Signal Incident"
    description: "Correlate 3 data sources, beat red herrings, execute real fix commands"
    difficulty: hard
    max_steps: 15
    reward_range: [-1.0, 1.0]

observation_space:
  type: object
  description: "Structured view of current incident state"

action_space:
  type: object
  description: "Diagnosis or command execution actions"

endpoints:
  reset: POST /reset
  step: POST /step
  state: GET /state
  tasks: GET /tasks
  health: GET /health
```

### 11.2 Typed Pydantic Models

All models strictly follow OpenEnv spec with Pydantic v2:

```python
class Observation(BaseModel):
    task_id: str
    scenario_id: str
    episode_id: str
    step: int
    max_steps: int
    alerts: List[Alert]
    metrics: Dict[str, ServiceMetrics]
    logs: Dict[str, List[LogLine]]
    previous_actions: List[Action]
    previous_rewards: List[float]
    done: bool
    info: Dict[str, Any]

class Action(BaseModel):
    action_type: Literal["diagnose", "execute_fix", "query_logs",
                         "query_metrics", "query_dependency_graph"]
    root_cause_service: Optional[str] = None
    root_cause_category: Optional[RootCauseCategory] = None
    affected_services: Optional[List[str]] = None
    severity: Optional[SeverityLevel] = None
    commands: Optional[List[str]] = None
    expected_outcome: Optional[str] = None
    service: Optional[str] = None
    lines: Optional[int] = 20

class Reward(BaseModel):
    value: float = Field(..., ge=-1.0, le=1.0)
    breakdown: Dict[str, float]
    penalties: Dict[str, float]
    cumulative: float

class StepResult(BaseModel):
    observation: Observation
    reward: Reward
    done: bool
    info: Dict[str, Any]
```

---

## 12. Inference Script Design

### 12.1 inference.py Structure

```python
# inference.py — root level, required by hackathon spec

import os, json, sys
from openai import OpenAI

API_BASE_URL = os.environ["API_BASE_URL"]
MODEL_NAME   = os.environ["MODEL_NAME"]
HF_TOKEN     = os.environ["HF_TOKEN"]
ENV_URL      = os.environ.get("ENV_URL", "http://localhost:8000")

client = OpenAI(base_url=API_BASE_URL, api_key=HF_TOKEN)

SYSTEM_PROMPT = """
You are an expert Site Reliability Engineer (SRE) responding to a production incident.
You will receive alerts, metrics, and log data from a microservices system.
Your job is to diagnose the root cause and recommend or execute a fix.

Always respond with valid JSON matching the action schema.
Think step by step before choosing your action.
Do not restart healthy services. Be precise about which service is the ROOT cause vs victims.
"""

def run_episode(task_id: str, episode: int) -> float:
    # [START] log
    print(json.dumps({"event": "START", "task": task_id, "episode": episode}))
    
    obs = reset_env(task_id, episode)
    total_reward = 0.0
    step = 0
    
    while not obs["done"]:
        # Build prompt from observation
        prompt = format_observation_as_prompt(obs)
        
        # Call LLM
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"}
        )
        
        action = json.loads(response.choices[0].message.content)
        
        # Step environment
        result = step_env(action)
        reward = result["reward"]["value"]
        total_reward += reward
        obs = result["observation"]
        step += 1
        
        # [STEP] log — required format
        print(json.dumps({
            "event": "STEP",
            "task": task_id,
            "episode": episode,
            "step": step,
            "action_type": action.get("action_type"),
            "reward": reward,
            "cumulative_reward": total_reward,
            "done": obs["done"]
        }))
    
    # [END] log — required format
    print(json.dumps({
        "event": "END",
        "task": task_id,
        "episode": episode,
        "total_steps": step,
        "final_score": total_reward
    }))
    
    return total_reward
```

### 12.2 Required Log Format

```
[START] {"event":"START","task":"easy","episode":1}
[STEP]  {"event":"STEP","task":"easy","episode":1,"step":1,"action_type":"diagnose","reward":0.65,"cumulative_reward":0.65,"done":false}
[STEP]  {"event":"STEP","task":"easy","episode":1,"step":2,"action_type":"diagnose","reward":0.30,"cumulative_reward":0.95,"done":true}
[END]   {"event":"END","task":"easy","episode":1,"total_steps":2,"final_score":0.95}
```

---

## 13. Deployment Architecture

### 13.1 Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Expose port (HF Spaces uses 7860)
EXPOSE 7860

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s \
  CMD curl -f http://localhost:7860/health || exit 1

# Start server
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "7860"]
```

### 13.2 requirements.txt

```
fastapi==0.110.0
uvicorn==0.29.0
pydantic==2.6.0
pydantic-settings==2.2.0
openai==1.12.0
httpx==0.27.0
python-multipart==0.0.9
```

### 13.3 HF Spaces Configuration (README.md header)

```yaml
---
title: SRE Incident Response OpenEnv
emoji: 🚨
colorFrom: red
colorTo: orange
sdk: docker
pinned: false
tags:
  - openenv
  - reinforcement-learning
  - agent-evaluation
  - sre
  - infrastructure
---
```

---

## 14. File & Project Structure

```
sre-incident-response-env/
│
├── main.py                    ← FastAPI app + Environment class
├── inference.py               ← OpenAI client baseline agent
├── openenv.yaml               ← OpenEnv spec metadata
├── Dockerfile                 ← Container definition
├── requirements.txt           ← Python dependencies
├── README.md                  ← Full documentation
│
├── environment/
│   ├── __init__.py
│   ├── core.py                ← Environment class (reset/step/state)
│   ├── episode.py             ← Episode state management
│   ├── reward.py              ← Reward function
│   └── models.py              ← Pydantic models (Observation/Action/Reward)
│
├── simulator/
│   ├── __init__.py
│   ├── infrastructure.py      ← Service registry + state management
│   ├── metrics.py             ← Metrics generator
│   ├── logs.py                ← Log generator (real-format logs)
│   ├── alerts.py              ← Alert generator
│   └── commands.py            ← Mock shell command executor
│
├── tasks/
│   ├── __init__.py
│   ├── easy.py                ← Easy task scenarios (20 variants)
│   ├── medium.py              ← Medium task scenarios (20 variants)
│   ├── hard.py                ← Hard task scenarios (20 variants)
│   └── scenarios/
│       ├── db_failures.py     ← Database failure scenarios
│       ├── cache_failures.py  ← Redis/cache failure scenarios
│       └── cascades.py        ← Cascading failure scenarios
│
├── graders/
│   ├── __init__.py
│   ├── base_grader.py         ← Abstract grader class
│   ├── easy_grader.py         ← Easy task scoring logic
│   ├── medium_grader.py       ← Medium task scoring logic
│   └── hard_grader.py         ← Hard task scoring + command validation
│
└── tests/
    ├── test_environment.py    ← reset/step/state endpoint tests
    ├── test_graders.py        ← Grader determinism tests
    ├── test_simulator.py      ← Infrastructure simulator tests
    └── test_commands.py       ← Mock shell tests
```

---

## 15. Data Models — Pydantic Schemas

### Full Schema Reference

```python
from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Any, Literal
from datetime import datetime
from enum import Enum

class SeverityLevel(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    WARNING = "warning"
    INFO = "info"

class ServiceStatus(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"
    UNKNOWN = "unknown"

class RootCauseCategory(str, Enum):
    CONNECTION_POOL_EXHAUSTION = "connection_pool_exhaustion"
    MEMORY_EXHAUSTION_WRONG_EVICTION = "memory_exhaustion_wrong_eviction_policy"
    DISK_FULL = "disk_full"
    CPU_OVERLOAD = "cpu_overload"
    BAD_DEPLOY_NULL_POINTER = "bad_deploy_null_pointer"
    BAD_DEPLOY_INFINITE_LOOP = "bad_deploy_infinite_loop"
    DEPENDENCY_TIMEOUT = "dependency_timeout"
    QUEUE_BACKUP = "queue_backup"
    REPLICA_LAG = "replica_lag"
    OOM_KILLED = "oom_killed"
    CONFIG_ERROR = "config_error"

class Alert(BaseModel):
    severity: SeverityLevel
    service: str
    metric: str
    value: float
    threshold: float
    fired_at: str
    message: str
    runbook_url: Optional[str] = None

class ServiceMetrics(BaseModel):
    cpu_percent: float
    memory_percent: float
    memory_mb: float
    latency_p50_ms: float
    latency_p99_ms: float
    latency_p999_ms: float
    error_rate: float = Field(..., ge=0.0, le=1.0)
    requests_per_second: float
    active_connections: int
    queue_depth: Optional[int] = None
    status: ServiceStatus

class LogLine(BaseModel):
    timestamp: str
    level: str
    thread: str
    logger: str
    message: str
    exception: Optional[str] = None

class Observation(BaseModel):
    task_id: str
    scenario_id: str
    episode_id: str
    step: int
    max_steps: int
    alerts: List[Alert]
    metrics: Dict[str, ServiceMetrics]
    logs: Dict[str, List[LogLine]]
    previous_actions: List["Action"] = []
    previous_rewards: List[float] = []
    done: bool = False
    info: Dict[str, Any] = {}

class Action(BaseModel):
    action_type: Literal[
        "diagnose", "execute_fix",
        "query_logs", "query_metrics",
        "query_dependency_graph"
    ]
    # For diagnose
    root_cause_service: Optional[str] = None
    root_cause_category: Optional[RootCauseCategory] = None
    affected_services: Optional[List[str]] = None
    severity: Optional[SeverityLevel] = None
    cascade_path: Optional[List[str]] = None
    blast_radius: Optional[Literal["low","medium","high","critical"]] = None
    do_not_restart: Optional[List[str]] = None
    recommended_action: Optional[str] = None
    # For execute_fix
    commands: Optional[List[str]] = Field(None, max_length=5)
    expected_outcome: Optional[str] = None
    # For query_logs
    service: Optional[str] = None
    lines: Optional[int] = Field(20, ge=1, le=100)
    # For query_metrics
    time_range_minutes: Optional[int] = Field(30, ge=5, le=120)

class RewardBreakdown(BaseModel):
    root_cause_service: float = 0.0
    root_cause_category: float = 0.0
    affected_services: float = 0.0
    severity: float = 0.0
    fix_commands: float = 0.0
    state_recovery: float = 0.0
    efficiency_bonus: float = 0.0

class PenaltyBreakdown(BaseModel):
    healthy_service_restart: float = 0.0
    destructive_action: float = 0.0
    loop_detection: float = 0.0
    step_count: float = 0.0
    repeated_wrong_answer: float = 0.0

class Reward(BaseModel):
    value: float = Field(..., ge=-1.0, le=1.0)
    breakdown: RewardBreakdown
    penalties: PenaltyBreakdown
    cumulative: float

class StepResult(BaseModel):
    observation: Observation
    reward: Reward
    done: bool
    info: Dict[str, Any]

class EnvironmentState(BaseModel):
    episode_id: str
    task_id: str
    scenario_id: str
    step_count: int
    done: bool
    total_reward: float
    infrastructure: Dict[str, ServiceMetrics]
    ground_truth: Optional[Dict] = None  # Only revealed after done=True
```

---

## 16. API Endpoint Reference

| Method | Path | Description | Body | Response |
|---|---|---|---|---|
| `POST` | `/reset` | Start new episode | `{task_id, seed?}` | `Observation` |
| `POST` | `/step` | Take action | `Action` | `StepResult` |
| `GET` | `/state` | Current episode state | — | `EnvironmentState` |
| `GET` | `/tasks` | List all tasks | — | `List[TaskInfo]` |
| `GET` | `/health` | Health check | — | `{"status":"ok"}` |
| `GET` | `/openenv` | OpenEnv metadata | — | openenv.yaml contents |

---

## 17. Scoring & Grader Logic

### Determinism Guarantee

All graders are deterministic:
- Same scenario_id + same action → same score, always
- No randomness in grading logic
- Ground truth stored as static Python dictionaries keyed by scenario_id
- Floating point arithmetic uses `round(x, 4)` to prevent float drift

### Grader Architecture

```python
class BaseGrader:
    def grade(self, action: Action, ground_truth: GroundTruth) -> Reward:
        raise NotImplementedError

class EasyGrader(BaseGrader):
    def grade(self, action: Action, ground_truth: GroundTruth) -> Reward:
        breakdown = RewardBreakdown()
        penalties = PenaltyBreakdown()
        
        # Root cause service (0.35)
        if action.root_cause_service == ground_truth.root_cause_service:
            breakdown.root_cause_service = 0.35
        elif action.root_cause_service in ground_truth.cascade_chain:
            breakdown.root_cause_service = 0.10
        
        # Root cause category (0.30)
        if action.root_cause_category == ground_truth.root_cause_category:
            breakdown.root_cause_category = 0.30
        
        # Severity (0.20)
        if action.severity == ground_truth.severity:
            breakdown.severity = 0.20
        
        # Affected services (0.15)
        if action.affected_services:
            overlap = set(action.affected_services) & set(ground_truth.victim_services)
            breakdown.affected_services = min(0.15, 0.05 * len(overlap))
        
        # Penalties
        for svc in (action.do_not_restart or []):
            if svc in ground_truth.healthy_services:
                penalties.healthy_service_restart -= 0.20
        
        total = sum(breakdown.dict().values()) + sum(penalties.dict().values())
        
        return Reward(
            value=round(max(-1.0, min(1.0, total)), 4),
            breakdown=breakdown,
            penalties=penalties,
            cumulative=self.cumulative_reward + total
        )
```

---

## 18. Non-Functional Requirements

| Requirement | Target | How Achieved |
|---|---|---|
| Inference runtime | < 20 minutes | 5 episodes × 3 tasks × avg 3 steps = ~45 API calls, well under limit |
| Memory usage | < 6GB | Pure Python in-memory, no ML models loaded server-side |
| CPU usage | < 2 vCPU | FastAPI async, no heavy computation |
| Response time | < 200ms per step | All computation is dict lookups, no I/O |
| Reproducibility | 100% | All scenarios seeded, all graders deterministic |
| Docker build | < 3 minutes | Slim Python base, minimal dependencies |
| HF Spaces health | 200ms ping | `/health` endpoint returns immediately |

---

## 19. Baseline Expected Scores

Running `inference.py` with GPT-4o against 5 episodes per task:

| Task | Difficulty | Expected Score | Reason |
|---|---|---|---|
| easy | Easy | 0.80 – 0.92 | Clean logs, obvious patterns GPT-4 recognizes |
| medium | Medium | 0.55 – 0.70 | Red herrings catch ~30% of attempts |
| hard | Hard | 0.25 – 0.45 | Multi-source correlation + command execution challenges frontier models |

**These scores are intentionally designed so that:**
- Easy is passable but not trivial
- Medium requires real reasoning
- Hard genuinely challenges GPT-4 / Claude — leaving room for future better agents to improve

---

## 20. Future Roadmap

### V1.1 — More Scenario Coverage
- [ ] 40 scenarios per task (currently 20)
- [ ] Network partition scenarios
- [ ] Certificate expiry incidents
- [ ] Rate limiting cascade scenarios

### V1.2 — Multi-Step Resolution
- [ ] Allow agents to request runbooks
- [ ] Post-incident report generation task
- [ ] SLA breach calculation grading

### V1.3 — Real Tool Integration (Optional Research Mode)
- [ ] Optional real Redis instance for command validation
- [ ] Prometheus metrics format export
- [ ] Grafana dashboard screenshot generation

### V2.0 — Multi-Agent
- [ ] Two agents collaborate: one diagnoses, one executes
- [ ] Competitive mode: two agents race to resolve incident
- [ ] Human-in-the-loop evaluation mode

---

## Appendix A — Root Cause Category Definitions

| Category | Description | Example Log Signal |
|---|---|---|
| `connection_pool_exhaustion` | DB/cache connection pool full | "remaining connection slots reserved" |
| `memory_exhaustion_wrong_eviction_policy` | Cache OOM, wrong eviction | "OOM command not allowed" |
| `disk_full` | Server disk at 100% | "No space left on device" |
| `cpu_overload` | CPU saturated, queue building | "load average: 47.3, 45.1, 42.8" |
| `bad_deploy_null_pointer` | NPE introduced in new deploy | "NullPointerException at line 247" |
| `oom_killed` | Process OOM killed by kernel | "Killed process 12847 (java) total-vm:8GB" |
| `queue_backup` | Message queue depth growing | "Queue depth: 47821, consumers: 2" |
| `replica_lag` | DB replica behind primary | "recovery is in progress, lag: 847s" |

---

*Document Version: 1.0 | Environment Version: 1.0.0 | Hackathon: OpenEnv Meta Hackathon*