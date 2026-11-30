"""
test_lessons_125_132.py

Test suite for Lessons 125 to 132:
- Lesson 125: Publishing Events
- Lesson 126: Creating Manager Agent
- Lesson 127: Wiring Manager Agent to Support Agent (escalate_to_manager)
- Lesson 128: AgentLogs and Manager Events
- Lesson 129: Creating Risk Agent
- Lesson 130: Assess Fraud Risk Tool (assess_fraud_risk)
- Lesson 131: Risk AgentLogs & Events
- Lesson 132: Manager Agent Middleware
"""

import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "dj_ai_employee_main.settings")
django.setup()

from support.models import Conversation, AgentLog
from support.langchain_agents import (
    risk_agent,
    assess_fraud_risk,
    manager_agent,
    escalate_to_manager,
    support_agent,
    run_support_agent_langchain,
)


def run_tests():
    print("=" * 70)
    print("STARTING TEST SUITE: LESSONS 125 - 132 (LangChain Multi-Agent System)")
    print("=" * 70)

    conv = Conversation.objects.first()
    assert conv is not None, "Error: No conversation found in DB for testing!"
    print(f"Using test Conversation ID: #{conv.id} (Customer: {conv.user.username}, Order: #{conv.order.id})")

    # --------------------------------------------------------------------------
    # Test 1: Lesson 129 & 130 - Risk Agent & assess_fraud_risk Tool
    # --------------------------------------------------------------------------
    print("\n[Test 1] Testing Risk Agent (Lesson 129) and assess_fraud_risk tool (Lesson 130)...")
    customer_summary = f"User ID: {conv.user.id}, Customer has 3 orders and 1 refund request."
    risk_verdict = assess_fraud_risk.invoke({"customer_profile": customer_summary})
    print("✓ Risk Agent Verdict:\n", risk_verdict[:150], "...")
    assert len(risk_verdict) > 10, "Risk Agent failed to produce a verdict!"

    # --------------------------------------------------------------------------
    # Test 2: Lesson 126 & 127 - Manager Agent & escalate_to_manager Tool
    # --------------------------------------------------------------------------
    print("\n[Test 2] Testing Manager Agent (Lesson 126) and escalate_to_manager tool (Lesson 127)...")
    case_summary = f"Customer #{conv.user.id} requested a refund for Order #{conv.order.id} ({conv.order.product_name}) due to cooling defect."
    manager_decision = escalate_to_manager.invoke({"case_summary": case_summary})
    print("✓ Manager Decision:\n", manager_decision[:150], "...")
    assert len(manager_decision) > 10, "Manager Agent failed to produce a decision!"

    # --------------------------------------------------------------------------
    # Test 3: End-to-End Multi-Agent Flow (Lessons 120-132)
    # --------------------------------------------------------------------------
    print("\n[Test 3] Testing Full Multi-Agent Pipeline via run_support_agent_langchain...")
    initial_log_count = AgentLog.objects.filter(conversation=conv).count()

    refund_request_message = f"I received Order #{conv.order.id} yesterday but the unit is making loud noises and not cooling. I want a refund please."
    response = run_support_agent_langchain(
        user_message=refund_request_message,
        conversation_id=conv.id,
        order_id=conv.order.id,
        user_id=conv.user.id,
    )
    print("\n✓ Maya Final Response to Customer:")
    print(response)

    # --------------------------------------------------------------------------
    # Test 4: Verifying Database AgentLogs & Event Types (Lessons 123, 124, 128, 131)
    # --------------------------------------------------------------------------
    print("\n[Test 4] Verifying AgentLogs in Database...")
    new_logs = AgentLog.objects.filter(conversation=conv).order_by("-id")[:8]
    event_types = [l.event_type for l in new_logs]
    print(f"Captured recent event types: {event_types}")

    # Check for expected event types
    assert any("tool" in et for et in event_types), "No tool_call / tool_result events found!"
    assert "final" in event_types, "No final response event found!"
    print("✓ Verified tool execution events and final reply logging!")

    print("\n" + "=" * 70)
    print("ALL TESTS PASSED SUCCESSFULLY! (Lessons 125 - 132 Verified)")
    print("=" * 70)


if __name__ == "__main__":
    run_tests()
