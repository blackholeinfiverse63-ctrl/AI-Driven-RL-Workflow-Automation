"""
Workflow API
FastAPI router for workflow automation endpoints
"""
import asyncio
from datetime import datetime
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Query, BackgroundTasks
from pydantic import BaseModel

# Allow running this file directly by ensuring repo root is on sys.path
import os
import sys
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from workflow.logger import get_logger
from workflow.state_manager import workflow_state_manager
from workflow.rl_agent import workflow_rl_agent
from compliance.audit_logger import audit_logger

logger = get_logger(__name__)

# Create router
router = APIRouter(prefix="/workflow", tags=["workflow"])

# Pydantic models
class PauseRequest(BaseModel):
    employee_id: str
    reason: Optional[str] = None

class AIMSRequest(BaseModel):
    employee_id: str

class WorkflowDecision(BaseModel):
    employee_id: str
    action: str
    message: str
    enforce: Optional[bool] = None
    approve_pause: Optional[bool] = None
    reminder: Optional[bool] = None

class SupervisorDecision(BaseModel):
    employee_id: str
    approved: bool
    reason: Optional[str] = None

# Event-driven system
workflow_events = asyncio.Queue()

async def process_workflow_events():
    """Background task to process workflow events"""
    while True:
        try:
            event = await workflow_events.get()
            await handle_workflow_event(event)
            workflow_events.task_done()
        except Exception as e:
            logger.error(f"Error processing workflow event: {e}")

async def handle_workflow_event(event: Dict[str, Any]):
    """Handle a workflow event"""
    event_type = event.get("type", "")
    employee_id = event.get("employee_id", "")

    if event_type == "task_completed":
        # RL evaluation for task completion
        await evaluate_workflow_state(employee_id)
    elif event_type == "daily_reset":
        # Reset daily states
        workflow_state_manager.reset_daily_states()
    elif event_type == "pause_request":
        # Handle pause request
        await handle_pause_request(employee_id, event.get("reason"))
    elif event_type == "compliance_alert":
        # Handle compliance alert from Sankalp
        details = event.get("details", {})
        audit_logger.log_event(
            user_id="compliance_system",
            action="compliance_alert",
            resource=f"workflow/{employee_id}/alert",
            details=details
        )
        # Re-evaluate workflow state in light of compliance event
        await evaluate_workflow_state(employee_id)
    elif event_type == "ai_alert":
        # Handle AI insight alert from Vijay
        details = event.get("details", {})
        audit_logger.log_event(
            user_id="ai_system",
            action="ai_alert",
            resource=f"workflow/{employee_id}/alert",
            details=details
        )
        # Re-evaluate workflow state
        await evaluate_workflow_state(employee_id)

async def evaluate_workflow_state(employee_id: str):
    """Evaluate workflow state using RL"""
    try:
        state = workflow_state_manager.get_state(employee_id)
        time_of_day = datetime.now().hour

        # Get RL decision
        action, decision = workflow_rl_agent.decide_action(
            employee_id=employee_id,
            work_mode=state.work_mode,
            aims_submitted=state.aims_submitted_today,
            pause_requested=state.pause_requested,
            time_of_day=time_of_day
        )

        # Apply decision
        if decision.get("enforce") and not state.aims_submitted_today:
            # Send reminder or enforce submission
            logger.info(f"Enforcing AIMS submission for {employee_id}")
            # In real implementation, send notification/email

        elif decision.get("approve_pause") is not None:
            approved = decision.get("approve_pause", False)
            workflow_state_manager.approve_pause(employee_id, approved)

        # Calculate reward based on current state
        reward = calculate_reward(state, decision)
        next_state_key = workflow_rl_agent.get_state_key(
            employee_id, state.work_mode, state.aims_submitted_today,
            state.pause_requested, time_of_day
        )

        # Learn from outcome
        workflow_rl_agent.learn_from_outcome(action, action, reward, next_state_key)

    except Exception as e:
        logger.error(f"Error evaluating workflow state for {employee_id}: {e}")

def calculate_reward(state, decision) -> float:
    """Calculate reward for RL learning"""
    reward = 0.0

    # Reward for AIMS submission
    if state.aims_submitted_today:
        reward += 1.0
    else:
        # Check if enforcement was needed
        if decision.get("enforce"):
            reward -= 0.5  # Penalty for needing enforcement

    # Reward for pause handling
    if state.pause_requested:
        if state.pause_approved:
            reward += 0.5  # Good approval
        else:
            reward -= 0.2  # Penalty for rejection (could be wrong)

    return reward

async def handle_pause_request(employee_id: str, reason: str = None):
    """Handle pause request with supervisor simulation"""
    state = workflow_state_manager.get_state(employee_id)

    if state.work_mode == "WFH":
        # WFH: always approve
        workflow_state_manager.approve_pause(employee_id, True)
        logger.info(f"Auto-approved WFH pause for {employee_id}")
    elif state.work_mode == "on-site":
        # On-site: simulate supervisor approval using RL
        approved = await simulate_supervisor_approval(employee_id, reason)
        workflow_state_manager.approve_pause(employee_id, approved)
        logger.info(f"Supervisor {'approved' if approved else 'rejected'} on-site pause for {employee_id}")

async def simulate_supervisor_approval(employee_id: str, reason: str = None) -> bool:
    """Simulate supervisor approval using simple rules + randomness"""
    # Get employee performance history (simplified)
    state = workflow_state_manager.get_state(employee_id)

    # Factors for approval:
    # - AIMS submission history (good performance = more likely approval)
    # - Reason provided
    # - Random element to simulate supervisor discretion

    approval_probability = 0.5  # Base 50%

    # If AIMS submitted today, increase approval chance
    if state.aims_submitted_today:
        approval_probability += 0.3

    # If valid reason provided, increase approval chance
    if reason and len(reason.strip()) > 0:
        approval_probability += 0.2

    # Cap at 90%
    approval_probability = min(approval_probability, 0.9)

    import random
    approved = random.random() < approval_probability

    # Audit the supervisor decision
    audit_logger.log_event(
        user_id="supervisor_simulation",
        action="supervisor_decision",
        resource=f"workflow/{employee_id}/pause_approval",
        details={
            "approved": approved,
            "reason": reason,
            "approval_probability": approval_probability,
            "aims_submitted_today": state.aims_submitted_today
        }
    )

    return approved

# API Endpoints

@router.post("/pause")
async def request_pause(request: PauseRequest, background_tasks: BackgroundTasks):
    """Request a pause day"""
    try:
        success = workflow_state_manager.request_pause(request.employee_id, request.reason)

        if success:
            # Add to event queue for processing
            await workflow_events.put({
                "type": "pause_request",
                "employee_id": request.employee_id,
                "reason": request.reason
            })

            return {
                "status": "success",
                "message": "Pause request submitted",
                "employee_id": request.employee_id
            }
        else:
            raise HTTPException(status_code=400, detail="Pause already requested")

    except Exception as e:
        logger.error(f"Error requesting pause: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/aims")
async def submit_aims(request: AIMSRequest):
    """Submit AIMS for today"""
    try:
        success = workflow_state_manager.submit_aims(request.employee_id)

        if success:
            # Trigger workflow evaluation
            await workflow_events.put({
                "type": "task_completed",
                "employee_id": request.employee_id,
                "task_type": "aims_submission"
            })

            # RL learning: positive reward for submission
            state = workflow_state_manager.get_state(request.employee_id)
            time_of_day = datetime.now().hour
            state_key = workflow_rl_agent.get_state_key(
                request.employee_id, state.work_mode, False, state.pause_requested, time_of_day
            )
            workflow_rl_agent.learn_from_outcome(state_key, "enforce_aims_submission", 1.0)

            return {
                "status": "success",
                "message": "AIMS submitted successfully",
                "employee_id": request.employee_id
            }
        else:
            raise HTTPException(status_code=400, detail="AIMS already submitted today")

    except Exception as e:
        logger.error(f"Error submitting AIMS: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/state/{employee_id}")
async def get_workflow_state(employee_id: str):
    """Get workflow state for an employee"""
    try:
        state = workflow_state_manager.get_state(employee_id)
        return state.to_dict()
    except Exception as e:
        logger.error(f"Error getting workflow state: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/evaluate/{employee_id}")
async def evaluate_employee_workflow(employee_id: str):
    """Manually trigger workflow evaluation for an employee"""
    try:
        await evaluate_workflow_state(employee_id)
        return {"status": "success", "message": "Workflow evaluated"}
    except Exception as e:
        logger.error(f"Error evaluating workflow: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/pending-pauses")
async def get_pending_pauses():
    """Get all pending pause requests"""
    try:
        pending = workflow_state_manager.get_pending_pauses()
        return {"pending_pauses": pending}
    except Exception as e:
        logger.error(f"Error getting pending pauses: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/set-work-mode/{employee_id}")
async def set_work_mode(employee_id: str, mode: str = Query(..., description="Work mode: WFH or on-site")):
    """Set work mode for an employee"""
    try:
        workflow_state_manager.set_work_mode(employee_id, mode)
        return {"status": "success", "message": f"Work mode set to {mode}"}
    except Exception as e:
        logger.error(f"Error setting work mode: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/alert")
async def receive_alert(alert: Dict[str, Any]):
    """Receive alerts from Vijay and Sankalp endpoints"""
    try:
        alert_type = alert.get("type", "")
        employee_id = alert.get("employee_id", "")

        if alert_type == "compliance_violation":
            # Handle compliance alert from Sankalp
            await workflow_events.put({
                "type": "compliance_alert",
                "employee_id": employee_id,
                "details": alert
            })
        elif alert_type == "ai_insight":
            # Handle AI insight from Vijay
            await workflow_events.put({
                "type": "ai_alert",
                "employee_id": employee_id,
                "details": alert
            })

        # Audit the alert
        audit_logger.log_event(
            user_id="external_system",
            action="alert_received",
            resource=f"workflow/alerts/{alert_type}",
            details=alert
        )

        return {"status": "success", "message": "Alert processed"}

    except Exception as e:
        logger.error(f"Error processing alert: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/stats")
async def get_workflow_stats():
    """Get workflow statistics"""
    try:
        all_states = workflow_state_manager.get_all_states()
        pending_pauses = len(workflow_state_manager.get_pending_pauses())

        stats = {
            "total_employees": len(all_states),
            "pending_pauses": pending_pauses,
            "aims_submissions_today": sum(1 for s in all_states if s.get("aims_submitted_today")),
            "pause_requests_today": sum(1 for s in all_states if s.get("pause_requested")),
            "approved_pauses": sum(1 for s in all_states if s.get("pause_approved"))
        }

        return stats

    except Exception as e:
        logger.error(f"Error getting workflow stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Start event processing
@router.on_event("startup")
async def startup_event():
    """Start background event processing"""
    asyncio.create_task(process_workflow_events())
    logger.info("Workflow event processing started")


@router.post("/supervisor/decision")
async def supervisor_decision(decision: SupervisorDecision):
    """Record an actual supervisor decision to validate/override simulation"""
    try:
        # Apply supervisor's real decision
        workflow_state_manager.approve_pause(decision.employee_id, decision.approved)

        # Audit the decision
        audit_logger.log_event(
            user_id="supervisor",
            action="supervisor_decision",
            resource=f"workflow/{decision.employee_id}/pause",
            details={
                "approved": decision.approved,
                "reason": decision.reason
            }
        )

        # Lightweight RL feedback loop from real supervision
        state = workflow_state_manager.get_state(decision.employee_id)
        time_of_day = datetime.now().hour
        state_key = workflow_rl_agent.get_state_key(
            decision.employee_id,
            state.work_mode,
            state.aims_submitted_today,
            state.pause_requested,
            time_of_day
        )
        reward = 0.5 if decision.approved else -0.2
        workflow_rl_agent.learn_from_outcome(state_key, "supervisor_decision", reward)

        return {"status": "success", "approved": decision.approved}
    except Exception as e:
        logger.error(f"Error recording supervisor decision: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    # Standalone execution for this router module
    import uvicorn
    from fastapi import FastAPI

    app = FastAPI(title="Workflow API (Standalone)")
    app.include_router(router)

    # Run on PORT env if provided, else default 8001
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8001")))
