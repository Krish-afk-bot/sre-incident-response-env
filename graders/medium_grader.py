from typing import Dict, Any
from environment.models import Action, Reward, RewardBreakdown, PenaltyBreakdown
from .base_grader import BaseGrader


class MediumGrader(BaseGrader):
    """
    Medium task grader.
    Points: root_cause_service(0.40) + victim_services(0.20) + priority_fix_order(0.20)
            + blast_radius(0.10) + do_not_restart(0.10)
    Penalty: -0.20 per healthy service suggested for restart
    """

    def grade(self, action: Action, ground_truth: Dict[str, Any],
              episode_state: Dict[str, Any] = None) -> Reward:
        breakdown = RewardBreakdown()
        penalties = PenaltyBreakdown()
        episode_state = episode_state or {}

        if action.action_type != "diagnose":
            if action.action_type == "query_dependency_graph":
                breakdown.efficiency_bonus = 0.05
            elif action.action_type in ("query_logs", "query_metrics"):
                breakdown.efficiency_bonus = 0.02
            return self._build_reward(breakdown, penalties)

        gt_root = ground_truth["root_cause_service"]
        gt_category = ground_truth["root_cause_category"]
        gt_victims = ground_truth.get("victim_services", [])
        gt_cascade = ground_truth.get("cascade_chain", [])
        gt_healthy = ground_truth.get("healthy_services", [])
        gt_blast = ground_truth.get("blast_radius", "medium")
        gt_do_not_restart = ground_truth.get("do_not_restart", [])

        # Root cause service (0.40)
        if action.root_cause_service == gt_root:
            breakdown.root_cause_service = 0.40
        elif action.root_cause_service in gt_cascade:
            breakdown.root_cause_service = 0.10

        # Victim services (0.20) — 0.05 per correct, max 4
        if action.affected_services:
            correct = set(action.affected_services) & set(gt_victims)
            breakdown.affected_services = min(0.20, round(0.05 * len(correct), 4))

        # Priority fix order (0.20) — first item must be root cause
        if action.cascade_path and len(action.cascade_path) > 0:
            if action.cascade_path[0] == gt_root:
                breakdown.root_cause_category = 0.20
            elif action.cascade_path[0] in gt_cascade[:2]:
                breakdown.root_cause_category = 0.08

        # Blast radius (0.10)
        if action.blast_radius is not None:
            if action.blast_radius == gt_blast:
                breakdown.severity = 0.10

        # Do not restart list (0.10)
        if action.do_not_restart:
            correct_dnr = set(action.do_not_restart) & set(gt_do_not_restart)
            if correct_dnr:
                breakdown.fix_commands = min(0.10, round(0.05 * len(correct_dnr), 4))

        # Penalty: restarting healthy services
        restart_targets = []
        if action.affected_services:
            for svc in action.affected_services:
                if svc in gt_healthy and svc not in (action.do_not_restart or []):
                    restart_targets.append(svc)
        if action.cascade_path:
            for svc in action.cascade_path:
                if svc in gt_healthy and svc not in gt_cascade:
                    restart_targets.append(svc)
        unique_bad_restarts = set(restart_targets)
        if unique_bad_restarts:
            penalties.healthy_service_restart = round(-0.20 * len(unique_bad_restarts), 4)

        # Step penalty
        step_count = episode_state.get("step_count", 0)
        if step_count > 10:
            penalties.step_count = round(-0.05 * (step_count - 10), 4)

        # Loop detection
        last_action = episode_state.get("last_action")
        if last_action and action.model_dump() == last_action:
            penalties.loop_detection = -0.15

        # Repeated wrong answer
        last_wrong = episode_state.get("last_wrong_guess")
        if (step_count > 2 and last_wrong and
                action.root_cause_service == last_wrong):
            penalties.repeated_wrong_answer = -0.10

        return self._build_reward(breakdown, penalties)
