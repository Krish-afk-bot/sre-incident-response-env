import random
import math


class MetricsGenerator:
    def realistic_cpu(self, base: float, noise: float = 0.05) -> float:
        raw = base + random.gauss(0, noise * max(base, 1.0))
        return round(max(0.1, min(99.9, raw)), 1)

    def realistic_memory(self, base_mb: float, noise: float = 0.03) -> float:
        raw = base_mb + random.gauss(0, noise * max(base_mb, 1.0))
        return round(max(1.0, raw), 1)

    def realistic_memory_percent(self, base: float, noise: float = 0.03) -> float:
        raw = base + random.gauss(0, noise * max(base, 1.0))
        return round(max(0.1, min(99.9, raw)), 1)

    def realistic_latency(self, base_ms: float, noise: float = 0.08) -> float:
        raw = base_ms * (1 + random.gauss(0, noise))
        return round(max(0.1, raw), 1)

    def realistic_error_rate(self, base: float, noise: float = 0.02) -> float:
        raw = base + random.gauss(0, noise)
        return round(max(0.0, min(1.0, raw)), 4)

    def realistic_rps(self, base: float, noise: float = 0.06) -> float:
        raw = base * (1 + random.gauss(0, noise))
        return round(max(0.0, raw), 1)

    def realistic_connections(self, base: int, noise: float = 0.05) -> int:
        raw = base * (1 + random.gauss(0, noise))
        return max(0, int(round(raw)))

    def add_noise(self, value: float, noise_fraction: float = 0.05) -> float:
        if isinstance(value, int):
            raw = value + random.gauss(0, noise_fraction * max(abs(value), 1))
            return type(value)(round(raw))
        raw = value + random.gauss(0, noise_fraction * max(abs(value), 0.01))
        return round(raw, 4)

    def degraded_cpu(self, severity: str = "medium") -> float:
        bases = {"low": 65.0, "medium": 82.0, "high": 93.0, "critical": 98.0}
        return self.realistic_cpu(bases.get(severity, 82.0), 0.04)

    def degraded_latency(self, base_healthy: float, multiplier: float = 10.0) -> float:
        return self.realistic_latency(base_healthy * multiplier, 0.12)

    def degraded_error_rate(self, severity: str = "medium") -> float:
        bases = {"low": 0.08, "medium": 0.35, "high": 0.67, "critical": 0.94}
        return self.realistic_error_rate(bases.get(severity, 0.35), 0.03)

    def connection_overload(self, max_conns: int = 500) -> int:
        return self.realistic_connections(max_conns - random.randint(1, 5), 0.01)

    def healthy_metrics_set(self, base: dict) -> dict:
        return {
            "cpu_percent": self.realistic_cpu(base["cpu"]),
            "memory_mb": self.realistic_memory(base["mem_mb"]),
            "memory_percent": self.realistic_memory_percent(base["mem_pct"]),
            "latency_p50_ms": self.realistic_latency(base["p50"]),
            "latency_p99_ms": self.realistic_latency(base["p99"]),
            "latency_p999_ms": self.realistic_latency(base["p999"]),
            "error_rate": self.realistic_error_rate(base["err"]),
            "requests_per_second": self.realistic_rps(base["rps"]),
            "active_connections": self.realistic_connections(base["conns"]),
        }
