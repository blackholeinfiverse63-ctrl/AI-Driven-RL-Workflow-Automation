# AI-Driven RL Workflow Automation

This module implements reinforcement learning for workflow automation, specifically enforcing AIMS submission rules and managing pause requests.

## Features

- **RL Agent**: Q-learning based agent for workflow decisions
- **State Management**: Tracks employee workflow states (AIMS submission, pauses, work mode)
- **Supervisor Simulation**: Automated approval/rejection for on-site pause requests
- **Event-Driven**: Async event processing for real-time workflow updates
- **API Integration**: RESTful APIs for workflow operations
- **Audit Logging**: Immutable audit trail for all workflow actions

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Node.js       │    │   Python        │    │   RL Agent      │
│   Server        │◄──►│   FastAPI       │◄──►│   (Q-Learning)  │
│   (Port 3000)   │    │   (Port 8001)   │    │                 │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│ Event Queue     │    │ State Manager   │    │ Reward System   │
│ (Cron Jobs)     │    │ (JSON Files)    │    │ (Feedback Loop) │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## Quick Start

### Python API (Primary)

```bash
# Start the Python API server
python simple_api.py --port 8001
```

### Node.js Server (Optional Event Layer)

```bash
cd workflow
npm install
npm start
```

## API Endpoints

### Workflow Operations

- `POST /workflow/pause` - Request pause day
- `POST /workflow/aims` - Submit AIMS
- `GET /workflow/state/{employee_id}` - Get workflow state
- `POST /workflow/evaluate/{employee_id}` - Trigger RL evaluation
- `GET /workflow/pending-pauses` - Get pending pause requests
- `POST /workflow/set-work-mode/{employee_id}` - Set work mode (WFH/on-site)
- `POST /workflow/alert` - Receive alerts from Vijay/Sankalp
- `GET /workflow/stats` - Get workflow statistics

### Example Usage

```bash
# Set employee work mode
curl -X POST http://localhost:8001/workflow/set-work-mode/emp001 \
  -H "Content-Type: application/json" \
  -d '{"mode": "on-site"}'

# Submit AIMS
curl -X POST http://localhost:8001/workflow/aims \
  -H "Content-Type: application/json" \
  -d '{"employee_id": "emp001"}'

# Request pause
curl -X POST http://localhost:8001/workflow/pause \
  -H "Content-Type: application/json" \
  -d '{"employee_id": "emp001", "reason": "Medical appointment"}'

# Check workflow state
curl http://localhost:8001/workflow/state/emp001
```

## RL System

### States
- Employee ID
- Work mode (WFH/on-site)
- AIMS submitted today (boolean)
- Pause requested (boolean)
- Time of day (hour)

### Actions
- `enforce_aims_submission` - Require AIMS submission
- `allow_pause_wfh` - Allow WFH pause
- `approve_pause_onsite` - Approve on-site pause
- `reject_pause_onsite` - Reject on-site pause
- `send_reminder` - Send reminder notification

### Rewards
- +1.0: Successful AIMS submission
- -0.5: Failed to submit AIMS (penalty)
- +0.5: Appropriate pause approval
- -0.3: Inappropriate pause decision

## Supervisor Simulation

### WFH Pauses
- **Always approved** automatically

### On-Site Pauses
- **Probability-based approval** considering:
  - AIMS submission history (+30% if submitted today)
  - Valid reason provided (+20% if reason given)
  - Base approval rate: 50%
  - Maximum approval rate: 90%

## Event-Driven Automation

### Event Types
- `task_completed` - Triggered after AIMS submission
- `pause_request` - Triggered when pause requested
- `daily_reset` - Daily state reset at 9 AM
- `external_alert` - Alerts from Vijay/Sankalp systems

### Cron Jobs (Node.js)
- **Every minute**: Process queued events
- **Daily at 9 AM**: Reset daily workflow states

## Integration Points

### Receives from Vijay (AI Backend)
- AI insights and alerts via `/workflow/alert`
- Intelligent recommendations for workflow decisions

### Receives from Sankalp (Compliance)
- Compliance violations and audit alerts
- Privacy consent status updates

### Provides to Nisarg (Dashboard)
- Real-time workflow states
- RL performance metrics
- Audit logs for compliance

## Configuration

### Environment Variables
```env
PYTHON_API_URL=http://localhost:8001  # Python API endpoint
PORT=3000                            # Node.js server port
```

### RL Parameters
```python
learning_rate = 0.1
discount_factor = 0.9
exploration_rate = 0.2
```

## Testing

### Basic Test
```bash
# Test AIMS submission and RL learning
python -c "
from workflow.state_manager import workflow_state_manager
from workflow.rl_agent import workflow_rl_agent

# Set work mode
workflow_state_manager.set_work_mode('test_emp', 'on-site')

# Submit AIMS
workflow_state_manager.submit_aims('test_emp')

# Check RL decision
action, decision = workflow_rl_agent.decide_action('test_emp', 'on-site', True, False, 10)
print(f'RL Decision: {action} -> {decision}')
"
```

## Files

- `state_manager.py` - Workflow state persistence
- `rl_agent.py` - Q-learning RL agent
- `api.py` - FastAPI router
- `server.js` - Node.js event server
- `package.json` - Node.js dependencies

## Future Enhancements

- Advanced RL algorithms (PPO, DQN)
- Multi-agent coordination
- Predictive analytics for pause requests
- Integration with calendar systems
- Mobile notifications
- Advanced supervisor AI simulation