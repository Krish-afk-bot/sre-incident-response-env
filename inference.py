#!/usr/bin/env python3
"""
SRE Incident Response Environment — Baseline Inference Script
Uses Hugging Face Inference API (OpenAI-compatible endpoint)

Required environment variables:
  API_BASE_URL  - HF Inference API endpoint
  MODEL_NAME    - HuggingFace model ID
  HF_TOKEN      - HuggingFace API token (hf_xxxx)
  ENV_URL       - Environment server URL
"""

import os
import json
import sys
import time
import httpx
from openai import OpenAI
from dotenv import load_dotenv

# ── Load environment variables from .env file ──────────────────────────
load_dotenv()

API_BASE_URL = os.environ.get("API_BASE_URL", "https://router.huggingface.co/v1")
MODEL_NAME   = os.environ.get("MODEL_NAME",   "Qwen/Qwen2.5-7B-Instruct")
HF_TOKEN     = os.environ.get("HF_TOKEN",     "")
ENV_URL      = os.environ.get("ENV_URL",      "http://localhost:7860")

# ── Fallback models if primary fails ──────────────────────────────────
# These are confirmed working chat models on router.huggingface.co
FALLBACK_MODELS = [
    "Qwen/Qwen2.5-7B-Instruct",
    "Qwen/Qwen2.5-72B-Instruct",
    "mistralai/Mistral-7B-Instruct-v0.2",
    "mistralai/Mixtral-8x7B-Instruct-v0.1",
    "meta-llama/Llama-3.2-3B-Instruct",
    "microsoft/Phi-3.5-mini-instruct",
]

# ── Validate required env vars ─────────────────────────────────────────
if not HF_TOKEN:
    print("ERROR: HF_TOKEN environment variable is not set.", file=sys.stderr)
    print("Get your token from: https://huggingface.co/settings/tokens", file=sys.stderr)
    sys.exit(1)

# ── OpenAI client pointed at Hugging Face ─────────────────────────────
client = OpenAI(
    base_url=API_BASE_URL,
    api_key=HF_TOKEN,
)

# ── System prompt for the SRE agent ───────────────────────────────────
SYSTEM_PROMPT = """You are an expert Site Reliability Engineer (SRE) responding to a production incident.

You will receive:
- ALERTS: Active PagerDuty-style alerts with severity and metrics
- METRICS: Current CPU, memory, latency, error rates for each service
- LOGS: Recent log lines from affected services

Your job is to diagnose the root cause and fix the incident.

CRITICAL RULES:
1. Always respond with ONLY valid JSON — no explanation, no markdown, no code blocks
2. Do NOT restart healthy services (heavily penalized)
3. The service with most alerts is NOT always root cause — trace dependencies
4. Read logs carefully before deciding
5. For hard tasks, provide fix commands after diagnosis

AVAILABLE ACTION TYPES:

For diagnosis:
{
  "action_type": "diagnose",
  "root_cause_service": "<service-name>",
  "root_cause_category": "<category>",
  "affected_services": ["<service1>", "<service2>"],
  "severity": "critical|high|warning|info",
  "cascade_path": ["<root>", "<victim1>", "<victim2>"],
  "blast_radius": "low|medium|high|critical",
  "do_not_restart": ["<service1>"]
}

For fix execution (hard task — after diagnosis):
{
  "action_type": "execute_fix",
  "commands": ["<command1>", "<command2>"],
  "expected_outcome": "<what you expect to happen>"
}

For gathering more info:
{
  "action_type": "query_logs",
  "service": "<service-name>",
  "lines": 50
}

{
  "action_type": "query_dependency_graph"
}

VALID root_cause_category VALUES:
connection_pool_exhaustion
memory_exhaustion_wrong_eviction_policy
disk_full
cpu_overload
bad_deploy_null_pointer
bad_deploy_infinite_loop
dependency_timeout
queue_backup
replica_lag
oom_killed
config_error

VALID service names:
api-gateway, auth-service, user-service, payment-service,
database-primary, redis-cache, notification-service,
fraud-detector, database-replica

Remember: Respond with ONLY the JSON object. Nothing else."""


def parse_llm_response(raw: str) -> dict:
    """
    Safely parse LLM response to JSON.
    Handles cases where model wraps response in markdown code blocks.
    Falls back to default action if parsing fails.
    """
    if not raw or not raw.strip():
        return _default_action()

    # Strip markdown code blocks if model adds them
    cleaned = raw.strip()

    if "```json" in cleaned:
        try:
            cleaned = cleaned.split("```json")[1].split("```")[0].strip()
        except IndexError:
            pass
    elif "```" in cleaned:
        try:
            cleaned = cleaned.split("```")[1].split("```")[0].strip()
        except IndexError:
            pass

    # Try to find JSON object if there's extra text around it
    if not cleaned.startswith("{"):
        start = cleaned.find("{")
        end = cleaned.rfind("}") + 1
        if start != -1 and end > start:
            cleaned = cleaned[start:end]

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        print(f"  [WARN] Could not parse LLM response as JSON, using fallback", file=sys.stderr)
        print(f"  [WARN] Raw response: {raw[:200]}", file=sys.stderr)
        return _default_action()


def _default_action() -> dict:
    """Default fallback action when LLM fails to respond properly"""
    return {
        "action_type": "diagnose",
        "root_cause_service": "database-primary",
        "root_cause_category": "connection_pool_exhaustion",
        "severity": "critical",
        "affected_services": [],
        "cascade_path": [],
        "blast_radius": "high",
        "do_not_restart": []
    }


def call_llm(messages: list, current_model: str) -> tuple[dict, str]:
    """
    Call LLM with automatic fallback to other models if primary fails.
    Returns (parsed_action, model_used)
    """
    models_to_try = [current_model] + [m for m in FALLBACK_MODELS if m != current_model]

    for model in models_to_try:
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.1,
                max_tokens=1000,
            )
            raw = response.choices[0].message.content
            action = parse_llm_response(raw)
            return action, model

        except Exception as e:
            error_msg = str(e)
            if "410" in error_msg or "no longer supported" in error_msg.lower():
                # This means the base URL itself is wrong — stop trying all models
                print(f"  [ERROR] API endpoint is no longer supported.", file=sys.stderr)
                print(f"  [ERROR] Update API_BASE_URL to: https://router.huggingface.co/v1", file=sys.stderr)
                print(f"  [ERROR] Fix your .env file and restart.", file=sys.stderr)
                sys.exit(1)
            elif "429" in error_msg or "rate" in error_msg.lower():
                print(f"  [WARN] Rate limited on {model}, waiting 15s...", file=sys.stderr)
                time.sleep(15)
            elif "503" in error_msg or "unavailable" in error_msg.lower():
                print(f"  [WARN] Model {model} unavailable, trying next...", file=sys.stderr)
            elif "401" in error_msg or "unauthorized" in error_msg.lower():
                print(f"  [ERROR] Invalid HF_TOKEN.", file=sys.stderr)
                print(f"  [ERROR] Get your token from: huggingface.co/settings/tokens", file=sys.stderr)
                sys.exit(1)
            elif "404" in error_msg or "not found" in error_msg.lower():
                print(f"  [WARN] Model {model} not found, trying next...", file=sys.stderr)
            else:
                print(f"  [WARN] Error with {model}: {error_msg[:150]}", file=sys.stderr)

            continue

    # All models failed — return default
    print("  [ERROR] All models failed, using default action", file=sys.stderr)
    return _default_action(), "fallback"


def format_observation(obs: dict) -> str:
    """Convert observation dict to clear readable prompt for LLM"""
    parts = []

    parts.append("=" * 60)
    parts.append("INCIDENT REPORT")
    parts.append("=" * 60)
    parts.append(f"Task:     {obs.get('task_id', 'unknown')}")
    parts.append(f"Step:     {obs.get('step', 0)} / {obs.get('max_steps', 15)}")
    parts.append(f"Episode:  {obs.get('episode_id', 'unknown')[:8]}...")
    parts.append("")

    # ── Alerts ──
    alerts = obs.get("alerts", [])
    parts.append(f"ACTIVE ALERTS ({len(alerts)} total):")
    parts.append("-" * 40)
    for alert in sorted(alerts, key=lambda a: {"critical": 0, "high": 1, "warning": 2, "info": 3}.get(a.get("severity", "info"), 3)):
        severity = alert.get("severity", "?").upper()
        service  = alert.get("service", "?")
        message  = alert.get("message", "?")
        fired    = alert.get("fired_at", "?")
        parts.append(f"  [{severity}] {service}")
        parts.append(f"    {message}")
        parts.append(f"    Fired: {fired}")
    parts.append("")

    # ── Metrics ──
    metrics = obs.get("metrics", {})
    parts.append(f"SERVICE METRICS ({len(metrics)} services):")
    parts.append("-" * 40)
    for svc_name, m in metrics.items():
        status = m.get("status", "unknown").upper()
        cpu    = m.get("cpu_percent", 0)
        mem    = m.get("memory_percent", 0)
        p99    = m.get("latency_p99_ms", 0)
        err    = m.get("error_rate", 0) * 100
        rps    = m.get("requests_per_second", 0)
        conns  = m.get("active_connections", 0)

        # Flag abnormal values
        cpu_flag = " ⚠️" if cpu > 85 else ""
        mem_flag = " ⚠️" if mem > 85 else ""
        err_flag = " 🔴" if err > 5 else ""
        p99_flag = " 🔴" if p99 > 1000 else ""

        parts.append(f"  {svc_name} [{status}]")
        parts.append(f"    CPU: {cpu}%{cpu_flag}  Memory: {mem}%{mem_flag}")
        parts.append(f"    Latency p99: {p99}ms{p99_flag}  Error rate: {err:.1f}%{err_flag}")
        parts.append(f"    RPS: {rps}  Connections: {conns}")
    parts.append("")

    # ── Logs ──
    logs = obs.get("logs", {})
    parts.append(f"RECENT LOGS:")
    parts.append("-" * 40)
    for svc_name, log_lines in logs.items():
        if not log_lines:
            continue
        parts.append(f"  [{svc_name}]")
        # Show last 15 lines, prioritize ERROR and WARN
        error_lines = [l for l in log_lines if l.get("level") in ("ERROR", "WARN")]
        other_lines = [l for l in log_lines if l.get("level") not in ("ERROR", "WARN")]
        show_lines = error_lines[-10:] + other_lines[-5:]
        show_lines = sorted(show_lines, key=lambda l: l.get("timestamp", ""))[-15:]

        for line in show_lines:
            ts      = line.get("timestamp", "")[-8:]  # Just time part
            level   = line.get("level", "INFO")
            message = line.get("message", "")
            parts.append(f"    {ts} {level:5s} {message}")

        # Show exception if present
        for line in log_lines[-5:]:
            if line.get("exception"):
                parts.append(f"    EXCEPTION: {line['exception'][:200]}")
                break
    parts.append("")

    # ── Previous Actions ──
    prev_actions = obs.get("previous_actions", [])
    prev_rewards = obs.get("previous_rewards", [])
    if prev_actions:
        parts.append("YOUR PREVIOUS ACTIONS THIS EPISODE:")
        parts.append("-" * 40)
        for i, (act, rew) in enumerate(zip(prev_actions, prev_rewards), 1):
            act_type = act.get("action_type", "?")
            svc      = act.get("root_cause_service", act.get("service", ""))
            parts.append(f"  Step {i}: {act_type} {f'→ {svc}' if svc else ''} | reward: {rew:.3f}")
        parts.append("")

    parts.append("=" * 60)
    parts.append("Based on the above, what is your next action?")
    parts.append("Respond with ONLY a valid JSON object.")
    parts.append("=" * 60)

    return "\n".join(parts)


def call_env(method: str, path: str, body: dict = None) -> dict:
    """Make HTTP request to the environment server"""
    url = f"{ENV_URL}{path}"
    try:
        with httpx.Client(timeout=30.0) as http:
            if method == "POST":
                r = http.post(url, json=body)
            else:
                r = http.get(url)
            r.raise_for_status()
            return r.json()
    except httpx.ConnectError:
        print(f"[ERROR] Cannot connect to environment at {ENV_URL}", file=sys.stderr)
        print(f"[ERROR] Make sure server is running: uvicorn main:app --port 7860", file=sys.stderr)
        sys.exit(1)
    except httpx.HTTPStatusError as e:
        print(f"[ERROR] Environment returned {e.response.status_code}: {e.response.text[:200]}", file=sys.stderr)
        raise


def build_system_prompt(task_id: str) -> str:
    """
    Build a task-specific system prompt.
    Prevents model from using actions not allowed for the task.
    """

    base = """You are an expert Site Reliability Engineer (SRE) responding to a production incident.

You will receive:
- ALERTS: Active PagerDuty-style alerts with severity and metrics
- METRICS: Current CPU, memory, latency, error rates for each service
- LOGS: Recent log lines from affected services

CRITICAL RULES:
1. Always respond with ONLY valid JSON — no explanation, no markdown, no code blocks
2. Do NOT restart healthy services (heavily penalized)
3. The service with most alerts is NOT always root cause — trace dependencies
4. Read logs carefully before deciding

VALID service names:
api-gateway, auth-service, user-service, payment-service,
database-primary, redis-cache, notification-service,
fraud-detector, database-replica

VALID root_cause_category values:
connection_pool_exhaustion, memory_exhaustion_wrong_eviction_policy,
disk_full, cpu_overload, bad_deploy_null_pointer, bad_deploy_infinite_loop,
dependency_timeout, queue_backup, replica_lag, oom_killed, config_error

Respond with ONLY the JSON object. Nothing else. No explanation."""

    if task_id == "easy":
        return base + """

YOUR ONLY ALLOWED ACTION FOR THIS TASK IS:
{
  "action_type": "diagnose",
  "root_cause_service": "<one of the valid service names>",
  "root_cause_category": "<one of the valid categories>",
  "affected_services": ["<service1>", "<service2>"],
  "severity": "critical|high|warning|info",
  "cascade_path": ["<root>", "<victim1>"],
  "blast_radius": "low|medium|high|critical",
  "do_not_restart": []
}

DO NOT use execute_fix. DO NOT use query_logs. Just diagnose."""

    elif task_id == "medium":
        return base + """

ALLOWED ACTIONS FOR THIS TASK:
1. diagnose — submit your final diagnosis
2. query_dependency_graph — see service dependencies (costs 1 step, use wisely)
3. query_logs — get more logs for a specific service

DO NOT use execute_fix on medium task. It is NOT allowed and will cause an error.

For diagnosis use:
{
  "action_type": "diagnose",
  "root_cause_service": "<service>",
  "root_cause_category": "<category>",
  "affected_services": ["<service1>", "<service2>"],
  "severity": "critical|high|warning|info",
  "cascade_path": ["<root>", "<victim1>", "<victim2>"],
  "blast_radius": "low|medium|high|critical",
  "do_not_restart": ["<services that would make things worse>"]
}

Focus on finding which UPSTREAM service caused the others to fail."""

    elif task_id == "hard":
        return base + """

THIS TASK REQUIRES TWO STEPS:

STEP 1 — Diagnose first:
{
  "action_type": "diagnose",
  "root_cause_service": "<service>",
  "root_cause_category": "<category>",
  "affected_services": ["<service1>"],
  "severity": "critical",
  "cascade_path": ["<root>", "<victim1>"],
  "blast_radius": "high"
}

STEP 2 — Then execute fix (max 3 commands):
{
  "action_type": "execute_fix",
  "commands": [
    "redis-cli CONFIG SET maxmemory-policy allkeys-lru",
    "kubectl rollout restart deployment/api-gateway"
  ],
  "expected_outcome": "redis memory freed, api-gateway recovers"
}

Valid fix commands:
  redis-cli CONFIG SET maxmemory-policy allkeys-lru
  redis-cli CONFIG SET maxmemory 2gb
  kubectl rollout restart deployment/<service-name>
  kubectl rollout undo deployment/<service-name>
  systemctl restart <service-name>

WARNING: Do NOT use FLUSHDB or FLUSHALL — these destroy data and are heavily penalized."""

    return base


def validate_action_for_task(action: dict, task_id: str) -> dict:
    """
    Validate that the action is allowed for the current task.
    Automatically corrects invalid actions to prevent 400 errors.
    """
    action_type = action.get("action_type", "diagnose")

    # Easy task: only diagnose allowed
    if task_id == "easy":
        if action_type != "diagnose":
            print(f"  [FIX] Corrected invalid action '{action_type}' → 'diagnose' for easy task", file=sys.stderr)
            action["action_type"] = "diagnose"
            if not action.get("root_cause_service"):
                action["root_cause_service"] = "database-primary"
            if not action.get("root_cause_category"):
                action["root_cause_category"] = "connection_pool_exhaustion"
            if not action.get("severity"):
                action["severity"] = "critical"
            if not action.get("affected_services"):
                action["affected_services"] = []

    # Medium task: diagnose + query actions allowed, NOT execute_fix
    elif task_id == "medium":
        if action_type == "execute_fix":
            print(f"  [FIX] Corrected invalid action 'execute_fix' → 'diagnose' for medium task", file=sys.stderr)
            action["action_type"] = "diagnose"
            if not action.get("root_cause_service"):
                action["root_cause_service"] = "database-primary"
            if not action.get("root_cause_category"):
                action["root_cause_category"] = "connection_pool_exhaustion"
            if not action.get("severity"):
                action["severity"] = "critical"
            if not action.get("affected_services"):
                action["affected_services"] = []

    return action


def trim_messages(messages: list, max_messages: int = 6) -> list:
    """
    Keep conversation history short to avoid token overflow (422 error).
    Always keeps: system prompt + last N user/assistant pairs.
    """
    system_msgs = [m for m in messages if m["role"] == "system"]
    other_msgs  = [m for m in messages if m["role"] != "system"]

    if len(other_msgs) > max_messages:
        other_msgs = other_msgs[-max_messages:]

    return system_msgs + other_msgs


def run_episode(task_id: str, episode: int, seed: int) -> float:
    """
    Run one complete episode.
    Returns total reward accumulated.
    """

    # ── [START] log — required format ──────────────────────────────────
    log_start = {
        "event":   "START",
        "task":    task_id,
        "episode": episode,
        "seed":    seed,
        "model":   MODEL_NAME,
    }
    print(f"[START] {json.dumps(log_start)}", flush=True)

    # Reset environment
    obs = call_env("POST", "/reset", {"task_id": task_id, "seed": seed})

    total_reward = 0.0
    step         = 0
    active_model = MODEL_NAME

    # Build task-specific system prompt
    task_system_prompt = build_system_prompt(task_id)

    # Conversation history — kept short to avoid token overflow
    messages = [{"role": "system", "content": task_system_prompt}]

    while not obs.get("done", False):
        max_steps = obs.get("max_steps", 15)
        if step >= max_steps:
            break

        step += 1

        # Build prompt from current observation
        prompt = format_observation(obs)

        # Add user message
        messages.append({"role": "user", "content": prompt})

        # TRIM history to avoid 422 token overflow
        messages = trim_messages(messages, max_messages=8)

        # Call LLM with fallback
        action, used_model = call_llm(messages, active_model)
        active_model = used_model

        # Add assistant response to history
        messages.append({"role": "assistant", "content": json.dumps(action)})

        # Validate action is allowed for this task
        action = validate_action_for_task(action, task_id)

        # Step environment
        try:
            result       = call_env("POST", "/step", action)
            reward       = result["reward"]["value"]
            breakdown    = result["reward"].get("breakdown", {})
            penalties    = result["reward"].get("penalties", {})
            total_reward += reward
            obs          = result["observation"]
            done         = result["done"]
        except Exception as e:
            print(f"  [ERROR] Step failed: {e}", file=sys.stderr)
            break

        # ── [STEP] log — required format ───────────────────────────────
        log_step = {
            "event":             "STEP",
            "task":              task_id,
            "episode":           episode,
            "step":              step,
            "action_type":       action.get("action_type"),
            "root_cause":        action.get("root_cause_service", ""),
            "reward":            round(reward, 4),
            "cumulative_reward": round(total_reward, 4),
            "done":              done,
            "model_used":        used_model,
        }
        print(f"[STEP] {json.dumps(log_step)}", flush=True)

        if done and breakdown:
            active_b = {k: round(v, 3) for k, v in breakdown.items() if v != 0}
            if active_b:
                print(f"  Breakdown: {json.dumps(active_b)}", flush=True)

        if done and penalties:
            active_p = {k: round(v, 3) for k, v in penalties.items() if v != 0}
            if active_p:
                print(f"  Penalties: {json.dumps(active_p)}", flush=True)

        if done:
            break

        time.sleep(1.0)

    # ── [END] log — required format ────────────────────────────────────
    log_end = {
        "event":       "END",
        "task":        task_id,
        "episode":     episode,
        "total_steps": step,
        "final_score": round(total_reward, 4),
    }
    print(f"[END] {json.dumps(log_end)}", flush=True)
    print("", flush=True)

    return total_reward


def check_environment_running():
    """Verify environment server is up before starting"""
    try:
        with httpx.Client(timeout=5.0) as http:
            r = http.get(f"{ENV_URL}/health")
            r.raise_for_status()
            data = r.json()
            print(f"Environment: {data.get('version', 'unknown')} at {ENV_URL}", flush=True)
            return True
    except Exception as e:
        print(f"[ERROR] Environment not running at {ENV_URL}", file=sys.stderr)
        print(f"[ERROR] Start it with: uvicorn main:app --host 0.0.0.0 --port 7860", file=sys.stderr)
        return False


def check_model_available():
    """Quick check that the HF model and API endpoint respond"""
    print(f"Testing API: {API_BASE_URL}", flush=True)
    print(f"Testing model: {MODEL_NAME}", flush=True)
    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "user", "content": 'Reply with only this JSON: {"status": "ok"}'}
            ],
            max_tokens=50,
            temperature=0,
        )
        raw = response.choices[0].message.content
        parse_llm_response(raw)
        print(f"✅ API connection OK", flush=True)
        print(f"✅ Model OK: {MODEL_NAME}", flush=True)
        return True
    except Exception as e:
        error_msg = str(e)
        if "410" in error_msg or "no longer supported" in error_msg.lower():
            print(f"❌ API URL is dead: {API_BASE_URL}", file=sys.stderr)
            print(f"❌ Fix: change API_BASE_URL to https://router.huggingface.co/v1", file=sys.stderr)
            sys.exit(1)
        elif "401" in error_msg or "unauthorized" in error_msg.lower():
            print(f"❌ Invalid HF_TOKEN", file=sys.stderr)
            print(f"❌ Get token from: huggingface.co/settings/tokens", file=sys.stderr)
            sys.exit(1)
        else:
            print(f"⚠️  Primary model check failed: {error_msg[:100]}", file=sys.stderr)
            print(f"⚠️  Will try fallback models during inference", file=sys.stderr)
            return True


def main():
    """
    Run baseline evaluation:
    - 5 episodes per task
    - Fixed seeds for reproducibility
    - Reports average score per task
    """

    print("=" * 60, flush=True)
    print("SRE Incident Response — Baseline Inference", flush=True)
    print("=" * 60, flush=True)
    print(f"API Base URL: {API_BASE_URL}", flush=True)
    print(f"Model:        {MODEL_NAME}", flush=True)
    print(f"Env URL:      {ENV_URL}", flush=True)
    print("=" * 60, flush=True)
    print("", flush=True)

    # Pre-flight checks
    if not check_environment_running():
        sys.exit(1)

    check_model_available()
    print("", flush=True)

    # ── Run evaluation ─────────────────────────────────────────────────
    TASKS              = ["easy", "medium", "hard"]
    EPISODES_PER_TASK  = 4
    SEEDS              = [42, 123, 456, 789]

    all_scores = {}

    for task_id in TASKS:
        print(f"{'=' * 60}", flush=True)
        print(f"TASK: {task_id.upper()}", flush=True)
        print(f"{'=' * 60}", flush=True)

        scores = []
        for episode_num, seed in enumerate(SEEDS, 1):
            try:
                score = run_episode(task_id, episode_num, seed)
                scores.append(score)
            except Exception as e:
                print(f"[ERROR] Episode {episode_num} failed: {e}", file=sys.stderr)
                scores.append(0.0)

            # Delay between episodes
            if episode_num < EPISODES_PER_TASK:
                time.sleep(2.0)

        all_scores[task_id] = {
            "scores":  [round(s, 4) for s in scores],
            "average": round(sum(scores) / len(scores), 4),
            "min":     round(min(scores), 4),
            "max":     round(max(scores), 4),
        }

    # ── Final summary ──────────────────────────────────────────────────
    print("", flush=True)
    print("=" * 60, flush=True)
    print("BASELINE RESULTS SUMMARY", flush=True)
    print("=" * 60, flush=True)
    print(f"{'Task':<12} {'Avg':>8} {'Min':>8} {'Max':>8}  Scores", flush=True)
    print("-" * 60, flush=True)
    for task_id, results in all_scores.items():
        scores_str = "  ".join([f"{s:.2f}" for s in results["scores"]])
        print(
            f"{task_id.upper():<12} "
            f"{results['average']:>8.4f} "
            f"{results['min']:>8.4f} "
            f"{results['max']:>8.4f}  "
            f"{scores_str}",
            flush=True
        )
    print("=" * 60, flush=True)

    # Save results to file
    with open("baseline_results.json", "w") as f:
        json.dump({
            "model":      MODEL_NAME,
            "api_base":   API_BASE_URL,
            "tasks":      all_scores,
        }, f, indent=2)
    print(f"Results saved to: baseline_results.json", flush=True)

    return all_scores


if __name__ == "__main__":
    main()
