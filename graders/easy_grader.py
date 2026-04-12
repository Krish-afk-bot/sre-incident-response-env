from typing import Dict, Any
from environment.models import Action, Reward, RewardBreakdown, PenaltyBreakdown
from .base_grader import BaseGrader


class EasyGrader(BaseGrader):
    """
    Easy task grader.
    Points: root_cause_service(0.35) + root_cause_category(0.30) + severity(0.20) + affected_services(0.15)
    """

    def grade(self, action: Action, ground_truth: Dict[str, Any],
              episode_state: Dict[str, Any] = None) -> Reward:
        breakdown = RewardBreakdown()
        penalties = PenaltyBreakdown()
        episode_state = episode_state or {}

        if action.action_type != "diagnose":
            if action.action_type in ("query_logs", "query_metrics", "query_dependency_graph"):
                breakdown.efficiency_bonus = 0.02
            return self._build_reward(breakdown, penalties)

        gt_root = ground_truth["root_cause_service"]
        gt_category = ground_truth["root_cause_category"]
        gt_severity = ground_truth["severity"]
        gt_victims = ground_truth.get("victim_services", [])
        gt_cascade = ground_truth.get("cascade_chain", [])
        gt_healthy = ground_truth.get("healthy_services", [])

        if action.root_cause_service == gt_root:
            breakdown.root_cause_service = 0.35
        elif action.root_cause_service in gt_cascade:
            breakdown.root_cause_service = 0.10

        if action.root_cause_category is not None:
            if action.root_cause_category.value == gt_category.value:
                breakdown.root_cause_category = 0.30
            elif action.root_cause_category.value in [
                rc.value for rc in ground_truth.get("related_categories", [])
            ]:
                breakdown.root_cause_category = 0.08

        if action.severity is not None:
            severity_map = {"critical": 3, "high": 2, "warning": 1, "info": 0}
            actual = severity_map.get(gt_severity.value, 1)
            agent = severity_map.get(action.severity.value, 1)
            delta = abs(actual - agent)
            if delta == 0:
                breakdown.severity = 0.20
            elif delta == 1:
                breakdown.severity = 0.08

        if action.affected_services:
            correct = set(action.affected_services) & set(gt_victims)
            false_positives = set(action.affected_services) - set(gt_victims) - {gt_root}
            breakdown.affected_services = min(0.15, round(0.05 * len(correct), 4))
            if false_positives:
                penalties.healthy_service_restart = round(-0.03 * len(false_positives), 4)

        step_count = episode_state.get("step_count", 0)
        if step_count <= 2:
            breakdown.efficiency_bonus = 0.05

        if step_count > 10:
            penalties.step_count = round(-0.05 * (step_count - 10), 4)

        last_action = episode_state.get("last_action")
        if last_action and action.model_dump() == last_action:
            penalties.loop_detection = -0.15

        return self._build_reward(breakdown, penalties)
