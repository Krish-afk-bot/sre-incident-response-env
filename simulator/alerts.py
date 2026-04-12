import random
from typing import List, Dict, Any
from datetime import datetime, timedelta
from environment.models import Alert, SeverityLevel


ALERT_TEMPLATES = {
    "cpu_high": {
        "metric": "cpu_percent",
        "threshold": 85.0,
        "severity": SeverityLevel.WARNING,
        "message_template": "CPU usage {value}% exceeds threshold {threshold}%",
    },
    "cpu_critical": {
        "metric": "cpu_percent",
        "threshold": 95.0,
        "severity": SeverityLevel.CRITICAL,
        "message_template": "CRITICAL: CPU usage {value}% exceeds {threshold}%",
    },
    "memory_high": {
        "metric": "memory_percent",
        "threshold": 80.0,
        "severity": SeverityLevel.WARNING,
        "message_template": "Memory usage {value}% exceeds threshold {threshold}%",
    },
    "memory_critical": {
        "metric": "memory_percent",
        "threshold": 95.0,
        "severity": SeverityLevel.CRITICAL,
        "message_template": "CRITICAL: Memory usage {value}% exceeds {threshold}%",
    },
    "error_rate_high": {
        "metric": "error_rate",
        "threshold": 0.05,
        "severity": SeverityLevel.HIGH,
        "message_template": "Error rate {value_pct}% exceeds threshold {threshold_pct}%",
    },
    "error_rate_critical": {
        "metric": "error_rate",
        "threshold": 0.50,
        "severity": SeverityLevel.CRITICAL,
        "message_template": "CRITICAL: Error rate {value_pct}% exceeds {threshold_pct}%",
    },
    "latency_high": {
        "metric": "latency_p99_ms",
        "threshold": 1000.0,
        "severity": SeverityLevel.WARNING,
        "message_template": "P99 latency {value}ms exceeds threshold {threshold}ms",
    },
    "latency_critical": {
        "metric": "latency_p99_ms",
        "threshold": 5000.0,
        "severity": SeverityLevel.CRITICAL,
        "message_template": "CRITICAL: P99 latency {value}ms exceeds {threshold}ms",
    },
    "connections_high": {
        "metric": "active_connections",
        "threshold": 450,
        "severity": SeverityLevel.HIGH,
        "message_template": "Active connections {value} approaching limit {threshold}",
    },
    "service_down": {
        "metric": "status",
        "threshold": 0,
        "severity": SeverityLevel.CRITICAL,
        "message_template": "Service {service} is DOWN - all health checks failing",
    },
}


class AlertGenerator:
    def __init__(self):
        self.base_time = datetime(2024, 1, 15, 14, 20, 0)

    def set_base_time(self, dt: datetime):
        self.base_time = dt

    def generate_alerts_from_metrics(self, service: str, metrics: Dict[str, Any], offset_seconds: float = 0.0) -> List[Alert]:
        alerts = []
        cpu = metrics.get("cpu_percent", 0)
        if cpu >= 95:
            alerts.append(self._make_alert("cpu_critical", service, cpu, offset_seconds))
        elif cpu >= 85:
            alerts.append(self._make_alert("cpu_high", service, cpu, offset_seconds))

        mem = metrics.get("memory_percent", 0)
        if mem >= 95:
            alerts.append(self._make_alert("memory_critical", service, mem, offset_seconds))
        elif mem >= 80:
            alerts.append(self._make_alert("memory_high", service, mem, offset_seconds))

        err = metrics.get("error_rate", 0)
        if err >= 0.50:
            alerts.append(self._make_alert("error_rate_critical", service, err, offset_seconds))
        elif err >= 0.05:
            alerts.append(self._make_alert("error_rate_high", service, err, offset_seconds))

        lat = metrics.get("latency_p99_ms", 0)
        if lat >= 5000:
            alerts.append(self._make_alert("latency_critical", service, lat, offset_seconds))
        elif lat >= 1000:
            alerts.append(self._make_alert("latency_high", service, lat, offset_seconds))

        conns = metrics.get("active_connections", 0)
        if conns >= 450:
            alerts.append(self._make_alert("connections_high", service, conns, offset_seconds))

        status = metrics.get("status", "healthy")
        if status == "down":
            alerts.append(self._make_alert("service_down", service, 0, offset_seconds))

        return alerts

    def generate_custom_alert(self, service: str, severity: SeverityLevel, message: str, metric: str = "custom", value: float = 0.0, threshold: float = 0.0, offset_seconds: float = 0.0) -> Alert:
        fired_at = self.base_time + timedelta(seconds=offset_seconds + random.uniform(0, 5))
        return Alert(
            severity=severity,
            service=service,
            metric=metric,
            value=round(value, 2),
            threshold=round(threshold, 2),
            fired_at=fired_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            message=message,
        )

    def _make_alert(self, alert_type: str, service: str, value: float, offset_seconds: float) -> Alert:
        template = ALERT_TEMPLATES[alert_type]
        fired_at = self.base_time + timedelta(seconds=offset_seconds + random.uniform(0, 10))

        value_pct = round(value * 100, 1) if value <= 1.0 and "rate" in template["metric"] else round(value, 1)
        threshold = template["threshold"]
        threshold_pct = round(threshold * 100, 1) if threshold <= 1.0 and "rate" in template["metric"] else threshold

        message = template["message_template"].format(
            value=round(value, 1),
            threshold=threshold,
            value_pct=value_pct,
            threshold_pct=threshold_pct,
            service=service,
        )

        return Alert(
            severity=template["severity"],
            service=service,
            metric=template["metric"],
            value=round(value, 4),
            threshold=threshold,
            fired_at=fired_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            message=message,
        )
