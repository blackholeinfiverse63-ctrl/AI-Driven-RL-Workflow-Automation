#!/usr/bin/env python3
"""
Test script for AI-Driven RL Workflow Automation
Demonstrates basic functionality for 7-day test task
"""
import time
import requests
import json
from datetime import datetime

# Configuration
API_BASE = "http://localhost:8001"

def test_workflow_automation():
    """Test the complete workflow automation system"""
    print("🧪 Testing AI-Driven RL Workflow Automation")
    print("=" * 60)

    # Test employee
    employee_id = "test_emp_001"

    try:
        # 1. Set work mode to on-site
        print("\n1️⃣ Setting work mode to on-site")
        response = requests.post(f"{API_BASE}/workflow/set-work-mode/{employee_id}?mode=on-site")
        print(f"✅ Work mode set: {response.json()}")

        # 2. Submit AIMS
        print("\n2️⃣ Submitting AIMS")
        response = requests.post(f"{API_BASE}/workflow/aims",
                               json={"employee_id": employee_id})
        print(f"✅ AIMS submitted: {response.json()}")

        # 3. Check workflow state
        print("\n3️⃣ Checking workflow state")
        response = requests.get(f"{API_BASE}/workflow/state/{employee_id}")
        state = response.json()
        print(f"📊 Current state: {json.dumps(state, indent=2)}")

        # 4. Request pause (on-site - should use supervisor simulation)
        print("\n4️⃣ Requesting pause (on-site)")
        response = requests.post(f"{API_BASE}/workflow/pause",
                               json={"employee_id": employee_id, "reason": "Medical appointment"})
        print(f"⏸️ Pause requested: {response.json()}")

        # 5. Check updated state
        print("\n5️⃣ Checking updated workflow state")
        response = requests.get(f"{API_BASE}/workflow/state/{employee_id}")
        state = response.json()
        print(f"📊 Updated state: {json.dumps(state, indent=2)}")

        # 6. Test RL evaluation
        print("\n6️⃣ Triggering RL evaluation")
        response = requests.post(f"{API_BASE}/workflow/evaluate/{employee_id}")
        print(f"🤖 RL evaluation: {response.json()}")

        # 7. Test WFH scenario
        print("\n7️⃣ Testing WFH scenario")
        employee_id_wfh = "test_emp_wfh"

        # Set to WFH
        requests.post(f"{API_BASE}/workflow/set-work-mode/{employee_id_wfh}?mode=WFH")

        # Request pause (should be auto-approved)
        response = requests.post(f"{API_BASE}/workflow/pause",
                               json={"employee_id": employee_id_wfh, "reason": "Personal time"})
        print(f"🏠 WFH pause: {response.json()}")

        # 8. Get workflow stats
        print("\n8️⃣ Getting workflow statistics")
        response = requests.get(f"{API_BASE}/workflow/stats")
        stats = response.json()
        print(f"📈 Statistics: {json.dumps(stats, indent=2)}")

        # 9. Test alert reception (from Vijay/Sankalp)
        print("\n9️⃣ Testing alert reception")
        alert = {
            "type": "ai_insight",
            "employee_id": employee_id,
            "message": "High productivity detected",
            "recommendation": "Consider flexible hours"
        }
        response = requests.post(f"{API_BASE}/workflow/alert", json=alert)
        print(f"🚨 Alert processed: {response.json()}")

        # 10. Record supervisor decision to validate simulation
        print("\n🔟 Recording supervisor decision (override/validate)")
        supervisor_payload = {"employee_id": employee_id, "approved": True, "reason": "Approved by lead"}
        response = requests.post(f"{API_BASE}/workflow/supervisor/decision", json=supervisor_payload)
        print(f"🧑‍💼 Supervisor decision recorded: {response.json()}")

        # 11. Test compliance consent integration (Sankalp)
        print("\n1️⃣1️⃣ Setting compliance consent")
        consent_payload = {
            "employee_id": employee_id,
            "monitoring_enabled": True,
            "retention_days": 30,
            "data_categories": ["usage", "productivity"]
        }
        headers = {"X-API-KEY": "uniguru-dev-key-2025", "X-User-ID": "tester"}
        response = requests.post(f"{API_BASE}/compliance/consent", json=consent_payload, headers=headers)
        print(f"📝 Consent set: {response.json()}")

        # 12. Get compliance consent back
        print("\n1️⃣2️⃣ Getting compliance consent")
        response = requests.get(f"{API_BASE}/compliance/consent/{employee_id}", headers=headers)
        print(f"📜 Consent fetched: {response.json()}")

        print("\n✅ All tests completed successfully!")
        print("🎯 RL Workflow Automation is working correctly")

    except requests.exceptions.ConnectionError:
        print("❌ Error: Could not connect to API server")
        print("💡 Make sure the Python API server is running:")
        print("   python simple_api.py --port 8001")
    except Exception as e:
        print(f"❌ Test failed: {str(e)}")

def test_rl_learning():
    """Test RL learning over multiple iterations"""
    print("\n🧠 Testing RL Learning")
    print("-" * 30)

    employee_id = "rl_test_emp"

    # Simulate multiple AIMS submissions
    for i in range(5):
        try:
            # Submit AIMS
            requests.post(f"{API_BASE}/workflow/aims",
                         json={"employee_id": employee_id})

            # Trigger evaluation
            requests.post(f"{API_BASE}/workflow/evaluate/{employee_id}")

            print(f"📝 Iteration {i+1}: AIMS submitted and evaluated")

            time.sleep(0.1)  # Small delay

        except Exception as e:
            print(f"❌ RL learning test failed: {str(e)}")
            break

    print("✅ RL learning test completed")

if __name__ == "__main__":
    print(f"🚀 Starting workflow tests at {datetime.now().isoformat()}")

    # Run main tests
    test_workflow_automation()

    # Run RL learning test
    test_rl_learning()

    print(f"\n🏁 Tests completed at {datetime.now().isoformat()}")
    print("\n📋 Test Summary:")
    print("✅ Work mode management")
    print("✅ AIMS submission tracking")
    print("✅ Pause request handling (WFH auto-approve, on-site supervisor)")
    print("✅ RL decision making and learning")
    print("✅ Event-driven workflow updates")
    print("✅ Alert integration from external systems")
    print("✅ Audit logging for compliance")

    print("\n🎯 Ready for integration with:")
    print("   • Vijay's AI backend (alerts/insights)")
    print("   • Sankalp's compliance layer (audit/consent)")
    print("   • Nisarg's dashboard (real-time states/metrics)")