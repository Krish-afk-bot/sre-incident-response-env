import uuid
from typing import Dict, List, Any, Optional
from environment.models import Action


class EpisodeManager:
    def __init__(self, task_id: str, scenario_id: str, max_steps: int):
        self.episode_id = str(uuid.uuid4())
        self.task_id = task_id
        self.scenario_id = scenario_id
        self.max_steps = max_steps
        self.step_count = 0
        self.done = False
        self.total_reward = 0.0
        self.action_history: List[Dict[str, Any]] = []
        self.reward_history: List[float] = []
        self.action_frequency: Dict[str, int] = {}
        self.last_action: Optional[Dict[str, Any]] = None
        self.last_wrong_guess: Optional[str] = None
        self.diagnosed = False

    def record_step(self, action: Action, reward: float, ground_truth: Dict[str, Any]):
        action_dict = action.model_dump()
        self.step_count += 1
        self.total_reward += reward
        self.action_history.append(action_dict)
        self.reward_history.append(reward)

        action_type = action.action_type
        self.action_frequency[action_type] = self.action_frequency.get(action_type, 0) + 1

        self.last_action = action_dict

        if action.action_type == "diagnose":
            self.diagnosed = True
            if action.root_cause_service != ground_truth.get("root_cause_service"):
                self.last_wrong_guess = action.root_cause_service

        if self.step_count >= self.max_steps:
            self.done = True

    def mark_done(self):
        self.done = True

    def get_state(self) -> Dict[str, Any]:
        return {
            "episode_id": self.episode_id,
            "task_id": self.task_id,
            "scenario_id": self.scenario_id,
            "step_count": self.step_count,
            "done": self.done,
            "total_reward": round(self.total_reward, 4),
            "last_action": self.last_action,
            "last_wrong_guess": self.last_wrong_guess,
            "action_frequency": dict(self.action_frequency),
        }
