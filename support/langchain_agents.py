"""
support/langchain_agents.py

Lessons 117-132: Complete Hierarchical Multi-Agent Customer Support System
==========================================================================
- Lesson 117: LangChain Client Initialization
- Lesson 118-119: Support Tools with @tool
- Lesson 120: Rebuilding Support Agent with create_agent()
- Lesson 121: Checkpointer (InMemorySaver) for Conversation Memory
- Lesson 122: Multi-turn Agent Execution
- Lesson 123: AgentLogs for Maya's Reply
- Lesson 124: Support Tool Call Logging with LangChain Middleware
- Lesson 125: Real-time Event Publishing (SSE)
- Lesson 126: Senior Support Manager Agent
- Lesson 127: Wiring Manager Agent to Support Agent (escalate_to_manager)
- Lesson 128: Manager AgentLogs & Event Publishing
- Lesson 129: Fraud Risk Analyst Agent
- Lesson 130: Assess Fraud Risk Tool (assess_fraud_risk)
- Lesson 131: Risk AgentLogs & Event Publishing
- Lesson 132: Manager Agent Middleware
"""

import os
import django

if not os.environ.get("DJANGO_SETTINGS_MODULE"):
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "dj_ai_employee_main.settings")
    try:
        django.setup()
    except Exception:
        pass

from django.conf import settings
from decouple import config
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import create_agent
from langchain.agents.middleware import wrap_tool_call
from langchain.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

from .models import Conversation, AgentLog
from .event_queue import publish
from .langchain_tools import (
    get_order_details,
    get_refund_history,
    check_delivery_status,
    search_knowledge_base,
    get_customer_risk_profile,
)
from .agent import (
    SUPPORT_SYSTEM_PROMPT,
    MANAGER_SYSTEM_PROMPT,
    RISK_SYSTEM_PROMPT,
)

# ==============================================================================
# Helper to extract clean text from message content
# ==============================================================================
import threading

# Thread-local storage to track active conversation across agent tools & middlewares
_active_context = threading.local()


def extract_text(content) -> str:
    if isinstance(content, list):
        return " ".join([c.get("text", "") for c in content if isinstance(c, dict)])
    return str(content)


def get_conversation_from_request(request):
    """Safely extracts the active Conversation from LangGraph runtime config."""
    try:
        thread_id = request.runtime.config.get("configurable", {}).get("thread_id")
        if thread_id and str(thread_id).isdigit():
            return Conversation.objects.filter(id=int(thread_id)).first()
    except Exception:
        pass
    return None


# ==============================================================================
# 1. Initialize Google Gemini Chat Client
# ==============================================================================
llm = ChatGoogleGenerativeAI(
    model=getattr(settings, "GEMINI_MODEL", "gemini-3.5-flash-lite"),
    google_api_key=getattr(settings, "GEMINI_API_KEY", config("GEMINI_API_KEY")),
)


# ==============================================================================
# 2. Fraud Risk Analyst Agent, Middleware & Tool (Lessons 129, 130, 131)
# ==============================================================================
# Risk Agent Middleware for logging Risk Agent's internal tool calls (e.g. get_customer_risk_profile)
@wrap_tool_call
def risk_tool_middleware(request, handler):
    tool_name = request.tool_call["name"]
    tool_args = request.tool_call["args"]
    print(f"[Risk Tool Call] {tool_name} with {tool_args}")

    conv = get_conversation_from_request(request) or getattr(_active_context, "conv", None)
    if conv:
        AgentLog.objects.create(
            conversation=conv,
            event_type="tool_call",
            message=f"[Risk Analyst] Calling tool {tool_name} with {tool_args}",
        )
        publish(conv.id, {
            "type": "tool_call",
            "message": f"[Risk Analyst] Calling tool {tool_name} with {tool_args}",
        })

    result = handler(request)
    result_content = getattr(result, "content", result)
    print(f"[Risk Tool Result] {tool_name} finished")

    if conv:
        AgentLog.objects.create(
            conversation=conv,
            event_type="tool_result",
            message=f"[Risk Analyst] {tool_name} returned: {result_content}",
        )
        publish(conv.id, {
            "type": "tool_result",
            "message": f"[Risk Analyst] {tool_name} returned: {result_content}",
        })

    return result


# Lesson 129: Creating Risk Agent with Risk Tool Middleware
risk_agent = create_agent(
    model=llm,
    tools=[get_customer_risk_profile],
    system_prompt=RISK_SYSTEM_PROMPT.strip(),
    middleware=[risk_tool_middleware],
)


# Lesson 130 & 131: Assess Fraud Risk Tool + Risk AgentLogs & Events
@tool
def assess_fraud_risk(customer_profile: str) -> str:
    """Assess fraud risk for a customer based on their profile, order history, and refund patterns.
    Pass customer user ID or profile summary to get a clear risk verdict (LOW / MEDIUM / HIGH)."""
    print("[Risk Agent] Assessing fraud risk for profile:", customer_profile[:80])
    
    result = risk_agent.invoke({
        "messages": [{"role": "user", "content": customer_profile}]
    })
    verdict = extract_text(result["messages"][-1].content)
    
    # Lesson 131: Risk AgentLogs & SSE Events
    active_conv = getattr(_active_context, "conv", None)
    if active_conv:
        AgentLog.objects.create(
            conversation=active_conv,
            event_type="risk",
            message=verdict,
        )
        publish(active_conv.id, {
            "type": "risk",
            "message": verdict,
        })
        
    return verdict


# ==============================================================================
# 3. Manager Agent & Middleware (Lessons 126, 128, 132)
# ==============================================================================
# Lesson 132: Manager Agent Middleware for logging Manager's internal tool calls
@wrap_tool_call
def manager_tool_middleware(request, handler):
    tool_name = request.tool_call["name"]
    tool_args = request.tool_call["args"]
    print(f"[Manager Tool Call] {tool_name} with {tool_args}")
    
    conv = get_conversation_from_request(request) or getattr(_active_context, "conv", None)
    if conv:
        AgentLog.objects.create(
            conversation=conv,
            event_type="tool_call",
            message=f"[Manager] Calling tool {tool_name} with {tool_args}",
        )
        publish(conv.id, {
            "type": "tool_call",
            "message": f"[Manager] Calling tool {tool_name} with {tool_args}",
        })

    result = handler(request)
    result_content = getattr(result, "content", result)
    print(f"[Manager Tool Result] {tool_name} finished")

    if conv:
        AgentLog.objects.create(
            conversation=conv,
            event_type="tool_result",
            message=f"[Manager] {tool_name} returned: {result_content}",
        )
        publish(conv.id, {
            "type": "tool_result",
            "message": f"[Manager] {tool_name} returned: {result_content}",
        })

    return result


MANAGER_TOOLS = [
    get_order_details,
    get_refund_history,
    check_delivery_status,
    search_knowledge_base,
    get_customer_risk_profile,
    assess_fraud_risk,
]

# Lesson 126: Creating Senior Support Manager Agent
manager_agent = create_agent(
    model=llm,
    tools=MANAGER_TOOLS,
    system_prompt=MANAGER_SYSTEM_PROMPT.strip(),
    middleware=[manager_tool_middleware],
)


# Lesson 127 & 128: Wiring Manager Agent To Support Agent + Manager Events
@tool
def escalate_to_manager(case_summary: str) -> str:
    """Escalate case to senior support manager for refund decision.
    Use this when a customer requests a refund or cancellation after checking order details and refund history."""
    print("[Escalate To Manager] Case Summary:", case_summary[:80])
    
    result = manager_agent.invoke({
        "messages": [{"role": "user", "content": case_summary}]
    })
    decision = extract_text(result["messages"][-1].content)
    
    # Lesson 128: AgentLogs and Manager Events
    active_conv = getattr(_active_context, "conv", None)
    if active_conv:
        AgentLog.objects.create(
            conversation=active_conv,
            event_type="manager",
            message=decision,
        )
        publish(active_conv.id, {
            "type": "manager",
            "message": decision,
        })
        
    return decision


# ==============================================================================
# 4. Support Agent (Maya) Middleware & Configuration (Lessons 120-125)
# ==============================================================================
# Lesson 124: Support Agent Tool Middleware
@wrap_tool_call
def support_tool_middleware(request, handler):
    tool_name = request.tool_call["name"]
    tool_args = request.tool_call["args"]
    print(f"[Support Tool Call] {tool_name} with {tool_args}")

    conv = get_conversation_from_request(request) or getattr(_active_context, "conv", None)
    if conv:
        AgentLog.objects.create(
            conversation=conv,
            event_type="tool_call",
            message=f"Calling tool {tool_name} with {tool_args}",
        )
        publish(conv.id, {
            "type": "tool_call",
            "message": f"Calling tool {tool_name} with {tool_args}",
        })

    result = handler(request)
    result_content = getattr(result, "content", result)
    print(f"[Support Tool Result] {tool_name} finished")

    if conv:
        AgentLog.objects.create(
            conversation=conv,
            event_type="tool_result",
            message=f"{tool_name} returned: {result_content}",
        )
        publish(conv.id, {
            "type": "tool_result",
            "message": f"{tool_name} returned: {result_content}",
        })

    return result


SUPPORT_TOOLS = [
    get_order_details,
    get_refund_history,
    check_delivery_status,
    search_knowledge_base,
    escalate_to_manager,
]

# Lesson 121: Checkpointer for Support Agent Memory
checkpointer = InMemorySaver()

# Lesson 120 + 121 + 124: Maya Support Agent
support_agent = create_agent(
    model=llm,
    tools=SUPPORT_TOOLS,
    system_prompt=SUPPORT_SYSTEM_PROMPT.strip(),
    checkpointer=checkpointer,
    middleware=[support_tool_middleware],
)


# ==============================================================================
# Main Runner: run_support_agent_langchain (Lessons 122, 123, 125)
# ==============================================================================
def run_support_agent_langchain(user_message: str, conversation_id=None, order_id=None, user_id=None) -> str:
    """
    Executes the multi-agent LangChain support flow for a customer message.
    - Sets thread_id for conversation memory in Checkpointer (Lesson 121)
    - Automatically delegates: Support Agent -> Manager Agent -> Risk Agent (Lessons 126-130)
    - Records AgentLogs and publishes real-time SSE events for tools, manager, risk & final reply (Lessons 123-125, 128, 131, 132)
    """
    conv = None
    if conversation_id and str(conversation_id).isdigit():
        conv = Conversation.objects.filter(id=int(conversation_id)).first()

    # Bind active conversation to thread-local context for tools & middleware
    _active_context.conv = conv

    # Build prompt context if order and customer info are available
    context_instruction = ""
    if conv:
        order = conv.order
        user = conv.user
        customer_name = user.first_name or user.username
        context_instruction = f"""
[Current Context: Customer: {customer_name} (ID #{user.id}), Selected Order: #{order.id} ({order.product_name}, Status: {order.status}, Amount: ₹{order.amount})]
"""

    formatted_message = f"{user_message.strip()} {context_instruction}".strip()

    config = {
        "configurable": {
            "thread_id": str(conversation_id or "default_thread")
        }
    }

    result = support_agent.invoke(
        {"messages": [{"role": "user", "content": formatted_message}]},
        config=config,
    )

    last_message = result["messages"][-1]
    reply_text = extract_text(last_message.content)

    # Lesson 123 & 125: Log final reply to AgentLog and publish SSE event
    if conv:
        AgentLog.objects.create(
            conversation=conv,
            event_type="final",
            message=reply_text,
        )
        publish(conv.id, {
            "type": "message",
            "message": reply_text,
        })

    return reply_text
