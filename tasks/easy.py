import random
from typing import Dict, Any, List
from tasks.scenarios.db_failures import DB_FAILURE_SCENARIOS
from tasks.scenarios.cache_failures import CACHE_FAILURE_SCENARIOS
from tasks.scenarios.cascades import CASCADE_SCENARIOS
from environment.models import GroundTruth, RootCauseCategory, SeverityLevel


EASY_BASE_SCENARIOS = [
    DB_FAILURE_SCENARIOS[0],  # db-conn-pool-exhaust
    DB_FAILURE_SCENARIOS[1],  # db-disk-full
    DB_FAILURE_SCENARIOS[2],  # db-replica-lag
    DB_FAILURE_SCENARIOS[3],  # db-deadlock
    DB_FAILURE_SCENARIOS[4],  # db-oom-killed
    DB_FAILURE_SCENARIOS[5],  # db-checkpoint-storm
    DB_FAILURE_SCENARIOS[6],  # db-conn-pool-leak
    CACHE_FAILURE_SCENARIOS[1],  # redis-max-clients
    CACHE_FAILURE_SCENARIOS[2],  # redis-persistence-error
    CACHE_FAILURE_SCENARIOS[5],  # redis-cluster-split
]


def _strip_red_herrings(scenario: Dict[str, Any]) -> Dict[str, Any]:
    """Easy scenarios have no red herrings — clean signals only."""
    cleaned = dict(scenario)
    cleaned["red_herrings"] = []
    return cleaned


def get_easy_scenario(variant: int, seed: int = 42) -> Dict[str, Any]:
    import random

    # Sanitize seed — never allow None or non-integer
    if seed is None:
        seed = 42
    try:
        seed = int(seed)
    except (TypeError, ValueError):
        seed = 42

    random.seed(seed)
    base_idx = variant % len(EASY_BASE_SCENARIOS)
    base = _strip_red_herrings(EASY_BASE_SCENARIOS[base_idx])

    scenario = dict(base)
    scenario["id"] = f"easy-{variant:02d}-{base['id']}"
    scenario["task_id"] = "easy"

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

    random.seed(seed + 1000)
    for svc_name, overrides in scenario.get("service_overrides", {}).items():
        for key, value in overrides.items():
            if isinstance(value, float) and key not in ("error_rate",):
                noise = random.gauss(0, 0.03 * max(abs(value), 1.0))
                overrides[key] = round(value + noise, 1)
            elif key == "error_rate" and isinstance(value, float):
                noise = random.gauss(0, 0.01)
                overrides[key] = round(max(0.0, min(1.0, value + noise)), 4)

    for svc_name, log_cfg in scenario.get("error_log_config", {}).items():
        log_cfg["count"] = max(2, log_cfg["count"] + random.randint(-1, 2))


def get_all_easy_scenarios(seed_base: int = 42) -> List[Dict[str, Any]]:
    return [get_easy_scenario(i, seed_base + i) for i in range(20)]
