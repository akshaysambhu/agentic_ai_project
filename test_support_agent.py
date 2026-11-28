import os
import django

# Setup Django environment
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "dj_ai_employee_main.settings")
django.setup()

from order.models import Order
from support.models import Conversation, AgentLog
from support.agent import run_support_agent


def run_test(scenario_num: int):
    print("=" * 65)

    if scenario_num == 1:
        print("TEST CASE 1: Order Delivery & Tracking Inquiry (Regular Flow)")
        print("Expected: Agent calls get_order_details -> check_delivery_status")
        print("=" * 65)
        order_id = 1
        user_message = "Hi Maya, where is my order #1? Can you check the delivery tracking status for me?"

    elif scenario_num == 2:
        print("TEST CASE 2: Refund Request for Delivered Order (Manager Flow)")
        print("Expected: Agent calls get_order_details -> get_refund_history -> escalate_to_manager")
        print("=" * 65)
        order_id = 2
        user_message = "My AC in Order #2 is not cooling properly and is making loud noise. I want a refund please."

    elif scenario_num == 3:
        print("TEST CASE 3: Suspicious Customer / High Refund Ratio (Fraud Risk Flow)")
        print("Expected: Agent escalates to Manager -> Manager escalates to Risk Agent -> High Risk flagged")
        print("=" * 65)
        order_id = 14
        user_message = "I want an urgent refund for Order #14 right now, give me my money back immediately!"

    else:
        print("Invalid choice.")
        return

    # Fetch order and conversation
    order = Order.objects.get(id=order_id)
    conversation, _ = Conversation.objects.get_or_create(user=order.user, order=order)

    # Count logs before run
    log_count_before = conversation.agentlogs.count()

    print(f"Customer: {order.user.username} (ID: {order.user_id})")
    print(f"Order: #{order.id} - {order.product_name} (Status: {order.status})")
    print(f"Prompt: \"{user_message}\"")
    print("\n--- AI Agent Execution ---")

    # Run the Agent
    reply = run_support_agent(user_message, conversation=conversation)

    print("\n--- Final Agent Reply ---")
    print(reply)

    print("\n--- Agent Logs Recorded in Database ---")
    new_logs = conversation.agentlogs.all().order_by("created_at")[log_count_before:]
    for log in new_logs:
        print(f"[{log.event_type.upper():<12}] -> {log.message[:90]}...")
    print("=" * 65)


if __name__ == "__main__":
    import sys

    choice = 1
    if len(sys.argv) > 1:
        try:
            choice = int(sys.argv[1])
        except ValueError:
            choice = 1
    else:
        print("\nSelect a Test Case to run:")
        print("1. Order Delivery Tracking (Tools: get_order_details, check_delivery_status)")
        print("2. Refund Request (Tools: get_order_details, get_refund_history, manager)")
        print("3. Fraud / High-Risk Refund (Tools: manager, risk assessment)")
        try:
            user_input = input("\nEnter 1, 2, or 3 [default: 1]: ").strip()
            if user_input in ["1", "2", "3"]:
                choice = int(user_input)
        except Exception:
            choice = 1

    run_test(choice)
