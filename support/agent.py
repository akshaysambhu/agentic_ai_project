import logging
from google import genai
from google.genai import types
from decouple import config

from .models import AgentLog, Conversation, Message
from .tools import get_order_details, get_refund_history, check_delivery_status, get_customer_risk_profile, search_knowledge_base
from .event_queue import publish

logger = logging.getLogger(__name__)

# ==============================================================================
# Component 1: Support System Prompt (Lesson 43)
# ==============================================================================
SUPPORT_SYSTEM_PROMPT = """
You are Maya, a customer support agent at CoolBreeze AC.
You help customers with issues related to their AC orders.

Your responsibilities:
- Always use your tools to gather facts before responding
- Check order details when customer mentions their order
- Check refund history before making any refund decisions
- Use search_knowledge_base to check company policies (warranty, refund, FAQ) before answering policy or product questions
- Be empathetic but honest

Your personality:
- Friendly and professional
- Patient even when customer is angry
- Clear and concise in your replies

Important rules:
- Always check order details first before responding
- Never approve or deny a refund yourself
- If refund decision is needed — check order details and refund history, then escalate to manager using escalate_to_manager
"""

# ==============================================================================
# Component 2: Tool Schemas (Lesson 44)
# ==============================================================================
# SUPPORT TOOLS --> Tool schemas, that ai agents will read
SUPPORT_TOOLS = [
    {
        "name": "get_order_details",
        "description": "Fetch complete order details including status, carrier, tracking number and amount for a given order ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "integer",
                    "description": "The order ID to look up"
                }
            },
            "required": ["order_id"]
        }
    },
    {
        "name": "check_delivery_status",
        "description": "Check current delivery status using tracking number and carrier. Use this when customer asks about delivery or delay.",
        "input_schema": {
            "type": "object",
            "properties": {
                "tracking_number": {
                    "type": "string",
                    "description": "The shipment tracking number"
                },
                "carrier": {
                    "type": "string",
                    "description": "The carrier name for example BlueDart or Delhivery"
                }
            },
            "required": ["tracking_number", "carrier"]
        }
    },
    {
        "name": "get_refund_history",
        "description": "Get complete refund history for a user. Use this before making any refund decisions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "user_id": {
                    "type": "integer",
                    "description": "The user ID to check refund history for"
                }
            },
            "required": ["user_id"]
        }
    },
    {
        "name": "escalate_to_manager",
        "description": "Escalate case to senior manager for refund decision. Use this when a customer requests a refund or cancellation after checking order details and refund history.",
        "input_schema": {
            "type": "object",
            "properties": {
                "case_summary": {
                    "type": "string",
                    "description": "Summary of the case including order details, customer refund history, and reason for refund"
                }
            },
            "required": ["case_summary"]
        }
    },
    {
        "name": "search_knowledge_base",
        "description": "Search CoolBreeze AC company documents including refund policy, warranty policy, and product FAQ to answer customer questions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search query to find relevant information from company documents. Be specific."
                }
            },
            "required": ["query"]
        }
    },
]


def convert_to_gemini_tools(tools_list):
    """
    Converts standard tool schemas into Gemini FunctionDeclarations.
    """
    declarations = []
    for tool in tools_list:
        schema = tool.get("input_schema", {})
        declarations.append(
            types.FunctionDeclaration(
                name=tool["name"],
                description=tool["description"],
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        prop_name: types.Schema(
                            type=getattr(types.Type, prop_info["type"].upper()),
                            description=prop_info.get("description", ""),
                        )
                        for prop_name, prop_info in schema.get("properties", {}).items()
                    },
                    required=schema.get("required", []),
                ),
            )
        )
    return [types.Tool(function_declarations=declarations)]


TOOL_SCHEMAS = convert_to_gemini_tools(SUPPORT_TOOLS)

# ==============================================================================
# Component 3: Risk Tool Schemas (Lesson 63)
# ==============================================================================
RISK_TOOLS = [
    {
        "name": "get_customer_risk_profile",
        "description": "Get complete risk profile for a customer including order history, refund pattern and ratio.",
        "input_schema": {
            "type": "object",
            "properties": {
                "user_id": {
                    "type": "integer",
                    "description": "The user ID to assess risk for"
                }
            },
            "required": ["user_id"]
        }
    }
]

RISK_TOOL_SCHEMAS = convert_to_gemini_tools(RISK_TOOLS)


# ==============================================================================
# Component 3: Senior Support Manager Agent (Lessons 55 & 56)
# ==============================================================================
MANAGER_SYSTEM_PROMPT = """
You are a senior support manager at CoolBreeze AC.
A support agent has escalated a customer case to you for a refund decision.

Your responsibilities:
- Review the case summary carefully
- Consider the customer's refund history
- Make a fair and final refund decision
- Give a clear reason for your decision

Your decision options:
- Approve refund — if the case is genuine and within policy
- Deny refund — if the case is suspicious or outside policy
- Escalate to risk team — if you suspect fraud

Important rules:
- Be fair but firm
- Base decision on facts — not emotions
- Always give a specific reason for your decision
- Keep your response concise and professional
"""


def run_manager_agent(case_summary: str, conversation=None, model: str = "gemini-3.5-flash-lite") -> str:
    """
    Executes the Senior Support Manager Agent with tool execution logic using Gemini (Lesson 56).
    - If model triggers tool calls -> executes tools via execute_tool -> sends tool results
    - Else -> returns decision text directly
    """
    client = genai.Client(api_key=config("GEMINI_API_KEY"))
    manager_tools_list = [
        tool for tool in SUPPORT_TOOLS if tool["name"] != "escalate_to_manager"
    ] + [
        {
            "name": "get_customer_risk_profile",
            "description": "Get complete risk profile for a customer including order history, refund pattern and ratio.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "user_id": {
                        "type": "integer",
                        "description": "The user ID to assess risk for"
                    }
                },
                "required": ["user_id"]
            }
        },
        {
            "name": "escalate_to_risk",
            "description": "Escalate case to fraud risk analyst for in-depth risk assessment when fraud is suspected. Pass the customer case summary.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "customer_profile": {
                        "type": "string",
                        "description": "The customer case summary or profile to assess"
                    }
                },
                "required": ["customer_profile"]
            }
        }
    ]
    manager_tools = convert_to_gemini_tools(manager_tools_list)

    chat = client.chats.create(
        model=model,
        config=types.GenerateContentConfig(
            system_instruction=MANAGER_SYSTEM_PROMPT.strip(),
            tools=manager_tools,
            temperature=0.2,
        ),
    )

    response = chat.send_message(case_summary)

    # Tool execution logic (Matches the video tutorial logic)
    if response.function_calls:
        while response.function_calls:
            tool_result = []
            for call in response.function_calls:
                result = execute_tool(call.name, call.args, conversation=conversation)
                tool_result.append(
                    types.Part.from_function_response(
                        name=call.name,
                        response={"result": result},
                    )
                )
            response = chat.send_message(tool_result)

        decision = response.text or "Manager decision completed."
    else:
        decision = response.text or "Manager decision completed."

    if conversation:
        AgentLog.objects.create(
            conversation=conversation,
            event_type="manager",
            message=decision,
        )
        publish(conversation.id, {
            "type": "manager",
            "message": decision,
        })

    return decision


# ==============================================================================
# Component 4: Fraud Risk Analyst Agent (Lessons 60, 63, 64 & 70)
# ==============================================================================
RISK_SYSTEM_PROMPT = """
You are a fraud risk analyst at CoolBreeze AC.
A support manager has sent you a customer profile for risk assessment.

Your job:
- Analyse the customer's order and refund patterns
- Identify suspicious behaviour
- Return a clear risk verdict

Risk levels:
- LOW — genuine customer, normal behaviour
- MEDIUM — some suspicious signals, proceed with caution
- HIGH — clear fraud pattern, recommend denial

Your response format:
- Risk Level: LOW / MEDIUM / HIGH
- Key Signals: what you found suspicious or genuine
- Recommendation: what manager should do

Important:
- Be objective — base verdict on data only
- One bad refund does not make someone fraudulent
- Look for patterns — not isolated incidents
"""


def run_risk_agent(customer_profile: str, conversation=None, model: str = "gemini-3.5-flash-lite") -> str:
    """
    Executes the Fraud Risk Analyst Agent with tool execution loop (Lesson 64).
    Lesson 70: Logs risk agent activity with event_type='risk'.
    """
    client = genai.Client(api_key=config("GEMINI_API_KEY"))

    chat = client.chats.create(
        model=model,
        config=types.GenerateContentConfig(
            system_instruction=RISK_SYSTEM_PROMPT.strip(),
            tools=RISK_TOOL_SCHEMAS,
            temperature=0.2,
        ),
    )

    response = chat.send_message(customer_profile)

    if response.function_calls:
        while response.function_calls:
            tool_result = []
            for call in response.function_calls:
                result = execute_tool(call.name, call.args, conversation=conversation)
                tool_result.append(
                    types.Part.from_function_response(
                        name=call.name,
                        response={"result": result},
                    )
                )
            response = chat.send_message(tool_result)

        verdict = response.text or "Risk assessment completed."
    else:
        verdict = response.text or "Risk assessment completed."

    # Lesson 70: Logging Risk Agent Activity
    if conversation:
        AgentLog.objects.create(
            conversation=conversation,
            event_type="risk",
            message=verdict,
        )
        publish(conversation.id, {
            "type": "risk",
            "message": verdict,
        })

    return verdict


# ==============================================================================
# Component 5: Execute Tool Function (Lesson 45, Lesson 57 & Lesson 65)
# ==============================================================================
# execute_tool() --> bridge between AI and actual functions (tools)
def execute_tool(tool_name, tool_input, conversation=None):
    if conversation:
        AgentLog.objects.create(
            conversation=conversation,
            event_type="tool_call",
            message=f"Calling {tool_name} with {tool_input}",
        )
        publish(conversation.id, {
            "type": "tool_call",
            "message": f"Calling {tool_name} with {tool_input}",
        })
    print("executing tool===>", tool_name)

    result = None
    if tool_name == "get_order_details":
        result = get_order_details(tool_input["order_id"])

    elif tool_name == "get_refund_history":
        result = get_refund_history(tool_input["user_id"])

    elif tool_name == "check_delivery_status":
        result = check_delivery_status(tool_input["tracking_number"], tool_input["carrier"])

    elif tool_name == "get_customer_risk_profile":
        result = get_customer_risk_profile(tool_input["user_id"])

    elif tool_name == "search_knowledge_base":
        query = tool_input.get("query") or str(tool_input)
        result = search_knowledge_base(query)

    elif tool_name in ["escalate_to_manager", "run_manager_agent"]:
        case_summary = tool_input.get("case_summary") or tool_input.get("summary") or str(tool_input)
        print("escalating to manager=====>", case_summary)
        result = run_manager_agent(case_summary, conversation=conversation)

    elif tool_name in ["escalate_to_risk", "run_risk_agent"]:
        customer_profile = tool_input.get("customer_profile") or tool_input.get("case_summary") or str(tool_input)
        print("escalating to risk=====>", customer_profile)
        result = run_risk_agent(customer_profile, conversation=conversation)

    else:
        result = {"error": f"Unknown tool: {tool_name}"}

    if conversation:
        AgentLog.objects.create(
            conversation=conversation,
            event_type="tool_result",
            message=f"Result from {tool_name}: {result}",
        )
        publish(conversation.id, {
            "type": "tool_result",
            "message": f"{tool_name} returned: {result}",
        })

    return result


def run_support_agent(user_message: str, conversation=None, conversation_id=None, model: str = "gemini-3.5-flash-lite") -> str:
    """
    Executes the Gemini AI Support Agent loop with user/order context and multi-turn tool calling.
    - Lesson 50: run_support_agent core execution
    - Lesson 52: Providing User and Order Context To Agent
    - Lesson 53: The Agent Loop with tool calling and history
    """
    if conversation_id and not conversation:
        conversation = Conversation.objects.filter(id=conversation_id).first()

    client = genai.Client(api_key=config("GEMINI_API_KEY"))

    # Lesson 52: Providing User and Order Context To Agent
    context_instruction = ""
    if conversation:
        order = conversation.order
        user = conversation.user
        customer_name = user.first_name or user.username
        context_instruction = f"""
Current Customer and Order Context:
- Customer Name: {customer_name}
- Customer User ID: {user.id}
- Currently Selected Order ID: {order.id}
- Product: {order.product_name}
- Amount: ₹{order.amount}
- Order Status: {order.status}

When the customer refers to "my order", "this order", or asks questions like "where is it?", they are referring to Order #{order.id}. Use the tools with this order ID.
"""

    system_instruction = SUPPORT_SYSTEM_PROMPT.strip()
    if context_instruction:
        system_instruction = f"{system_instruction}\n\n{context_instruction.strip()}"

    # Lesson 53: Loading Previous Conversation Messages into Gemini History
    history = []
    if conversation:
        # Load past messages (exclude the latest user message which will be passed in send_message)
        past_messages = list(conversation.messages.all().order_by("created_at"))
        # If the latest user message is already stored in DB, don't duplicate it in history
        if past_messages and past_messages[-1].content == user_message and past_messages[-1].role == "user":
            past_messages = past_messages[:-1]

        for msg in past_messages:
            history.append(
                types.Content(
                    role="user" if msg.role == "user" else "model",
                    parts=[types.Part.from_text(text=msg.content)],
                )
            )

    chat = client.chats.create(
        model=model,
        history=history,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=TOOL_SCHEMAS,
            temperature=0.2,
        ),
    )

    if conversation:
        AgentLog.objects.create(
            conversation=conversation,
            event_type="support",
            message=f"Customer said: {user_message}",
        )
        publish(conversation.id, {
            "type": "support",
            "message": user_message,
        })

    response = chat.send_message(user_message)

    # Multi-turn tool execution loop (Lesson 53)
    max_turns = 5
    turn_count = 0

    while response.function_calls and turn_count < max_turns:
        turn_count += 1
        tool_results = []
        for call in response.function_calls:
            result = execute_tool(call.name, call.args, conversation=conversation)
            tool_results.append(
                types.Part.from_function_response(
                    name=call.name,
                    response={"result": result},
                )
            )
        response = chat.send_message(tool_results)

    final_reply = response.text or "I have processed your request."

    if conversation:
        AgentLog.objects.create(
            conversation=conversation,
            event_type="final",
            message=final_reply,
        )
        publish(conversation.id, {
            "type": "final",
            "message": final_reply,
        })

    return final_reply
