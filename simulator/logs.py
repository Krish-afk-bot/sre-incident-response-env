import random
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from environment.models import LogLine


POSTGRES_ERROR_TEMPLATES = [
    "FATAL: remaining connection slots are reserved for non-replication superuser connections",
    "ERROR: deadlock detected",
    "DETAIL: Process {pid} waits for ShareLock on transaction {txn_id}",
    "ERROR: could not write to file \"pg_wal/{wal_file}\": No space left on device",
    "FATAL: too many connections for role \"app_user\"",
    "LOG: checkpoints are occurring too frequently (every {seconds} seconds)",
    "ERROR: canceling statement due to conflict with recovery",
    "FATAL: the database system is in recovery mode",
    "LOG: recovery is in progress, replication lag: {lag_seconds}s",
    "WARNING: worker process: parallel worker for PID {pid} (PID {worker_pid}) was terminated by signal 9: Killed",
]

REDIS_ERROR_TEMPLATES = [
    "OOM command not allowed when used memory > 'maxmemory'",
    "MISCONF Redis is configured to save RDB snapshots, but is currently unable to persist on disk",
    "ERR max number of clients reached",
    "LOADING Redis is loading the dataset in memory",
    "BUSY Redis is busy running a script. You can only call SCRIPT KILL or SHUTDOWN NOSAVE",
    "WRONGTYPE Operation against a key holding the wrong kind of value",
    "ERR Error compiling script (new function): user_script:1: Attempt to modify a readonly table script",
]

JAVA_ERROR_TEMPLATES = [
    "HikariPool-1 - Connection is not available, request timed out after 30000ms",
    "org.springframework.dao.DataAccessResourceFailureException: Unable to acquire JDBC Connection",
    "java.net.SocketTimeoutException: connect timed out",
    "org.postgresql.util.PSQLException: FATAL: remaining connection slots are reserved",
    "java.lang.NullPointerException at com.company.{service}.handlers.{handler}.process(line {line})",
    "java.lang.OutOfMemoryError: Java heap space",
    "Back-off restarting failed container {service}",
    "org.apache.kafka.clients.consumer.CommitFailedException: Commit cannot be completed since the group has already rebalanced",
    "io.lettuce.core.RedisConnectionException: Unable to connect to {host}:6379",
    "java.util.concurrent.RejectedExecutionException: Task rejected from ThreadPoolExecutor",
]

NGINX_ERROR_TEMPLATES = [
    "upstream timed out (110: Connection timed out) while connecting to upstream",
    "connect() failed (111: Connection refused) while connecting to upstream",
    "no live upstreams while connecting to upstream",
    "upstream prematurely closed connection while reading response header from upstream",
    "client intended to send too large body: {body_size} bytes",
    "limiting requests, excess: {excess} by zone \"{zone}\"",
]

K8S_ERROR_TEMPLATES = [
    "Back-off restarting failed container {container} in pod {pod}",
    "Liveness probe failed: HTTP probe failed with statuscode: 503",
    "Readiness probe failed: connection refused",
    "OOMKilled: Container {container} was OOM killed",
    "CrashLoopBackOff: back-off 5m0s restarting failed container",
    "FailedScheduling: 0/3 nodes are available: 3 Insufficient memory",
]

GC_LOG_TEMPLATES = [
    "GC(young) pause {pause_ms}ms allocation failure",
    "GC(mixed) pause {pause_ms}ms, heap {heap_before}MB->{heap_after}MB",
    "GC(full) pause {pause_ms}ms system.gc()",
    "GC overhead limit exceeded, consider increasing -Xmx",
]

HEALTHY_LOG_TEMPLATES = [
    "Request processed successfully in {duration}ms",
    "Health check passed, status: UP",
    "Cache hit ratio: {ratio}%",
    "Scheduled task completed: {task}",
    "Connection pool stats: active={active}, idle={idle}, total={total}",
]

SERVICE_LOGGERS = {
    "api-gateway": "com.company.ApiGateway",
    "auth-service": "com.company.AuthService",
    "user-service": "com.company.UserService",
    "payment-service": "com.company.PaymentService",
    "notification-service": "com.company.NotificationService",
    "fraud-detector": "com.company.FraudDetector",
    "redis-cache": "redis-server",
    "database-primary": "postgresql",
    "database-replica": "postgresql",
}

THREAD_POOLS = [
    "main", "pool-1-thread-1", "pool-1-thread-2", "pool-2-thread-3",
    "pool-3-thread-7", "pool-3-thread-12", "pool-4-thread-1",
    "http-nio-8080-exec-1", "http-nio-8080-exec-5", "http-nio-8080-exec-12",
    "scheduling-1", "HikariPool-1 housekeeper", "lettuce-eventExecutorLoop-1",
]


class LogGenerator:
    def __init__(self):
        self.base_time = datetime(2024, 1, 15, 14, 20, 0)

    def set_base_time(self, dt: datetime):
        self.base_time = dt

    def _timestamp(self, offset_seconds: float) -> str:
        t = self.base_time + timedelta(seconds=offset_seconds)
        return t.strftime("%Y-%m-%d %H:%M:%S.") + f"{t.microsecond // 1000:03d}"

    def _thread(self) -> str:
        return random.choice(THREAD_POOLS)

    def _format_template(self, template: str, service: str = "") -> str:
        replacements = {
            "{pid}": str(random.randint(10000, 60000)),
            "{txn_id}": str(random.randint(8000, 15000)),
            "{wal_file}": f"00000001000000{random.randint(10, 99):02d}000000{random.randint(10, 99):02d}",
            "{seconds}": str(random.randint(8, 25)),
            "{lag_seconds}": str(random.randint(120, 2400)),
            "{worker_pid}": str(random.randint(40000, 65000)),
            "{service}": service.replace("-", "_"),
            "{handler}": random.choice(["RequestHandler", "AuthHandler", "PaymentProcessor", "UserManager"]),
            "{line}": str(random.randint(100, 500)),
            "{host}": "redis-cache.internal",
            "{body_size}": str(random.randint(10000000, 50000000)),
            "{excess}": f"{random.uniform(0.1, 5.0):.3f}",
            "{zone}": "api_rate_limit",
            "{container}": service,
            "{pod}": f"{service}-{random.choice('abcdef')}{random.randint(1,9)}{random.choice('xyz')}{random.randint(10,99)}-{random.choice('mnpqr')}{random.randint(1,9)}",
            "{pause_ms}": f"{random.uniform(50, 800):.1f}",
            "{heap_before}": str(random.randint(1500, 3500)),
            "{heap_after}": str(random.randint(800, 1500)),
            "{duration}": str(random.randint(2, 45)),
            "{ratio}": f"{random.uniform(85, 99):.1f}",
            "{task}": random.choice(["cleanup_expired_sessions", "metrics_flush", "heartbeat_check", "log_rotation"]),
            "{active}": str(random.randint(5, 20)),
            "{idle}": str(random.randint(10, 40)),
            "{total}": str(random.randint(20, 50)),
        }
        result = template
        for key, value in replacements.items():
            result = result.replace(key, value)
        return result

    def generate_error_logs(self, service: str, error_type: str, count: int = 5, start_offset: float = 0.0) -> List[LogLine]:
        templates = self._get_templates_for_error(error_type, service)
        logs = []
        for i in range(count):
            template = random.choice(templates)
            offset = start_offset + i * random.uniform(0.3, 2.5)
            exception_text = None
            if "Exception" in template or "Error" in template:
                exception_text = self._generate_stack_trace(service, template)
            logs.append(LogLine(
                timestamp=self._timestamp(offset),
                level="ERROR",
                thread=self._thread(),
                logger=SERVICE_LOGGERS.get(service, f"com.company.{service}"),
                message=self._format_template(template, service),
                exception=exception_text,
            ))
        return logs

    def generate_warning_logs(self, service: str, count: int = 3, start_offset: float = 0.0) -> List[LogLine]:
        templates = [
            "Connection pool utilization at {ratio}%",
            "Slow query detected: {duration}ms",
            "Retry attempt {active} of 3 for downstream call",
            "Circuit breaker state: HALF_OPEN for {service}",
            "Response time degradation detected: p99={duration}ms",
        ]
        logs = []
        for i in range(count):
            offset = start_offset + i * random.uniform(1.0, 5.0)
            logs.append(LogLine(
                timestamp=self._timestamp(offset),
                level="WARN",
                thread=self._thread(),
                logger=SERVICE_LOGGERS.get(service, f"com.company.{service}"),
                message=self._format_template(random.choice(templates), service),
            ))
        return logs

    def generate_healthy_logs(self, service: str, count: int = 5, start_offset: float = 0.0) -> List[LogLine]:
        logs = []
        for i in range(count):
            offset = start_offset + i * random.uniform(2.0, 8.0)
            logs.append(LogLine(
                timestamp=self._timestamp(offset),
                level="INFO",
                thread=self._thread(),
                logger=SERVICE_LOGGERS.get(service, f"com.company.{service}"),
                message=self._format_template(random.choice(HEALTHY_LOG_TEMPLATES), service),
            ))
        return logs

    def generate_red_herring_logs(self, service: str, herring_type: str = "gc", count: int = 3, start_offset: float = 0.0) -> List[LogLine]:
        if herring_type == "gc":
            templates = GC_LOG_TEMPLATES
            level = "INFO"
        elif herring_type == "warning":
            templates = [
                "Temporary network blip detected, auto-recovered",
                "DNS resolution slow for {host}, resolved in {duration}ms",
                "Thread pool queue depth temporarily at {active}",
            ]
            level = "WARN"
        else:
            templates = HEALTHY_LOG_TEMPLATES
            level = "INFO"

        logs = []
        for i in range(count):
            offset = start_offset + i * random.uniform(1.0, 4.0)
            logs.append(LogLine(
                timestamp=self._timestamp(offset),
                level=level,
                thread=self._thread(),
                logger=SERVICE_LOGGERS.get(service, f"com.company.{service}"),
                message=self._format_template(random.choice(templates), service),
            ))
        return logs

    def _get_templates_for_error(self, error_type: str, service: str) -> List[str]:
        mapping = {
            "connection_pool_exhaustion": POSTGRES_ERROR_TEMPLATES[:5] + JAVA_ERROR_TEMPLATES[:4],
            "memory_exhaustion_wrong_eviction_policy": REDIS_ERROR_TEMPLATES[:3],
            "disk_full": [POSTGRES_ERROR_TEMPLATES[3]],
            "cpu_overload": JAVA_ERROR_TEMPLATES[5:7] + K8S_ERROR_TEMPLATES[3:5],
            "bad_deploy_null_pointer": [JAVA_ERROR_TEMPLATES[4]] + K8S_ERROR_TEMPLATES[:2],
            "bad_deploy_infinite_loop": JAVA_ERROR_TEMPLATES[5:7] + K8S_ERROR_TEMPLATES[3:5],
            "dependency_timeout": JAVA_ERROR_TEMPLATES[2:4] + NGINX_ERROR_TEMPLATES[:3],
            "queue_backup": [
                "Queue depth: {active} messages, consumers: 2, lag growing",
                "Consumer group rebalance triggered, commit failed",
                JAVA_ERROR_TEMPLATES[7],
            ],
            "replica_lag": [POSTGRES_ERROR_TEMPLATES[8], POSTGRES_ERROR_TEMPLATES[6]],
            "oom_killed": JAVA_ERROR_TEMPLATES[5:6] + K8S_ERROR_TEMPLATES[3:4],
            "config_error": REDIS_ERROR_TEMPLATES[1:3],
            "redis_connection": REDIS_ERROR_TEMPLATES[2:3] + JAVA_ERROR_TEMPLATES[8:9],
            "gateway_timeout": NGINX_ERROR_TEMPLATES[:4],
        }
        result = mapping.get(error_type, JAVA_ERROR_TEMPLATES[:3])
        return result if result else JAVA_ERROR_TEMPLATES[:3]

    def _generate_stack_trace(self, service: str, error_msg: str) -> str:
        svc_pkg = service.replace("-", ".")
        lines = [
            f"    at com.company.{svc_pkg}.handlers.RequestHandler.process(RequestHandler.java:{random.randint(80, 300)})",
            f"    at com.company.{svc_pkg}.filters.AuthFilter.doFilter(AuthFilter.java:{random.randint(40, 120)})",
            f"    at org.springframework.web.servlet.FrameworkServlet.service(FrameworkServlet.java:{random.randint(800, 1000)})",
            f"    at javax.servlet.http.HttpServlet.service(HttpServlet.java:{random.randint(700, 900)})",
            f"    at org.apache.catalina.core.ApplicationFilterChain.doFilter(ApplicationFilterChain.java:{random.randint(150, 250)})",
            f"    at java.base/java.lang.Thread.run(Thread.java:{random.randint(800, 900)})",
        ]
        return "\n".join(lines[:random.randint(3, 6)])
