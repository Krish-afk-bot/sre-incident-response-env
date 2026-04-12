from typing import Dict, Any, List
from environment.models import Action, Reward
from graders.easy_grader import EasyGrader
from graders.medium_grader import MediumGrader
from graders.hard_grader import HardGrader


class RewardEngine:
    def __init__(self):
        self.graders = {
            "easy": EasyGrader(),
            "medium": MediumGrader(),
            "hard": HardGrader(),
        }

    def reset(self, task_id: str):
        if task_id in self.graders:
            self.graders[task_id].reset()

    def calculate_reward(self, task_id: str, action: Action,
                         ground_truth: Dict[str, Any],
                         episode_state: Dict[str, Any],
                         command_results: List[Dict[str, Any]] = None) -> Reward:
        grader = self.graders.get(task_id)
        if grader is None:
            raise ValueError(f"Unknown task_id: {task_id}")

        if task_id == "hard" and command_results:
            return grader.grade(action, ground_truth, episode_state, command_results)
        else:
            return grader.grade(action, ground_truth, episode_state)
