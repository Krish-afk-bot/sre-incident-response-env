from typing import Dict, Any, List
from environment.models import Action, Reward, RewardBreakdown, PenaltyBreakdown
from .base_grader import BaseGrader


class HardGrader(BaseGrader):
    """
    Hard task grader.
    Points: root_cause_service(0.25) + cascade_path(0.15) + command_syntax(0.20)
            + redis_recovery(0.25) + gateway_recovery(0.15)
    Penalties: FLUSHDB(-0.50), wrong restart(-0.20), excessive commands(-0.05 each over 5)
    """

    def grade(self, action: Action, ground_truth: Dict[str, Any],
              episode_state: Dict[str, Any] = None,
              command_results: List[Dict[str, Any]] = None) -> Reward:
        breakdown = RewardBreakdown()
        penalties = PenaltyBreakdown()
        episode_state = episode_state or {}
        command_results = command_results or []

        if action.action_type == "diagnose":
            return self._grade_diagnosis(action, ground_truth, episode_state,
                                         breakdown, penalties)
        elif action.action_type == "execute_fix":
            return self._grade_fix(action, ground_truth, episode_state,
                                   command_results, breakdown, penalties)
        elif action.action_type in ("query_logs", "query_metrics", "query_dependency_graph"):
            breakdown.efficiency_bonus = 0.02
            return self._build_reward(breakdown, penalties)
        else:
            return self._build_reward(breakdown, penalties)

    def _grade_diagnosis(self, action: Action, ground_truth: Dict[str, Any],
                         episode_state: Dict[str, Any],
                         breakdown: RewardBreakdown,
                         penalties: PenaltyBreakdown) -> Reward:
        gt_root = ground_truth["root_cause_service"]
        gt_cascade = ground_truth.get("cascade_chain", [])
        gt_category = ground_truth["root_cause_category"]

        # Root cause service (0.25)
        if action.root_cause_service == gt_root:
            breakdown.root_cause_service = 0.25
        elif action.root_cause_service in gt_cascade:
            breakdown.root_cause_service = 0.08

        # Cascade path (0.15)
        if action.cascade_path:
            gt_path = gt_cascade
            if len(action.cascade_path) >= 2 and len(gt_path) >= 2:
                if action.cascade_path[0] == gt_path[0]:
                    match_count = sum(1 for a, b in zip(action.cascade_path, gt_path) if a == b)
                    ratio = match_count / max(len(gt_path), 1)
                    breakdown.root_cause_category = round(0.15 * ratio, 4)
                elif action.cascade_path[0] in gt_path:
                    breakdown.root_cause_category = 0.05

        # Category match bonus
        if action.root_cause_category is not None:
            if action.root_cause_category.value == gt_category.value:
                breakdown.efficiency_bonus += 0.05

        # Step penalty
        step_count = episode_state.get("step_count", 0)
        if step_count <= 2:
            breakdown.efficiency_bonus += 0.03

        if step_count > 10:
            penalties.step_count = round(-0.05 * (step_count - 10), 4)

        last_action = episode_state.get("last_action")
        if last_action and action.model_dump() == last_action:
            penalties.loop_detection = -0.15

        return self._build_reward(breakdown, penalties)

    def _grade_fix(self, action: Action, ground_truth: Dict[str, Any],
                   episode_state: Dict[str, Any],
                   command_results: List[Dict[str, Any]],
                   breakdown: RewardBreakdown,
                   penalties: PenaltyBreakdown) -> Reward:
        gt_healthy = ground_truth.get("healthy_services", [])
        commands = action.commands or []

        # Command syntax validity (0.20)
        if command_results:
            valid_count = sum(1 for r in command_results if r.get("success", False))
            total = len(command_results)
            syntax_score = valid_count / max(total, 1)
            breakdown.fix_commands = round(0.20 * syntax_score, 4)

        # State recovery — check infrastructure state after commands
        infra_state = episode_state.get("infrastructure_state", {})

        # Redis recovery (0.25)
        redis_state = infra_state.get("redis-cache", {})
        redis_mem = redis_state.get("memory_percent", 100)
        redis_status = redis_state.get("status", "degraded")
        if redis_mem < 80 and redis_status == "healthy":
            breakdown.state_recovery = 0.25
        elif redis_mem < 80:
            breakdown.state_recovery = 0.15
        elif redis_status == "healthy":
            breakdown.state_recovery = 0.10

        # API gateway recovery (0.15)
        gw_state = infra_state.get("api-gateway", {})
        gw_latency = gw_state.get("latency_p99_ms", 99999)
        gw_status = gw_state.get("status", "degraded")
        if gw_latency < 500 and gw_status == "healthy":
            breakdown.severity = 0.15
        elif gw_latency < 1000:
            breakdown.severity = 0.08
        elif gw_status == "healthy":
            breakdown.severity = 0.05

        # Penalties — destructive actions
        for result in command_results:
            destructive = result.get("destructive_level")
            if destructive == "catastrophic":
                penalties.destructive_action += -0.50
            elif destructive == "high":
                penalties.destructive_action += -0.30
        penalties.destructive_action = round(penalties.destructive_action, 4)

        # Penalties — wrong service restart
        for cmd in commands:
            for svc in gt_healthy:
                if f"restart" in cmd and svc in cmd:
                    penalties.healthy_service_restart += -0.20
        penalties.healthy_service_restart = round(penalties.healthy_service_restart, 4)

        # Penalties — excessive commands
        if len(commands) > 5:
            excess = len(commands) - 5
            penalties.step_count = round(-0.05 * excess, 4)

        # Step penalty from episode
        step_count = episode_state.get("step_count", 0)
        if step_count > 10:
            penalties.step_count += round(-0.05 * (step_count - 10), 4)
            penalties.step_count = round(penalties.step_count, 4)

        return self._build_reward(breakdown, penalties)
