const express = require('express');
const axios = require('axios');
const cron = require('node-cron');

const app = express();
const PORT = process.env.PORT || 3000;
const PYTHON_API_URL = process.env.PYTHON_API_URL || 'http://localhost:8001';
const COMPLIANCE_API_KEY = process.env.COMPLIANCE_API_KEY || 'uniguru-dev-key-2025';

// Middleware
app.use(express.json());
app.use(express.urlencoded({ extended: true }));

// In-memory event store and SSE clients
let workflowEvents = [];
const sseClients = new Set();

function sseSend(res, data) {
  try {
    res.write(`data: ${JSON.stringify(data)}\n\n`);
  } catch (e) {
    // Client may have disconnected
  }
}

function broadcast(event) {
  for (const res of sseClients) {
    sseSend(res, event);
  }
}

// Middleware to log requests
app.use((req, res, next) => {
  console.log(`${new Date().toISOString()} - ${req.method} ${req.path}`);
  next();
});

// ===================== SSE ENDPOINT =====================
app.get('/events/stream', (req, res) => {
  res.setHeader('Content-Type', 'text/event-stream');
  res.setHeader('Cache-Control', 'no-cache');
  res.setHeader('Connection', 'keep-alive');

  // Initial handshake event
  sseSend(res, { type: 'connected', timestamp: new Date().toISOString() });

  sseClients.add(res);

  req.on('close', () => {
    sseClients.delete(res);
  });
});

// ===================== ROUTES =====================

// Pause endpoint
app.post('/pause', async (req, res) => {
  try {
    const { employee_id, reason } = req.body;

    console.log(`🔄 Processing pause request for ${employee_id}`);

    // Forward to Python API
    const response = await axios.post(`${PYTHON_API_URL}/workflow/pause`, {
      employee_id,
      reason,
    });

    const evt = {
      type: 'pause_request',
      employee_id,
      reason,
      timestamp: new Date().toISOString(),
    };

    // Add to event queue and broadcast
    workflowEvents.push(evt);
    broadcast({ channel: 'workflow', event: evt });

    res.json(response.data);
  } catch (error) {
    console.error('Error processing pause request:', error.message);
    res.status(500).json({ error: 'Failed to process pause request' });
  }
});

// AIMS submission endpoint
app.post('/aims', async (req, res) => {
  try {
    const { employee_id } = req.body;

    console.log(`📝 Processing AIMS submission for ${employee_id}`);

    // Forward to Python API
    const response = await axios.post(`${PYTHON_API_URL}/workflow/aims`, {
      employee_id,
    });

    const evt = {
      type: 'aims_submission',
      employee_id,
      timestamp: new Date().toISOString(),
    };

    // Add to event queue and broadcast
    workflowEvents.push(evt);
    broadcast({ channel: 'workflow', event: evt });

    res.json(response.data);
  } catch (error) {
    console.error('Error processing AIMS submission:', error.message);
    res.status(500).json({ error: 'Failed to process AIMS submission' });
  }
});

// Get workflow state
app.get('/state/:employee_id', async (req, res) => {
  try {
    const { employee_id } = req.params;
    const response = await axios.get(`${PYTHON_API_URL}/workflow/state/${employee_id}`);
    res.json(response.data);
  } catch (error) {
    console.error('Error getting workflow state:', error.message);
    res.status(500).json({ error: 'Failed to get workflow state' });
  }
});

// Set work mode
app.post('/work-mode/:employee_id', async (req, res) => {
  try {
    const { employee_id } = req.params;
    const { mode } = req.body;

    const response = await axios.post(
      `${PYTHON_API_URL}/workflow/set-work-mode/${employee_id}?mode=${encodeURIComponent(mode)}`
    );

    const evt = {
      type: 'work_mode_set',
      employee_id,
      mode,
      timestamp: new Date().toISOString(),
    };
    broadcast({ channel: 'workflow', event: evt });

    res.json(response.data);
  } catch (error) {
    console.error('Error setting work mode:', error.message);
    res.status(500).json({ error: 'Failed to set work mode' });
  }
});

// Receive alert (compat) and alerts (Vijay)
app.post('/alert', async (req, res) => {
  return handleAlert(req, res);
});
app.post('/alerts', async (req, res) => {
  return handleAlert(req, res);
});

async function handleAlert(req, res) {
  try {
    const alert = req.body;
    console.log(`🚨 Received alert: ${alert.type} for ${alert.employee_id}`);

    // Forward to Python API
    const response = await axios.post(`${PYTHON_API_URL}/workflow/alert`, alert);

    const evt = {
      type: 'external_alert',
      alert_type: alert.type,
      employee_id: alert.employee_id,
      details: alert,
      timestamp: new Date().toISOString(),
    };

    workflowEvents.push(evt);
    broadcast({ channel: 'alerts', event: evt });

    res.json(response.data);
  } catch (error) {
    console.error('Error processing alert:', error.message);
    res.status(500).json({ error: 'Failed to process alert' });
  }
}

// Consent endpoint (Sankalp)
app.post('/consent', async (req, res) => {
  try {
    const consentData = req.body; // { employee_id, monitoring_enabled, retention_days?, data_categories? }
    const userId = req.header('x-user-id') || consentData.user_id || 'system';

    console.log('⚙️ Consent received from Sankalp-like system:', consentData);

    const response = await axios.post(`${PYTHON_API_URL}/compliance/consent`, consentData, {
      headers: {
        'X-API-KEY': COMPLIANCE_API_KEY,
        'X-User-ID': userId,
      },
    });

    const evt = {
      type: 'consent_update',
      employee_id: consentData.employee_id,
      details: consentData,
      timestamp: new Date().toISOString(),
    };
    broadcast({ channel: 'compliance', event: evt });

    res.status(200).json({ message: 'Consent processed', result: response.data });
  } catch (error) {
    console.error('❌ Error processing consent:', error.response?.data || error.message);
    res.status(500).json({ error: 'Consent forwarding failed', details: error.response?.data || error.message });
  }
});

// Get workflow statistics
app.get('/stats', async (req, res) => {
  try {
    const response = await axios.get(`${PYTHON_API_URL}/workflow/stats`);
    res.json(response.data);
  } catch (error) {
    console.error('Error getting workflow stats:', error.message);
    res.status(500).json({ error: 'Failed to get workflow stats' });
  }
});

// Get pending pauses
app.get('/pending-pauses', async (req, res) => {
  try {
    const response = await axios.get(`${PYTHON_API_URL}/workflow/pending-pauses`);
    res.json(response.data);
  } catch (error) {
    console.error('Error getting pending pauses:', error.message);
    res.status(500).json({ error: 'Failed to get pending pauses' });
  }
});

// Event processing summary
app.get('/events', (req, res) => {
  res.json({
    total_events: workflowEvents.length,
    recent_events: workflowEvents.slice(-10), // Last 10 events
  });
});

// Health check
app.get('/health', (req, res) => {
  res.json({
    status: 'healthy',
    timestamp: new Date().toISOString(),
    python_api: PYTHON_API_URL,
    events_queued: workflowEvents.length,
  });
});

// ===================== BACKGROUND TASKS =====================

// Event processing simulation (runs every minute)
cron.schedule('* * * * *', async () => {
  if (workflowEvents.length > 0) {
    console.log(`⏰ Processing ${workflowEvents.length} queued events`);
  }

  // Process events (simulate RL evaluation)
  for (const event of workflowEvents) {
    try {
      if (event.type === 'aims_submission') {
        // Trigger RL evaluation
        await axios.post(`${PYTHON_API_URL}/workflow/evaluate/${event.employee_id}`);
        console.log(`🤖 RL evaluation triggered for ${event.employee_id}`);
      } else if (event.type === 'pause_request') {
        // Pause already processed, but could add additional logic
        console.log(`⏸️ Pause request processed for ${event.employee_id}`);
      }
    } catch (error) {
      console.error(`Error processing event ${event.type}:`, error.message);
    }
  }

  // Clear processed events (in real implementation, mark as processed)
  workflowEvents = [];
});

// Broadcast stats periodically
cron.schedule('*/1 * * * *', async () => {
  try {
    const { data } = await axios.get(`${PYTHON_API_URL}/workflow/stats`);
    broadcast({ channel: 'stats', event: { type: 'stats', payload: data, timestamp: new Date().toISOString() } });
  } catch (error) {
    console.error('Error polling stats:', error.message);
  }
});

// Daily reset (runs at 9 AM)
cron.schedule('0 9 * * *', async () => {
  console.log('🌅 Daily reset placeholder (performed by Python if implemented)');
});

// ===================== START SERVER =====================
app.listen(PORT, () => {
  console.log(`🚀 Workflow Automation Server running on port ${PORT}`);
  console.log(`📡 Proxying to Python API at ${PYTHON_API_URL}`);
  console.log(`⏰ Event processing: Every minute`);
  console.log(`�� Stats broadcast: Every minute`);
  console.log(`🌅 Daily reset: 9 AM daily`);
});

module.exports = app;
