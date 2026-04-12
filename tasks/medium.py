import random
from typing import Dict, Any, List
from tasks.scenarios.db_failures import DB_FAILURE_SCENARIOS
from tasks.scenarios.cache_failures import CACHE_FAILURE_SCENARIOS
from tasks.scenarios.cascades import CASCADE_SCENARIOS
from environment.models import RootCauseCategory, SeverityLevel


MEDIUM_BASE_SCENARIOS = [
    CASCADE_SCENARIOS[0],  # cascade-auth-bad-deploy
    CASCADE_SCENARIOS[1],  # cascade-notification-queue
    CASCADE_SCENARIOS[2],  # cascade-payment-fraud-loop
    CASCADE_SCENARIOS[3],  # cascade-gateway-rate-limit
    CASCADE_SCENARIOS[5],  # cascade-multi-service-deploy
    DB_FAILURE_SCENARIOS[0],  # db-conn-pool-exhaust (with red herrings added)
    DB_FAILURE_SCENARIOS[4],  # db-oom-killed (with red herrings added)
    DB_FAILURE_SCENARIOS[6],  # db-conn-pool-leak (with red herrings added)
    CACHE_FAILURE_SCENARIOS[1],  # redis-max-clients (with red herrings)
    CACHE_FAILURE_SCENARIOS[4],  # redis-slow-queries (with red herrings)
]


def _add_medium_red_herrings(scenario: Dict[str, Any], seed: int) -> Dict[str, Any]:
    random.seed(seed + 5000)
    enriched = dict(scenario)

    if not enriched.get("red_herrings"):
        herring_options = [
            {"service": "auth-service", "type": "gc", "description": "Auth service showing GC pauses (normal behavior)"},
            {"service": "notification-service", "type": "warning", "description": "Notification queue growing (victim, not cause)"},
            {"service": "api-gateway", "type": "gc", "description": "API gateway memory spike from error handling"},
            {"service": "database-primary", "type": "warning", "description": "Database connections elevated (secondary effect)"},
            {"service": "user-service", "type": "warning", "description": "User service latency spike (downstream effect)"},
        ]
        root_cause = enriched["ground_truth"]["root_cause_service"]
        valid_herrings = [h for h in herring_options if h["service"] != root_cause]
        enriched["red_herrings"] = random.sample(valid_herrings, min(2, len(valid_herrings)))

    return enriched


def get_medium_scenario(variant: int, seed: int = 42) -> Dict[str, Any]:
    import random

    # Sanitize seed — never allow None or non-integer
    if seed is None:
        seed = 42
    try:
        seed = int(seed)
    except (TypeError, ValueError):
        seed = 42

    random.seed(seed)
    base_idx = variant % len(MEDIUM_BASE_SCENARIOS)
    base = _add_medium_red_herrings(MEDIUM_BASE_SCENARIOS[base_idx], seed)

    scenario = dict(base)
    scenario["id"] = f"medium-{variant:02d}-{base['id']}"
    scenario["task_id"] = "medium"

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

    random.seed(seed + 2000)
    for svc_name, overrides in scenario.get("service_overrides", {}).items():
        for key, value in overrides.items():
            if isinstance(value, float) and key not in ("error_rate",):
                noise = random.gauss(0, 0.04 * max(abs(value), 1.0))
                overrides[key] = round(value + noise, 1)
            elif key == "error_rate" and isinstance(value, float):
                noise = random.gauss(0, 0.015)
                overrides[key] = round(max(0.0, min(1.0, value + noise)), 4)
            elif key == "active_connections" and isinstance(value, int):
                overrides[key] = value + random.randint(-5, 5)
            elif key == "queue_depth" and isinstance(value, int):
                overrides[key] = value + random.randint(-500, 2000)


def get_all_medium_scenarios(seed_base: int = 42) -> List[Dict[str, Any]]:
    return [get_medium_scenario(i, seed_base + i) for i in range(20)]
