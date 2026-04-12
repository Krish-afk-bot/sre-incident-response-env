import random
import shlex
from typing import Dict, List, Tuple, Optional, Any


class CommandResult:
    def __init__(self, stdout: str = "", stderr: str = "", success: bool = True,
                 state_updates: Dict[str, Any] = None, destructive_level: str = None):
        self.stdout = stdout
        self.stderr = stderr
        self.success = success
        self.state_updates = state_updates or {}
        self.destructive_level = destructive_level


class CommandExecutor:
    def __init__(self, infrastructure):
        self.infra = infrastructure
        self.command_handlers = {
            "redis-cli": self._handle_redis_cli,
            "kubectl": self._handle_kubectl,
            "systemctl": self._handle_systemctl,
            "df": self._handle_df,
            "free": self._handle_free,
            "top": self._handle_top,
            "ps": self._handle_ps,
            "netstat": self._handle_netstat,
            "curl": self._handle_curl,
        }

    def execute(self, command: str) -> CommandResult:
        try:
            parts = shlex.split(command)
        except ValueError as e:
            return CommandResult(stderr=f"bash: syntax error: {e}", success=False)

        if not parts:
            return CommandResult(stderr="bash: no command provided", success=False)

        base_cmd = parts[0]
        handler = self.command_handlers.get(base_cmd)
        if handler is None:
            return CommandResult(stderr=f"bash: {base_cmd}: command not found", success=False)

        return handler(parts)

    def _handle_redis_cli(self, parts: List[str]) -> CommandResult:
        if len(parts) < 2:
            return CommandResult(stderr="ERR wrong number of arguments", success=False)

        sub = parts[1].upper()

        if sub == "CONFIG" and len(parts) >= 4 and parts[2].upper() == "SET":
            key = parts[3].lower() if len(parts) > 3 else ""
            value = parts[4] if len(parts) > 4 else ""

            if key == "maxmemory-policy":
                valid_policies = ["volatile-lru", "allkeys-lru", "volatile-lfu", "allkeys-lfu",
                                  "volatile-random", "allkeys-random", "volatile-ttl", "noeviction"]
                if value.lower() not in valid_policies:
                    return CommandResult(stderr=f"ERR Invalid argument '{value}' for CONFIG SET 'maxmemory-policy'", success=False)
                updates = {
                    "redis-cache": {
                        "memory_percent": round(random.uniform(38.0, 48.0), 1),
                        "status": "healthy",
                        "error_rate": round(random.uniform(0.0, 0.005), 4),
                    }
                }
                return CommandResult(stdout="OK", state_updates=updates)

            elif key == "maxmemory":
                updates = {
                    "redis-cache": {
                        "memory_percent": round(random.uniform(35.0, 55.0), 1),
                    }
                }
                return CommandResult(stdout="OK", state_updates=updates)

            elif key == "maxclients":
                try:
                    int(value)
                except ValueError:
                    return CommandResult(stderr=f"ERR Invalid argument '{value}' for CONFIG SET 'maxclients'", success=False)
                updates = {
                    "redis-cache": {
                        "active_connections": random.randint(400, 600),
                        "status": "healthy",
                        "error_rate": round(random.uniform(0.0, 0.003), 4),
                    }
                }
                return CommandResult(stdout="OK", state_updates=updates)

            else:
                return CommandResult(stdout="OK")

        elif sub == "CONFIG" and len(parts) >= 3 and parts[2].upper() == "GET":
            key = parts[3] if len(parts) > 3 else "*"
            return CommandResult(stdout=f"1) \"{key}\"\n2) \"current-value\"")

        elif sub == "FLUSHDB":
            updates = {
                "redis-cache": {
                    "memory_percent": round(random.uniform(5.0, 15.0), 1),
                    "memory_mb": round(random.uniform(100, 300), 1),
                }
            }
            return CommandResult(
                stdout="OK",
                state_updates=updates,
                destructive_level="high",
            )

        elif sub == "FLUSHALL":
            updates = {
                "redis-cache": {
                    "memory_percent": round(random.uniform(2.0, 8.0), 1),
                    "memory_mb": round(random.uniform(50, 150), 1),
                }
            }
            return CommandResult(
                stdout="OK",
                state_updates=updates,
                destructive_level="catastrophic",
            )

        elif sub == "INFO":
            section = parts[2] if len(parts) > 2 else "all"
            state = self.infra.service_states.get("redis-cache", {})
            mem_mb = state.get("memory_mb", 2048)
            mem_pct = state.get("memory_percent", 64)
            conns = state.get("active_connections", 890)
            info_output = (
                f"# Memory\n"
                f"used_memory:{int(mem_mb * 1024 * 1024)}\n"
                f"used_memory_human:{mem_mb:.1f}M\n"
                f"used_memory_peak:{int(mem_mb * 1.1 * 1024 * 1024)}\n"
                f"maxmemory:2147483648\n"
                f"maxmemory_policy:noeviction\n"
                f"mem_fragmentation_ratio:{random.uniform(1.0, 1.5):.2f}\n\n"
                f"# Clients\n"
                f"connected_clients:{conns}\n"
                f"blocked_clients:{random.randint(0, 5)}\n"
                f"maxclients:500\n\n"
                f"# Stats\n"
                f"total_connections_received:{random.randint(50000, 200000)}\n"
                f"total_commands_processed:{random.randint(1000000, 5000000)}\n"
                f"keyspace_hits:{random.randint(800000, 4000000)}\n"
                f"keyspace_misses:{random.randint(50000, 500000)}\n"
            )
            return CommandResult(stdout=info_output)

        elif sub == "DEBUG" and len(parts) >= 3 and parts[2].upper() == "SLEEP":
            return CommandResult(stdout="OK")

        elif sub == "PING":
            return CommandResult(stdout="PONG")

        else:
            return CommandResult(stderr=f"ERR unknown command '{' '.join(parts[1:])}'", success=False)

    def _handle_kubectl(self, parts: List[str]) -> CommandResult:
        if len(parts) < 2:
            return CommandResult(stderr="error: no command specified", success=False)

        sub = parts[1]

        if sub == "rollout" and len(parts) >= 4:
            action = parts[2]
            target = parts[3] if len(parts) > 3 else ""

            if action == "restart":
                svc_name = target.replace("deployment/", "").replace("deploy/", "")
                if svc_name in self.infra.service_states:
                    updates = {
                        svc_name: {
                            "status": "healthy",
                            "error_rate": round(random.uniform(0.0, 0.005), 4),
                            "latency_p99_ms": round(random.uniform(80, 250), 1),
                            "latency_p50_ms": round(random.uniform(10, 50), 1),
                            "latency_p999_ms": round(random.uniform(200, 600), 1),
                        }
                    }
                    return CommandResult(
                        stdout=f"deployment.apps/{svc_name} restarted",
                        state_updates=updates,
                    )
                return CommandResult(stderr=f"Error from server (NotFound): deployments.apps \"{svc_name}\" not found", success=False)

            elif action == "undo":
                svc_name = target.replace("deployment/", "").replace("deploy/", "")
                if svc_name in self.infra.service_states:
                    updates = {
                        svc_name: {
                            "status": "healthy",
                            "error_rate": round(random.uniform(0.0, 0.003), 4),
                            "latency_p99_ms": round(random.uniform(60, 200), 1),
                        }
                    }
                    return CommandResult(
                        stdout=f"deployment.apps/{svc_name} rolled back",
                        state_updates=updates,
                    )
                return CommandResult(stderr=f"Error from server (NotFound): deployments.apps \"{svc_name}\" not found", success=False)

        elif sub == "scale" and len(parts) >= 4:
            target = parts[2].replace("deployment/", "")
            replicas = None
            for p in parts:
                if p.startswith("--replicas="):
                    try:
                        replicas = int(p.split("=")[1])
                    except ValueError:
                        return CommandResult(stderr="error: invalid value for --replicas", success=False)
            if replicas is not None and target in self.infra.service_states:
                updates = {target: {"instances": replicas, "healthy_instances": replicas}}
                return CommandResult(stdout=f"deployment.apps/{target} scaled", state_updates=updates)
            return CommandResult(stderr="error: required flag --replicas not set", success=False)

        elif sub == "get" and len(parts) >= 3 and parts[2] == "pods":
            namespace = ""
            for i, p in enumerate(parts):
                if p == "-n" and i + 1 < len(parts):
                    namespace = parts[i + 1]
            lines = ["NAME                              READY   STATUS    RESTARTS   AGE"]
            for svc, state in self.infra.service_states.items():
                status_map = {"healthy": "Running", "degraded": "Running", "down": "CrashLoopBackOff", "unknown": "Unknown"}
                k8s_status = status_map.get(state["status"], "Unknown")
                instances = state.get("instances", 1)
                restarts = random.randint(0, 3) if state["status"] == "healthy" else random.randint(5, 47)
                for j in range(min(instances, 2)):
                    pod_id = f"{random.choice('abcdef')}{random.randint(1,9)}{random.choice('xyz')}{random.randint(10,99)}"
                    suffix = f"{random.choice('mnpqr')}{random.randint(1,9)}"
                    ready = "1/1" if state["status"] == "healthy" else "0/1"
                    age = f"{random.randint(1, 30)}d"
                    lines.append(f"{svc}-{pod_id}-{suffix:<10s} {ready}     {k8s_status:<18s} {restarts:<10d} {age}")
            return CommandResult(stdout="\n".join(lines))

        elif sub == "describe" and len(parts) >= 4:
            resource_type = parts[2]
            resource_name = parts[3]
            return CommandResult(stdout=f"Name: {resource_name}\nNamespace: default\nStatus: Running\nIP: 10.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}\nNode: worker-{random.randint(1,3)}\n")

        elif sub == "logs" and len(parts) >= 3:
            target = parts[2]
            svc_name = target.split("-")[0] + "-" + target.split("-")[1] if "-" in target else target
            return CommandResult(stdout=f"[INFO] {svc_name} starting...\n[INFO] Health check passed\n[WARN] High memory usage detected\n")

        elif sub == "delete" and len(parts) >= 4:
            if parts[2] == "pod":
                return CommandResult(stdout=f"pod \"{parts[3]}\" deleted")
            return CommandResult(stderr=f"error: unknown resource type \"{parts[2]}\"", success=False)

        return CommandResult(stderr=f"error: unknown command \"{sub}\"", success=False)

    def _handle_systemctl(self, parts: List[str]) -> CommandResult:
        if len(parts) < 3:
            return CommandResult(stderr="systemctl: missing argument", success=False)

        action = parts[1]
        service = parts[2]

        if action == "restart":
            svc_name = service.replace(".service", "")
            if svc_name in self.infra.service_states:
                updates = {
                    svc_name: {
                        "status": "healthy",
                        "error_rate": round(random.uniform(0.0, 0.005), 4),
                    }
                }
                return CommandResult(stdout="", state_updates=updates)
            return CommandResult(stderr=f"Failed to restart {service}: Unit {service} not found.", success=False)

        elif action == "stop":
            svc_name = service.replace(".service", "")
            if svc_name in self.infra.service_states:
                updates = {svc_name: {"status": "down", "requests_per_second": 0.0, "error_rate": 1.0}}
                return CommandResult(stdout="", state_updates=updates)
            return CommandResult(stderr=f"Failed to stop {service}: Unit {service} not found.", success=False)

        elif action == "status":
            svc_name = service.replace(".service", "")
            if svc_name in self.infra.service_states:
                state = self.infra.service_states[svc_name]
                active = "active (running)" if state["status"] in ("healthy", "degraded") else "inactive (dead)"
                pid = random.randint(1000, 65000)
                return CommandResult(stdout=(
                    f"● {service}\n"
                    f"   Loaded: loaded (/etc/systemd/system/{service}; enabled)\n"
                    f"   Active: {active} since Mon 2024-01-15 10:00:00 UTC\n"
                    f" Main PID: {pid}\n"
                    f"    Tasks: {random.randint(10, 60)}\n"
                    f"   Memory: {state.get('memory_mb', 512):.1f}M\n"
                    f"      CPU: {state.get('cpu_percent', 10):.1f}%\n"
                ))
            return CommandResult(stderr=f"Unit {service} could not be found.", success=False)

        return CommandResult(stderr=f"systemctl: unknown action '{action}'", success=False)

    def _handle_df(self, parts: List[str]) -> CommandResult:
        output = (
            "Filesystem      Size  Used Avail Use% Mounted on\n"
            f"/dev/sda1        100G   {random.randint(40, 60)}G   {random.randint(30, 50)}G  {random.randint(50, 70)}% /\n"
            f"/dev/sdb1        500G  {random.randint(200, 480)}G   {random.randint(10, 290)}G  {random.randint(40, 99)}% /data\n"
            "tmpfs             16G  1.2G   15G   8% /tmp\n"
        )
        db_state = self.infra.service_states.get("database-primary", {})
        if db_state.get("status") == "down" or db_state.get("error_rate", 0) > 0.5:
            output = (
                "Filesystem      Size  Used Avail Use% Mounted on\n"
                f"/dev/sda1        100G   92G   8.0G  92% /\n"
                f"/dev/sdb1        500G  498G   2.0G  100% /data\n"
                "tmpfs             16G  1.2G   15G   8% /tmp\n"
            )
        return CommandResult(stdout=output)

    def _handle_free(self, parts: List[str]) -> CommandResult:
        total = 16384
        used = random.randint(8000, 14000)
        free_mem = total - used
        output = (
            "              total        used        free      shared  buff/cache   available\n"
            f"Mem:          {total}       {used}       {free_mem}         234        {random.randint(2000, 4000)}       {free_mem + 1000}\n"
            f"Swap:          4096        {random.randint(0, 500)}       {4096 - random.randint(0, 500)}\n"
        )
        return CommandResult(stdout=output)

    def _handle_top(self, parts: List[str]) -> CommandResult:
        lines = [
            f"top - 14:23:11 up 47 days, 3:12,  2 users,  load average: {random.uniform(0.5, 48):.2f}, {random.uniform(0.5, 45):.2f}, {random.uniform(0.5, 42):.2f}",
            f"Tasks: {random.randint(180, 350)} total,   {random.randint(1, 5)} running, {random.randint(150, 300)} sleeping,   0 stopped,   0 zombie",
            f"%Cpu(s): {random.uniform(5, 95):.1f} us,  {random.uniform(1, 10):.1f} sy,  0.0 ni, {random.uniform(5, 80):.1f} id,  0.0 wa",
            f"MiB Mem :  16384.0 total,  {random.uniform(1000, 8000):.1f} free,  {random.uniform(4000, 12000):.1f} used,  {random.uniform(1000, 4000):.1f} buff/cache",
            "",
            "    PID USER      PR  NI    VIRT    RES    SHR S  %CPU  %MEM     TIME+ COMMAND",
        ]
        for svc, state in list(self.infra.service_states.items())[:8]:
            pid = random.randint(1000, 65000)
            cpu = state.get("cpu_percent", 10)
            mem = state.get("memory_percent", 20)
            lines.append(f"  {pid} app       20   0 {random.randint(1, 8)}g {int(state.get('memory_mb', 512))}m  {random.randint(10, 100)}m S {cpu:5.1f} {mem:5.1f}  {random.randint(10, 999)}:{random.randint(10, 59):02d}.{random.randint(10, 99)} {svc}")
        return CommandResult(stdout="\n".join(lines))

    def _handle_ps(self, parts: List[str]) -> CommandResult:
        lines = ["USER       PID %CPU %MEM    VSZ   RSS TTY      STAT START   TIME COMMAND"]
        for svc, state in self.infra.service_states.items():
            pid = random.randint(1000, 65000)
            cpu = state.get("cpu_percent", 10)
            mem = state.get("memory_percent", 20)
            lines.append(f"app      {pid}  {cpu:.1f}  {mem:.1f} {random.randint(1000000, 8000000)} {int(state.get('memory_mb', 512) * 1024)} ?        Sl   10:00 {random.randint(10, 500)}:{random.randint(10, 59):02d} java -jar {svc}.jar")
        return CommandResult(stdout="\n".join(lines))

    def _handle_netstat(self, parts: List[str]) -> CommandResult:
        lines = ["Proto Recv-Q Send-Q Local Address           Foreign Address         State"]
        ports = {"api-gateway": 8080, "auth-service": 8081, "user-service": 8082,
                 "payment-service": 8083, "redis-cache": 6379, "database-primary": 5432}
        for svc, port in ports.items():
            state_s = self.infra.service_states.get(svc, {})
            conns = state_s.get("active_connections", 10)
            for _ in range(min(conns // 50, 5)):
                remote_port = random.randint(30000, 65000)
                tcp_state = random.choice(["ESTABLISHED", "TIME_WAIT", "CLOSE_WAIT"]) if state_s.get("status") != "healthy" else "ESTABLISHED"
                lines.append(f"tcp        0      0 0.0.0.0:{port}            10.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}:{remote_port}       {tcp_state}")
        return CommandResult(stdout="\n".join(lines))

    def _handle_curl(self, parts: List[str]) -> CommandResult:
        url = None
        for p in parts[1:]:
            if not p.startswith("-"):
                url = p
                break
        if url is None:
            return CommandResult(stderr="curl: no URL specified", success=False)

        for svc, state in self.infra.service_states.items():
            if svc in url:
                if state["status"] == "healthy":
                    return CommandResult(stdout='{"status":"UP","checks":[]}')
                elif state["status"] == "degraded":
                    return CommandResult(stdout='{"status":"DEGRADED","checks":[{"name":"db","status":"DOWN"}]}')
                else:
                    return CommandResult(stderr=f"curl: (7) Failed to connect to {svc} port 8080: Connection refused", success=False)

        return CommandResult(stdout='{"status":"UP"}')
