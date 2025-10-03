"""
Workflow RL Agent
Reinforcement Learning agent for workflow automation decisions
"""
import random
import json
import numpy as np
from typing import Dict, Any, Tuple, Optional
from pathlib import Path
from datetime import datetime

from utils.logger import get_logger
from reinforcement.rl_context import rl_context

logger = get_logger(__name__)

class WorkflowRLAgent:
    """RL Agent for workflow automation decisions"""

    def __init__(self, learning_rate: float = 0.1, discount_factor: float = 0.9,
                 exploration_rate: float = 0.2, q_table_file: str = "data/workflow_q_table.json"):
        self.learning_rate = learning_rate
        self.discount_factor = discount_factor
        self.exploration_rate = exploration_rate
        self.q_table_file = Path(q_table_file)
        self.q_table_file.parent.mkdir(exist_ok=True, parents=True)

        # Q-table: state -> action -> q_value
        self.q_table: Dict[str, Dict[str, float]] = {}
        self.load_q_table()

        # Actions
        self.actions = [
            "enforce_aims_submission",
            "allow_pause_wfh",
            "approve_pause_onsite",
            "reject_pause_onsite",
            "send_reminder"
        ]

        logger.info("Initialized WorkflowRLAgent")

    def load_q_table(self):
        """Load Q-table from file"""
        if self.q_table_file.exists():
            try:
                with open(self.q_table_file, 'r') as f:
                    self.q_table = json.load(f)
                logger.info(f"Loaded Q-table with {len(self.q_table)} states")
            except Exception as e:
                logger.error(f"Error loading Q-table: {e}")
                self.q_table = {}

    def save_q_table(self):
        """Save Q-table to file"""
        try:
            with open(self.q_table_file, 'w') as f:
                json.dump(self.q_table, f, indent=2)
            logger.debug("Saved Q-table")
        except Exception as e:
            logger.error(f"Error saving Q-table: {e}")

    def get_state_key(self, employee_id: str, work_mode: str, aims_submitted: bool,
                     pause_requested: bool, time_of_day: int) -> str:
        """Convert state to string key"""
        return f"{employee_id}_{work_mode}_{aims_submitted}_{pause_requested}_{time_of_day}"

    def get_q_value(self, state: str, action: str) -> float:
        """Get Q-value for state-action pair"""
        return self.q_table.get(state, {}).get(action, 0.0)

    def set_q_value(self, state: str, action: str, value: float):
        """Set Q-value for state-action pair"""
        if state not in self.q_table:
            self.q_table[state] = {}
        self.q_table[state][action] = value

    def choose_action(self, state: str) -> str:
        """Choose action using epsilon-greedy policy"""
        if random.random() < self.exploration_rate:
            # Exploration: random action
            action = random.choice(self.actions)
            logger.debug(f"Exploring: chose {action} for state {state}")
            return action
        else:
            # Exploitation: best action
            action_values = {action: self.get_q_value(state, action) for action in self.actions}
            best_action = max(action_values, key=action_values.get)
            logger.debug(f"Exploiting: chose {best_action} for state {state}")
            return best_action

    def update_q_table(self, state: str, action: str, reward: float, next_state: str):
        """Update Q-table using Q-learning"""
        current_q = self.get_q_value(state, action)
        max_next_q = max([self.get_q_value(next_state, a) for a in self.actions]) if next_state in self.q_table else 0.0

        # Q-learning update
        new_q = current_q + self.learning_rate * (reward + self.discount_factor * max_next_q - current_q)

        self.set_q_value(state, action, new_q)
        self.save_q_table()

        logger.debug(f"Updated Q({state}, {action}) from {current_q:.3f} to {new_q:.3f}")

    def decide_action(self, employee_id: str, work_mode: str, aims_submitted: bool,
                     pause_requested: bool, time_of_day: int, task_id: str = None) -> Tuple[str, Dict[str, Any]]:
        """Decide workflow action based on current state"""
        state = self.get_state_key(employee_id, work_mode, aims_submitted, pause_requested, time_of_day)
        action = self.choose_action(state)

        # Log RL decision
        rl_context.log_action(
            task_id=task_id or f"workflow_{employee_id}_{datetime.now().strftime('%H%M')}",
            agent="workflow_rl_agent",
            model="q_learning",
            action=action,
            metadata={
                "employee_id": employee_id,
                "work_mode": work_mode,
                "aims_submitted": aims_submitted,
                "pause_requested": pause_requested,
                "time_of_day": time_of_day,
                "state": state
            }
        )

        # Convert action to workflow decision
        decision = self._action_to_decision(action, work_mode, pause_requested)

        logger.info(f"RL Decision for {employee_id}: {action} -> {decision}")
        return action, decision

    def _action_to_decision(self, action: str, work_mode: str, pause_requested: bool) -> Dict[str, Any]:
        """Convert RL action to workflow decision"""
        if action == "enforce_aims_submission":
            return {
                "action": "enforce_submission",
                "message": "AIMS submission required",
                "enforce": True
            }
        elif action == "allow_pause_wfh":
            return {
                "action": "allow_pause",
                "message": "WFH pause allowed",
                "approve_pause": True
            }
        elif action == "approve_pause_onsite":
            if work_mode == "on-site" and pause_requested:
                return {
                    "action": "approve_pause",
                    "message": "On-site pause approved by supervisor",
                    "approve_pause": True
                }
            else:
                return {
                    "action": "reject_pause",
                    "message": "Pause not applicable",
                    "approve_pause": False
                }
        elif action == "reject_pause_onsite":
            if work_mode == "on-site" and pause_requested:
                return {
                    "action": "reject_pause",
                    "message": "On-site pause rejected by supervisor",
                    "approve_pause": False
                }
            else:
                return {
                    "action": "no_action",
                    "message": "No pause request",
                    "approve_pause": None
                }
        elif action == "send_reminder":
            return {
                "action": "send_reminder",
                "message": "Reminder sent for pending tasks",
                "reminder": True
            }
        else:
            return {
                "action": "no_action",
                "message": "No action required",
                "enforce": False
            }

    def learn_from_outcome(self, state: str, action: str, reward: float, next_state: str = None):
        """Learn from the outcome of an action"""
        if next_state is None:
            next_state = state  # Assume same state if not provided

        self.update_q_table(state, action, reward, next_state)

        # Log reward
        rl_context.log_reward(
            task_id=f"workflow_learn_{datetime.now().strftime('%H%M%S')}",
            reward=reward,
            metrics={"state": state, "action": action, "next_state": next_state}
        )

    def get_workflow_reward(self, decision: Dict[str, Any], actual_outcome: Dict[str, Any]) -> float:
        """Calculate reward based on decision and actual outcome"""
        action = decision.get("action", "")
        reward = 0.0

        # Reward for enforcing AIMS submission
        if action == "enforce_submission":
            if actual_outcome.get("aims_submitted", False):
                reward += 1.0  # Positive reward for successful submission
            else:
                reward -= 0.5  # Penalty for not submitting

        # Reward for pause decisions
        elif action in ["allow_pause", "approve_pause", "reject_pause"]:
            approved = decision.get("approve_pause", False)
            actually_paused = actual_outcome.get("pause_taken", False)

            if approved and actually_paused:
                reward += 0.5  # Good approval
            elif not approved and not actually_paused:
                reward += 0.5  # Good rejection
            elif approved and not actually_paused:
                reward -= 0.3  # Unnecessary approval
            elif not approved and actually_paused:
                reward -= 0.3  # Missed opportunity

        # Reward for reminders
        elif action == "send_reminder":
            if actual_outcome.get("reminder_helpful", False):
                reward += 0.2

        return reward

# Global instance
workflow_rl_agent = WorkflowRLAgent()