const express = require('express');
const axios = require('axios');
const cron = require('node-cron');

const app = express();
const PORT = process.env.PORT || 3000;
const PYTHON_API_URL = process.env.PYTHON_API_URL || 'http://localhost:8001';

// Middleware
app.use(express.json());
app.use(express.urlencoded({ extended: true }));

// Event-driven system simulation
let workflowEvents = [];

// Middleware to log requests
app.use((req, res, next) => {
    console.log(`${new Date().toISOString()} - ${req.method} ${req.path}`);
    next();
});

// Routes

// Pause endpoint - WFH flexible, on-site supervisor-controlled
app.post('/pause', async (req, res) => {
    try {
        const { employee_id, reason } = req.body;

        console.log(`🔄 Processing pause request for ${employee_id}`);

        // Forward to Python API
        const response = await axios.post(`${PYTHON_API_URL}/workflow/pause`, {
            employee_id,
            reason
        });

        // Add to event queue
        workflowEvents.push({
            type: 'pause_request',
            employee_id,
            reason,
            timestamp: new Date().toISOString()
        });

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
            employee_id
        });

        // Add to event queue
        workflowEvents.push({
            type: 'aims_submission',
            employee_id,
            timestamp: new Date().toISOString()
        });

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

        const response = await axios.post(`${PYTHON_API_URL}/workflow/set-work-mode/${employee_id}?mode=${mode}`);
        res.json(response.data);
    } catch (error) {
        console.error('Error setting work mode:', error.message);
        res.status(500).json({ error: 'Failed to set work mode' });
    }
});

// Receive alerts from Vijay and Sankalp
app.post('/alert', async (req, res) => {
    try {
        const alert = req.body;
        console.log(`🚨 Received alert: ${alert.type} for ${alert.employee_id}`);

        // Forward to Python API
        const response = await axios.post(`${PYTHON_API_URL}/workflow/alert`, alert);

        // Add to event queue
        workflowEvents.push({
            type: 'external_alert',
            alert_type: alert.type,
            employee_id: alert.employee_id,
            details: alert,
            timestamp: new Date().toISOString()
        });

        res.json(response.data);
    } catch (error) {
        console.error('Error processing alert:', error.message);
        res.status(500).json({ error: 'Failed to process alert' });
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

// Event processing endpoint
app.get('/events', (req, res) => {
    res.json({
        total_events: workflowEvents.length,
        recent_events: workflowEvents.slice(-10) // Last 10 events
    });
});

// Health check
app.get('/health', (req, res) => {
    res.json({
        status: 'healthy',
        timestamp: new Date().toISOString(),
        python_api: PYTHON_API_URL,
        events_queued: workflowEvents.length
    });
});

// Event processing simulation (runs every minute)
cron.schedule('* * * * *', async () => {
    console.log(`⏰ Processing ${workflowEvents.length} queued events`);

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

// Daily reset (runs at 9 AM)
cron.schedule('0 9 * * *', async () => {
    console.log('🌅 Daily reset triggered');

    try {
        // This would trigger daily reset in Python API
        // For now, just log
        console.log('Daily workflow states reset');
    } catch (error) {
        console.error('Error during daily reset:', error.message);
    }
});

// Start server
app.listen(PORT, () => {
    console.log(`🚀 Workflow Automation Server running on port ${PORT}`);
    console.log(`📡 Proxying to Python API at ${PYTHON_API_URL}`);
    console.log(`⏰ Event processing: Every minute`);
    console.log(`🌅 Daily reset: 9 AM daily`);
});

module.exports = app;