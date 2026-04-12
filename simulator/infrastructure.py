import random
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from environment.models import ServiceMetrics, ServiceStatus
from .metrics import MetricsGenerator
from .logs import LogGenerator
from .alerts import AlertGenerator


def safe_seed(seed) -> int:
    """
    Convert any seed value to a safe integer.
    Never returns None. Never crashes.
    
    Usage: seed = safe_seed(seed)
    """
    import random
    if seed is None:
        return random.randint(0, 999999)
    try:
        return int(seed)
    except (TypeError, ValueError):
        return random.randint(0, 999999)


DEPENDENCY_GRAPH = {
    "api-gateway": ["auth-service", "user-service", "payment-service"],
    "auth-service": ["database-primary", "redis-cache"],
    "user-service": ["database-primary", "database-replica", "redis-cache"],
    "payment-service": ["database-primary", "fraud-detector"],
    "notification-service": ["database-primary"],
    "fraud-detector": ["database-primary"],
    "redis-cache": [],
    "database-primary": [],
    "database-replica": ["database-primary"],
}

SERVICE_DEFAULTS = {
    "api-gateway": {"cpu": 25.0, "mem_mb": 1024.0, "mem_pct": 32.0, "p50": 45.0, "p99": 180.0, "p999": 450.0, "err": 0.002, "rps": 2450.0, "conns": 340, "instances": 4, "version": "3.2.1"},
    "auth-service": {"cpu": 18.0, "mem_mb": 768.0, "mem_pct": 24.0, "p50": 12.0, "p99": 85.0, "p999": 210.0, "err": 0.001, "rps": 1890.0, "conns": 120, "instances": 3, "version": "2.8.4"},
    "user-service": {"cpu": 22.0, "mem_mb": 896.0, "mem_pct": 28.0, "p50": 18.0, "p99": 120.0, "p999": 320.0, "err": 0.003, "rps": 1340.0, "conns": 95, "instances": 3, "version": "1.14.2"},
    "payment-service": {"cpu": 15.0, "mem_mb": 640.0, "mem_pct": 20.0, "p50": 35.0, "p99": 200.0, "p999": 520.0, "err": 0.001, "rps": 567.0, "conns": 78, "instances": 2, "version": "4.1.0"},
    "notification-service": {"cpu": 8.0, "mem_mb": 384.0, "mem_pct": 12.0, "p50": 5.0, "p99": 25.0, "p999": 80.0, "err": 0.0, "rps": 234.0, "conns": 34, "instances": 2, "version": "1.3.7"},
    "fraud-detector": {"cpu": 35.0, "mem_mb": 1536.0, "mem_pct": 48.0, "p50": 120.0, "p99": 450.0, "p999": 890.0, "err": 0.002, "rps": 567.0, "conns": 45, "instances": 2, "version": "2.0.1"},
    "redis-cache": {"cpu": 12.0, "mem_mb": 2048.0, "mem_pct": 64.0, "p50": 0.8, "p99": 3.2, "p999": 8.5, "err": 0.0, "rps": 12400.0, "conns": 890, "instances": 1, "version": "7.2.4"},
    "database-primary": {"cpu": 40.0, "mem_mb": 4096.0, "mem_pct": 52.0, "p50": 2.1, "p99": 15.0, "p999": 45.0, "err": 0.0, "rps": 8900.0, "conns": 234, "instances": 1, "version": "14.11"},
    "database-replica": {"cpu": 30.0, "mem_mb": 3584.0, "mem_pct": 45.0, "p50": 2.4, "p99": 18.0, "p999": 52.0, "err": 0.0, "rps": 5600.0, "conns": 156, "instances": 1, "version": "14.11"},
}


class InfrastructureSimulator:
    def __init__(self):
        self.metrics_gen = MetricsGenerator()
        self.log_gen = LogGenerator()
        self.alert_gen = AlertGenerator()
        self.service_states: Dict[str, Dict[str, Any]] = {}
        self.dependency_graph = dict(DEPENDENCY_GRAPH)
        self._initialize_healthy()

    def _initialize_healthy(self):
        for svc, defaults in SERVICE_DEFAULTS.items():
            self.service_states[svc] = {
                "status": "healthy",
                "cpu_percent": defaults["cpu"],
                "memory_mb": defaults["mem_mb"],
                "memory_percent": defaults["mem_pct"],
                "latency_p50_ms": defaults["p50"],
                "latency_p99_ms": defaults["p99"],
                "latency_p999_ms": defaults["p999"],
                "error_rate": defaults["err"],
                "requests_per_second": defaults["rps"],
                "active_connections": defaults["conns"],
                "queue_depth": None,
                "instances": defaults["instances"],
                "healthy_instances": defaults["instances"],
                "version": defaults["version"],
            }

    def apply_scenario(self, scenario_config: Dict[str, Any], seed: int):
        random.seed(safe_seed(seed))
        self._initialize_healthy()

        for svc_name, overrides in scenario_config.get("service_overrides", {}).items():
            if svc_name in self.service_states:
                for key, value in overrides.items():
                    if key in self.service_states[svc_name]:
                        if isinstance(value, (int, float)) and key != "queue_depth":
                            value = self.metrics_gen.add_noise(value, 0.05)
                        self.service_states[svc_name][key] = value

    def get_service_metrics(self, service: str) -> Optional[ServiceMetrics]:
        if service not in self.service_states:
            return None
        state = self.service_states[service]
        return ServiceMetrics(
            cpu_percent=round(state["cpu_percent"], 1),
            memory_percent=round(state["memory_percent"], 1),
            memory_mb=round(state["memory_mb"], 1),
            latency_p50_ms=round(state["latency_p50_ms"], 1),
            latency_p99_ms=round(state["latency_p99_ms"], 1),
            latency_p999_ms=round(state["latency_p999_ms"], 1),
            error_rate=round(max(0.0, min(1.0, state["error_rate"])), 4),
            requests_per_second=round(state["requests_per_second"], 1),
            active_connections=int(state["active_connections"]),
            queue_depth=state.get("queue_depth"),
            status=ServiceStatus(state["status"]),
        )

    def get_all_metrics(self) -> Dict[str, ServiceMetrics]:
        return {svc: self.get_service_metrics(svc) for svc in self.service_states}

    def get_dependency_graph(self) -> Dict[str, List[str]]:
        return dict(self.dependency_graph)

    def update_service(self, service: str, updates: Dict[str, Any]):
        if service in self.service_states:
            for key, value in updates.items():
                if key in self.service_states[service]:
                    self.service_states[service][key] = value

    def get_healthy_services(self) -> List[str]:
        return [svc for svc, state in self.service_states.items() if state["status"] == "healthy"]

    def get_degraded_services(self) -> List[str]:
        return [svc for svc, state in self.service_states.items() if state["status"] in ("degraded", "down")]

    def get_upstream_dependencies(self, service: str) -> List[str]:
        return [svc for svc, deps in self.dependency_graph.items() if service in deps]

    def get_downstream_dependencies(self, service: str) -> List[str]:
        return self.dependency_graph.get(service, [])
