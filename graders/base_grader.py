from abc import ABC, abstractmethod
from typing import Dict, Any
from environment.models import Action, Reward, RewardBreakdown, PenaltyBreakdown


class BaseGrader(ABC):
    def __init__(self):
        self.cumulative_reward = 0.0

    def reset(self):
        self.cumulative_reward = 0.0

    @abstractmethod
    def grade(self, action: Action, ground_truth: Dict[str, Any],
              episode_state: Dict[str, Any] = None) -> Reward:
        raise NotImplementedError

    def _clamp(self, value: float, low: float = -1.0, high: float = 1.0) -> float:
        return round(max(low, min(high, value)), 4)

    def _build_reward(self, breakdown: RewardBreakdown, penalties: PenaltyBreakdown) -> Reward:
        positive = sum([
            breakdown.root_cause_service,
            breakdown.root_cause_category,
            breakdown.affected_services,
            breakdown.severity,
            breakdown.fix_commands,
            breakdown.state_recovery,
            breakdown.efficiency_bonus,
        ])
        negative = sum([
            penalties.healthy_service_restart,
            penalties.destructive_action,
            penalties.loop_detection,
            penalties.step_count,
            penalties.repeated_wrong_answer,
        ])
        total = positive + negative
        clamped = self._clamp(total)
        self.cumulative_reward += clamped

        return Reward(
            value=clamped,
            breakdown=breakdown,
            penalties=penalties,
            cumulative=round(self.cumulative_reward, 4),
        )
