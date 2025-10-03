"""
Workflow State Manager
Manages employee workflow states for AIMS submission and pause rules
"""
import json
import os
from datetime import datetime, time
from typing import Dict, Any, Optional, List
from pathlib import Path

from utils.logger import get_logger
from compliance.audit_logger import audit_logger

logger = get_logger(__name__)

class WorkflowState:
    """Represents the workflow state for an employee"""

    def __init__(self, employee_id: str):
        self.employee_id = employee_id
        self.work_mode = "WFH"  # WFH or on-site
        self.aims_submitted_today = False
        self.submission_time = None
        self.pause_requested = False
        self.pause_approved = False
        self.pause_reason = None
        self.last_updated = datetime.now().isoformat()
        self.daily_reset_time = time(9, 0)  # 9 AM reset

    def to_dict(self) -> Dict[str, Any]:
        return {
            "employee_id": self.employee_id,
            "work_mode": self.work_mode,
            "aims_submitted_today": self.aims_submitted_today,
            "submission_time": self.submission_time,
            "pause_requested": self.pause_requested,
            "pause_approved": self.pause_approved,
            "pause_reason": self.pause_reason,
            "last_updated": self.last_updated
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'WorkflowState':
        state = cls(data["employee_id"])
        state.work_mode = data.get("work_mode", "WFH")
        state.aims_submitted_today = data.get("aims_submitted_today", False)
        state.submission_time = data.get("submission_time")
        state.pause_requested = data.get("pause_requested", False)
        state.pause_approved = data.get("pause_approved", False)
        state.pause_reason = data.get("pause_reason")
        state.last_updated = data.get("last_updated", datetime.now().isoformat())
        return state

class WorkflowStateManager:
    """Manages workflow states for all employees"""

    def __init__(self, storage_path: str = "data/workflow_states"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(exist_ok=True, parents=True)
        self.states: Dict[str, WorkflowState] = {}
        self.load_all_states()
        logger.info(f"Initialized WorkflowStateManager with storage: {self.storage_path}")

    def load_all_states(self):
        """Load all workflow states from disk"""
        for file_path in self.storage_path.glob("*.json"):
            try:
                with open(file_path, 'r') as f:
                    data = json.load(f)
                    state = WorkflowState.from_dict(data)
                    self.states[state.employee_id] = state
            except Exception as e:
                logger.error(f"Error loading state for {file_path.stem}: {e}")

    def get_state(self, employee_id: str) -> WorkflowState:
        """Get workflow state for an employee, creating if doesn't exist"""
        if employee_id not in self.states:
            self.states[employee_id] = WorkflowState(employee_id)
            self.save_state(employee_id)
        return self.states[employee_id]

    def save_state(self, employee_id: str):
        """Save workflow state to disk"""
        if employee_id in self.states:
            state = self.states[employee_id]
            file_path = self.storage_path / f"{employee_id}.json"
            try:
                with open(file_path, 'w') as f:
                    json.dump(state.to_dict(), f, indent=2)
            except Exception as e:
                logger.error(f"Error saving state for {employee_id}: {e}")

    def submit_aims(self, employee_id: str) -> bool:
        """Submit AIMS for today"""
        state = self.get_state(employee_id)
        if not state.aims_submitted_today:
            state.aims_submitted_today = True
            state.submission_time = datetime.now().isoformat()
            state.last_updated = datetime.now().isoformat()
            self.save_state(employee_id)

            # Audit log
            audit_logger.log_event(
                user_id=employee_id,
                action="submit_aims",
                resource=f"workflow/{employee_id}/aims",
                details={"submission_time": state.submission_time}
            )

            logger.info(f"AIMS submitted for employee {employee_id}")
            return True
        return False

    def request_pause(self, employee_id: str, reason: str = None) -> bool:
        """Request a pause day"""
        state = self.get_state(employee_id)
        if not state.pause_requested:
            state.pause_requested = True
            state.pause_reason = reason
            state.last_updated = datetime.now().isoformat()
            self.save_state(employee_id)

            # Audit log
            audit_logger.log_event(
                user_id=employee_id,
                action="request_pause",
                resource=f"workflow/{employee_id}/pause",
                details={"reason": reason}
            )

            logger.info(f"Pause requested for employee {employee_id}")
            return True
        return False

    def approve_pause(self, employee_id: str, approved: bool = True) -> bool:
        """Approve or reject pause request"""
        state = self.get_state(employee_id)
        if state.pause_requested and not state.pause_approved:
            state.pause_approved = approved
            state.last_updated = datetime.now().isoformat()
            self.save_state(employee_id)

            # Audit log
            audit_logger.log_event(
                user_id="supervisor",
                action="approve_pause" if approved else "reject_pause",
                resource=f"workflow/{employee_id}/pause",
                details={"approved": approved, "reason": state.pause_reason}
            )

            logger.info(f"Pause {'approved' if approved else 'rejected'} for employee {employee_id}")
            return True
        return False

    def set_work_mode(self, employee_id: str, mode: str):
        """Set work mode (WFH or on-site)"""
        if mode not in ["WFH", "on-site"]:
            raise ValueError("Work mode must be 'WFH' or 'on-site'")

        state = self.get_state(employee_id)
        state.work_mode = mode
        state.last_updated = datetime.now().isoformat()
        self.save_state(employee_id)

        # Audit log
        audit_logger.log_event(
            user_id="system",
            action="set_work_mode",
            resource=f"workflow/{employee_id}/work_mode",
            details={"work_mode": mode}
        )

        logger.info(f"Work mode set to {mode} for employee {employee_id}")

    def reset_daily_states(self):
        """Reset daily states (AIMS submission, pause requests)"""
        reset_count = 0
        for employee_id, state in self.states.items():
            if state.aims_submitted_today or state.pause_requested:
                state.aims_submitted_today = False
                state.submission_time = None
                state.pause_requested = False
                state.pause_approved = False
                state.pause_reason = None
                state.last_updated = datetime.now().isoformat()
                self.save_state(employee_id)
                reset_count += 1

        if reset_count > 0:
            audit_logger.log_event(
                user_id="system",
                action="daily_reset",
                resource="workflow/all",
                details={"reset_count": reset_count}
            )

            logger.info(f"Daily reset completed for {reset_count} employees")

    def get_all_states(self) -> List[Dict[str, Any]]:
        """Get all workflow states"""
        return [state.to_dict() for state in self.states.values()]

    def get_pending_pauses(self) -> List[Dict[str, Any]]:
        """Get all pending pause requests"""
        return [
            state.to_dict() for state in self.states.values()
            if state.pause_requested and not state.pause_approved
        ]

# Global instance
workflow_state_manager = WorkflowStateManager()