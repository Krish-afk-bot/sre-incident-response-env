import random
from typing import Dict, Any, Optional, List
from environment.models import (
    Observation, Action, StepResult, EnvironmentState,
    ServiceMetrics, LogLine, Alert, Reward, RewardBreakdown, PenaltyBreakdown,
    GroundTruth, RootCauseCategory, SeverityLevel,
)
from environment.episode import EpisodeManager
from environment.reward import RewardEngine
from simulator.infrastructure import InfrastructureSimulator
from simulator.logs import LogGenerator
from simulator.alerts import AlertGenerator
from simulator.commands import CommandExecutor
from tasks.easy import get_easy_scenario
from tasks.medium import get_medium_scenario
from tasks.hard import get_hard_scenario


TASK_CONFIG = {
    "easy": {"max_steps": 10, "get_scenario": get_easy_scenario},
    "medium": {"max_steps": 12, "get_scenario": get_medium_scenario},
    "hard": {"max_steps": 15, "get_scenario": get_hard_scenario},
}

AVAILABLE_ACTIONS = {
    "easy": ["diagnose", "query_logs", "query_metrics"],
    "medium": ["diagnose", "query_logs", "query_metrics", "query_dependency_graph"],
    "hard": ["diagnose", "execute_fix", "query_logs", "query_metrics", "query_dependency_graph"],
}


class SREEnvironment:
    def __init__(self):
        self.infra = InfrastructureSimulator()
        self.log_gen = LogGenerator()
        self.alert_gen = AlertGenerator()
        self.cmd_executor = CommandExecutor(self.infra)
        self.reward_engine = RewardEngine()
        self.episode: Optional[EpisodeManager] = None
        self.scenario: Optional[Dict[str, Any]] = None
        self.ground_truth: Optional[Dict[str, Any]] = None
        self.scenario_logs: Dict[str, List[LogLine]] = {}

    def reset(self, task_id: str, seed: Optional[int] = None) -> Observation:
        """
        Start a fresh episode.
        seed is always converted to int — never stays None.
        task_id defaults to 'easy' if invalid value passed.
        """
        import random
        import uuid

        # ── Sanitize inputs — never allow None or invalid values ──────────
        
        # Always ensure seed is a valid integer
        if seed is None:
            seed = random.randint(0, 999999)
        try:
            seed = int(seed)
        except (TypeError, ValueError):
            seed = random.randint(0, 999999)

        # Always ensure task_id is valid
        if task_id not in TASK_CONFIG:
            task_id = "easy"

        config = TASK_CONFIG[task_id]
        
        # ── Initialize episode ────────────────────────────────────────────

        # Select variant safely
        variant = seed % 20

        try:
            self.scenario = config["get_scenario"](variant, seed)
        except Exception:
            # Fallback — use seed 42 if scenario loading fails
            self.scenario = config["get_scenario"](42 % 20, 42)
            seed = 42

        self.ground_truth = self.scenario["ground_truth"]

        self.infra.apply_scenario(self.scenario, seed)
        self.reward_engine.reset(task_id)

        self.episode = EpisodeManager(
            task_id=task_id,
            scenario_id=self.scenario["id"],
            max_steps=config["max_steps"],
        )

        self._generate_scenario_logs(seed)

        return self._build_observation()

    def step(self, action: Action) -> StepResult:
        if self.episode is None:
            raise RuntimeError("Environment not initialized. Call reset() first.")
        if self.episode.done:
            raise RuntimeError("Episode is done. Call reset() to start a new episode.")

        command_results = []

        if action.action_type == "query_logs":
            pass
        elif action.action_type == "query_metrics":
            pass
        elif action.action_type == "query_dependency_graph":
            pass
        elif action.action_type == "execute_fix":
            if self.episode.task_id != "hard":
                raise ValueError("execute_fix is only available for task 'hard'")
            command_results = self._execute_commands(action.commands or [])
        elif action.action_type == "diagnose":
            if action.root_cause_service == self.ground_truth["root_cause_service"]:
                if self.episode.task_id in ("easy", "medium"):
                    self.episode.mark_done()
                elif self.episode.task_id == "hard" and self.episode.diagnosed:
                    pass

        episode_state = self.episode.get_state()
        episode_state["infrastructure_state"] = {
            svc: self.infra.service_states[svc]
            for svc in self.infra.service_states
        }

        reward = self.reward_engine.calculate_reward(
            task_id=self.episode.task_id,
            action=action,
            ground_truth=self.ground_truth,
            episode_state=episode_state,
            command_results=command_results,
        )

        self.episode.record_step(action, reward.value, self.ground_truth)

        if action.action_type == "execute_fix" and command_results:
            all_recovered = self._check_recovery()
            if all_recovered:
                self.episode.mark_done()

        obs = self._build_observation()

        info = {
            "action_type": action.action_type,
            "step": self.episode.step_count,
        }
        if command_results:
            info["command_results"] = [
                {"stdout": r.get("stdout", ""), "stderr": r.get("stderr", ""), "success": r.get("success", False)}
                for r in command_results
            ]
        if self.episode.done:
            info["ground_truth"] = self.ground_truth
            info["final_score"] = round(self.episode.total_reward, 4)

        return StepResult(
            observation=obs,
            reward=reward,
            done=self.episode.done,
            info=info,
        )

    def state(self) -> EnvironmentState:
        if self.episode is None:
            raise RuntimeError("Environment not initialized. Call reset() first.")

        gt = None
        if self.episode.done:
            gt = {
                "root_cause_service": self.ground_truth["root_cause_service"],
                "root_cause_category": self.ground_truth["root_cause_category"].value
                    if hasattr(self.ground_truth["root_cause_category"], "value")
                    else str(self.ground_truth["root_cause_category"]),
                "victim_services": self.ground_truth.get("victim_services", []),
                "cascade_chain": self.ground_truth.get("cascade_chain", []),
            }

        return EnvironmentState(
            episode_id=self.episode.episode_id,
            task_id=self.episode.task_id,
            scenario_id=self.episode.scenario_id,
            step_count=self.episode.step_count,
            done=self.episode.done,
            total_reward=round(self.episode.total_reward, 4),
            infrastructure=self.infra.get_all_metrics(),
            ground_truth=gt,
        )

    def _build_observation(self) -> Observation:
        metrics = self.infra.get_all_metrics()

        alerts = []
        for svc_name, svc_state in self.infra.service_states.items():
            svc_alerts = self.alert_gen.generate_alerts_from_metrics(svc_name, svc_state)
            alerts.extend(svc_alerts)
        alerts.sort(key=lambda a: a.fired_at)

        logs = {}
        for svc_name in self.infra.service_states:
            svc_logs = self.scenario_logs.get(svc_name, [])
            logs[svc_name] = svc_logs

        return Observation(
            task_id=self.episode.task_id,
            scenario_id=self.episode.scenario_id,
            episode_id=self.episode.episode_id,
            step=self.episode.step_count,
            max_steps=self.episode.get_state()["step_count"] + (TASK_CONFIG[self.episode.task_id]["max_steps"] - self.episode.step_count),
            alerts=alerts,
            metrics=metrics,
            logs=logs,
            available_actions=AVAILABLE_ACTIONS.get(self.episode.task_id, []),
            previous_actions=[Action(**a) for a in self.episode.action_history],
            previous_rewards=self.episode.reward_history,
            done=self.episode.done,
            info={},
        )

    def _generate_scenario_logs(self, seed: int):
        random.seed(seed + 500)
        self.scenario_logs = {}

        error_log_config = self.scenario.get("error_log_config", {})
        red_herrings = self.scenario.get("red_herrings", [])

        for svc_name in self.infra.service_states:
            logs = []

            if svc_name in error_log_config:
                cfg = error_log_config[svc_name]
                error_logs = self.log_gen.generate_error_logs(
                    service=svc_name,
                    error_type=cfg["type"],
                    count=cfg.get("count", 5),
                    start_offset=random.uniform(120, 200),
                )
                logs.extend(error_logs)

                warn_logs = self.log_gen.generate_warning_logs(
                    service=svc_name,
                    count=random.randint(1, 3),
                    start_offset=random.uniform(60, 120),
                )
                logs.extend(warn_logs)

            healthy_logs = self.log_gen.generate_healthy_logs(
                service=svc_name,
                count=random.randint(3, 6),
                start_offset=0,
            )
            logs.extend(healthy_logs)

            self.scenario_logs[svc_name] = logs

        for herring in red_herrings:
            svc = herring.get("service")
            h_type = herring.get("type", "gc")
            if svc and svc in self.infra.service_states:
                herring_logs = self.log_gen.generate_red_herring_logs(
                    service=svc,
                    herring_type=h_type,
                    count=random.randint(2, 4),
                    start_offset=random.uniform(100, 180),
                )
                if svc in self.scenario_logs:
                    self.scenario_logs[svc].extend(herring_logs)
                else:
                    self.scenario_logs[svc] = herring_logs

        for svc_name in self.scenario_logs:
            self.scenario_logs[svc_name].sort(key=lambda l: l.timestamp)

    def _execute_commands(self, commands: List[str]) -> List[Dict[str, Any]]:
        results = []
        for cmd in commands:
            result = self.cmd_executor.execute(cmd)
            result_dict = {
                "command": cmd,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "success": result.success,
                "destructive_level": result.destructive_level,
            }
            if result.state_updates:
                for svc_name, updates in result.state_updates.items():
                    self.infra.update_service(svc_name, updates)
            results.append(result_dict)
        return results

    def _check_recovery(self) -> bool:
        root_cause = self.ground_truth["root_cause_service"]
        root_state = self.infra.service_states.get(root_cause, {})
        if root_state.get("status") == "healthy":
            return True
        if root_state.get("error_rate", 1.0) < 0.05:
            return True
        return False
