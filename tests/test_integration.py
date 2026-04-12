"""End-to-end integration test for the SRE Incident Response Environment."""
import httpx
import json
import sys

BASE = "http://localhost:7860"

def test_health():
    r = httpx.get(f"{BASE}/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    print("[PASS] /health")

def test_tasks():
    r = httpx.get(f"{BASE}/tasks")
    assert r.status_code == 200
    tasks = r.json()
    assert len(tasks) == 3
    ids = [t["id"] for t in tasks]
    assert "easy" in ids and "medium" in ids and "hard" in ids
    print("[PASS] /tasks")

def test_openenv():
    r = httpx.get(f"{BASE}/openenv")
    assert r.status_code == 200
    data = r.json()
    assert data["name"] == "sre-incident-response"
    print("[PASS] /openenv")

def test_easy_episode():
    # Reset
    r = httpx.post(f"{BASE}/reset", json={"task_id": "easy", "seed": 0})
    assert r.status_code == 200
    obs = r.json()
    assert obs["task_id"] == "easy"
    assert obs["step"] == 0
    assert obs["done"] == False
    assert len(obs["alerts"]) > 0
    assert len(obs["metrics"]) > 0
    assert len(obs["logs"]) > 0
    print(f"  Reset OK: scenario={obs['scenario_id']}, alerts={len(obs['alerts'])}, services={len(obs['metrics'])}")

    # Find the root cause from the scenario
    # Submit a correct diagnosis
    action = {
        "action_type": "diagnose",
        "root_cause_service": "database-primary",
        "root_cause_category": "connection_pool_exhaustion",
        "affected_services": ["auth-service", "user-service", "payment-service"],
        "severity": "critical"
    }
    r = httpx.post(f"{BASE}/step", json=action)
    assert r.status_code == 200
    result = r.json()
    reward = result["reward"]["value"]
    done = result["done"]
    print(f"  Step 1: reward={reward}, done={done}")
    print(f"  Breakdown: {json.dumps(result['reward']['breakdown'])}")
    assert reward > 0, f"Expected positive reward for correct diagnosis, got {reward}"
    print("[PASS] Easy episode")

def test_medium_episode():
    r = httpx.post(f"{BASE}/reset", json={"task_id": "medium", "seed": 0})
    assert r.status_code == 200
    obs = r.json()
    assert obs["task_id"] == "medium"
    print(f"  Reset OK: scenario={obs['scenario_id']}, alerts={len(obs['alerts'])}")

    # Query dependency graph first
    action = {"action_type": "query_dependency_graph"}
    r = httpx.post(f"{BASE}/step", json=action)
    assert r.status_code == 200
    result = r.json()
    print(f"  Step 1 (query_dep): reward={result['reward']['value']}")

    # Diagnose
    action = {
        "action_type": "diagnose",
        "root_cause_service": "auth-service",
        "root_cause_category": "bad_deploy_null_pointer",
        "affected_services": ["api-gateway", "user-service", "payment-service"],
        "severity": "critical",
        "cascade_path": ["auth-service", "api-gateway", "user-service", "payment-service"],
        "blast_radius": "critical",
        "do_not_restart": ["notification-service"]
    }
    r = httpx.post(f"{BASE}/step", json=action)
    assert r.status_code == 200
    result = r.json()
    print(f"  Step 2 (diagnose): reward={result['reward']['value']}, done={result['done']}")
    print("[PASS] Medium episode")

def test_hard_episode():
    r = httpx.post(f"{BASE}/reset", json={"task_id": "hard", "seed": 0})
    assert r.status_code == 200
    obs = r.json()
    assert obs["task_id"] == "hard"
    assert "execute_fix" in obs["available_actions"]
    print(f"  Reset OK: scenario={obs['scenario_id']}, alerts={len(obs['alerts'])}")

    # Diagnose
    action = {
        "action_type": "diagnose",
        "root_cause_service": "redis-cache",
        "root_cause_category": "memory_exhaustion_wrong_eviction_policy",
        "affected_services": ["database-primary", "api-gateway", "auth-service", "user-service"],
        "severity": "critical",
        "cascade_path": ["redis-cache", "api-gateway", "auth-service", "user-service", "database-primary"]
    }
    r = httpx.post(f"{BASE}/step", json=action)
    assert r.status_code == 200
    result = r.json()
    print(f"  Step 1 (diagnose): reward={result['reward']['value']}")

    # Execute fix
    action = {
        "action_type": "execute_fix",
        "commands": [
            "redis-cli CONFIG SET maxmemory-policy allkeys-lru",
            "redis-cli CONFIG SET maxmemory 2gb",
            "kubectl rollout restart deployment/api-gateway"
        ],
        "expected_outcome": "redis_eviction_enabled_gateway_recovered"
    }
    r = httpx.post(f"{BASE}/step", json=action)
    assert r.status_code == 200
    result = r.json()
    print(f"  Step 2 (execute_fix): reward={result['reward']['value']}, done={result['done']}")
    if result.get("info", {}).get("command_results"):
        for cr in result["info"]["command_results"]:
            status = "OK" if cr["success"] else "FAIL"
            print(f"    [{status}] {cr.get('stdout', cr.get('stderr', ''))}")
    print("[PASS] Hard episode")

def test_state():
    # Reset first
    httpx.post(f"{BASE}/reset", json={"task_id": "easy", "seed": 5})
    r = httpx.get(f"{BASE}/state")
    assert r.status_code == 200
    state = r.json()
    assert state["task_id"] == "easy"
    assert state["step_count"] == 0
    assert len(state["infrastructure"]) > 0
    print(f"[PASS] /state — {len(state['infrastructure'])} services tracked")

def test_validate():
    r = httpx.post(f"{BASE}/validate", json={
        "action": {"action_type": "diagnose"}
    })
    assert r.status_code == 200
    result = r.json()
    assert result["valid"] == False
    assert len(result["errors"]) > 0
    print(f"[PASS] /validate — caught {len(result['errors'])} errors")

def test_reproducibility():
    """Same seed should produce same observation."""
    r1 = httpx.post(f"{BASE}/reset", json={"task_id": "easy", "seed": 42})
    obs1 = r1.json()
    r2 = httpx.post(f"{BASE}/reset", json={"task_id": "easy", "seed": 42})
    obs2 = r2.json()
    assert obs1["scenario_id"] == obs2["scenario_id"]
    assert len(obs1["alerts"]) == len(obs2["alerts"])
    print("[PASS] Reproducibility (same seed = same scenario)")

def test_destructive_penalty():
    """FLUSHALL should be heavily penalized."""
    httpx.post(f"{BASE}/reset", json={"task_id": "hard", "seed": 1})
    action = {
        "action_type": "execute_fix",
        "commands": ["redis-cli FLUSHALL"],
        "expected_outcome": "clear_cache"
    }
    r = httpx.post(f"{BASE}/step", json=action)
    result = r.json()
    reward = result["reward"]["value"]
    destructive_penalty = result["reward"]["penalties"]["destructive_action"]
    print(f"  FLUSHALL: reward={reward}, destructive_penalty={destructive_penalty}")
    assert destructive_penalty < 0, "FLUSHALL should have negative penalty"
    print("[PASS] Destructive action penalty")


if __name__ == "__main__":
    print("=" * 60)
    print("SRE Incident Response Environment — Integration Tests")
    print("=" * 60)

    tests = [
        test_health,
        test_tasks,
        test_openenv,
        test_easy_episode,
        test_medium_episode,
        test_hard_episode,
        test_state,
        test_validate,
        test_reproducibility,
        test_destructive_penalty,
    ]

    passed = 0
    failed = 0
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"[FAIL] {test.__name__}: {e}")
            failed += 1

    print("\n" + "=" * 60)
    print(f"Results: {passed} passed, {failed} failed out of {len(tests)} tests")
    print("=" * 60)
    sys.exit(0 if failed == 0 else 1)
