import random
from typing import Dict, Any, List
from tasks.scenarios.cache_failures import CACHE_FAILURE_SCENARIOS
from tasks.scenarios.cascades import CASCADE_SCENARIOS
from tasks.scenarios.db_failures import DB_FAILURE_SCENARIOS
from environment.models import RootCauseCategory, SeverityLevel


HARD_BASE_SCENARIOS = [
    CASCADE_SCENARIOS[4],  # cascade-redis-to-db (primary hard scenario)
    CACHE_FAILURE_SCENARIOS[0],  # redis-oom-eviction
    CACHE_FAILURE_SCENARIOS[3],  # redis-memory-fragmentation
    CASCADE_SCENARIOS[0],  # cascade-auth-bad-deploy
    CASCADE_SCENARIOS[2],  # cascade-payment-fraud-loop
    DB_FAILURE_SCENARIOS[0],  # db-conn-pool-exhaust
    DB_FAILURE_SCENARIOS[4],  # db-oom-killed
    CASCADE_SCENARIOS[1],  # cascade-notification-queue
    CACHE_FAILURE_SCENARIOS[4],  # redis-slow-queries
    CASCADE_SCENARIOS[3],  # cascade-gateway-rate-limit
]


def _enrich_hard_scenario(scenario: Dict[str, Any], seed: int) -> Dict[str, Any]:
    random.seed(seed + 8000)
    enriched = dict(scenario)

    herring_options = [
        {"service": "api-gateway", "type": "gc", "description": "API gateway memory alert is secondary — looks like memory leak but it's cache miss overhead"},
        {"service": "database-primary", "type": "warning", "description": "Database connection count spiking — secondary effect of cache failure"},
        {"service": "auth-service", "type": "gc", "description": "Auth service GC pauses — normal behavior under load"},
        {"service": "notification-service", "type": "warning", "description": "Notification queue growing — victim of upstream failure"},
        {"service": "user-service", "type": "warning", "description": "User service memory elevated — buffering retries"},
        {"service": "payment-service", "type": "warning", "description": "Payment timeouts — downstream cascade effect"},
    ]
    root_cause = enriched["ground_truth"]["root_cause_service"]
    valid_herrings = [h for h in herring_options if h["service"] != root_cause]
    enriched["red_herrings"] = random.sample(valid_herrings, min(3, len(valid_herrings)))

    enriched["requires_commands"] = True

    return enriched


def get_hard_scenario(variant: int, seed: int = 42) -> Dict[str, Any]:
    import random

    # Sanitize seed — never allow None or non-integer
    if seed is None:
        seed = 42
    try:
        seed = int(seed)
    except (TypeError, ValueError):
        seed = 42

    random.seed(seed)
    base_idx = variant % len(HARD_BASE_SCENARIOS)
    base = _enrich_hard_scenario(HARD_BASE_SCENARIOS[base_idx], seed)

    scenario = dict(base)
    scenario["id"] = f"hard-{variant:02d}-{base['id']}"
    scenario["task_id"] = "hard"

    _apply_seed_variation(scenario, seed)
    return scenario


def _apply_seed_variation(scenario: Dict[str, Any], seed: int = 42):
    import random

    # Sanitize seed
    if seed is None:
        seed = 42
    try:
        seed = int(seed)
    except (TypeError, ValueError):
        seed = 42

    random.seed(seed + 3000)
    for svc_name, overrides in scenario.get("service_overrides", {}).items():
        for key, value in overrides.items():
            if isinstance(value, float) and key not in ("error_rate",):
                noise = random.gauss(0, 0.05 * max(abs(value), 1.0))
                overrides[key] = round(value + noise, 1)
            elif key == "error_rate" and isinstance(value, float):
                noise = random.gauss(0, 0.02)
                overrides[key] = round(max(0.0, min(1.0, value + noise)), 4)
            elif key == "active_connections" and isinstance(value, int):
                overrides[key] = value + random.randint(-8, 8)
            elif key == "queue_depth" and isinstance(value, int):
                overrides[key] = value + random.randint(-1000, 3000)


def get_all_hard_scenarios(seed_base: int = 42) -> List[Dict[str, Any]]:
    return [get_hard_scenario(i, seed_base + i) for i in range(20)]
