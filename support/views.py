import json
from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required

from order.models import Order
from .models import Conversation, Message
from .agent import run_support_agent
from .langchain_agents import run_support_agent_langchain
from .event_queue import subscribe, unsubscribe, publish


@login_required
def chat(request, order_id):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            user_message = data.get("message", "").strip()

            print("user message===>", user_message)

            if not user_message:
                return JsonResponse({"error": "Message cannot be empty."}, status=400)

            # Get order (scoped to user for security)
            order = get_object_or_404(Order, id=order_id, user=request.user)

            # Get or create conversation for this order and user
            conversation, _ = Conversation.objects.get_or_create(
                user=request.user,
                order=order,
            )

            # Save customer's message
            Message.objects.create(
                conversation=conversation,
                role="user",
                content=user_message,
            )

            # Lesson 94: Stream user message to live dashboard
            publish(conversation.id, {
                "type": "user",
                "message": user_message,
            })

            # Run the AI Agent (LangChain Multi-Agent system with fallback to Gemini native)
            try:
                ai_reply = run_support_agent_langchain(user_message, conversation_id=conversation.id)
            except Exception as e:
                print("Fallback to native runner:", e)
                ai_reply = run_support_agent(user_message, conversation=conversation)

            # Save agent's reply
            Message.objects.create(
                conversation=conversation,
                role="agent",
                content=ai_reply,
            )

            # Signal dashboard stream that agent turn is finished (Lesson 93: hides spinner)
            publish(conversation.id, {
                "type": "done",
            })

            return JsonResponse({
                "status": "success",
                "reply": ai_reply,
            })

        except Exception as e:
            print("Error in support chat view:", str(e))
            return JsonResponse({"error": str(e)}, status=500)

    return JsonResponse({"error": "Invalid request method."}, status=400)


def dashboard(request):
    conversations = Conversation.objects.all().order_by("-created_at")
    print("conversations===>", conversations)
    context = {
        "conversations": conversations,
    }
    return render(request, "support/dashboard.html", context)


def conversation_detail(request, conversation_id):
    conversation = get_object_or_404(Conversation, id=conversation_id)
    messages = conversation.messages.all().order_by("created_at")
    logs = conversation.agentlogs.all().order_by("created_at")
    context = {
        "conversation": conversation,
        "messages": messages,
        "logs": logs,
        "agentlogs": logs,
    }
    return render(request, "support/conversation_detail.html", context)


def conversation_stream(request, conversation_id):
    def event_stream(conversation_id):
        q = subscribe(conversation_id)

        try:
            while True:
                event = q.get()  # wait for the next event

                yield f"data: {json.dumps(event)}\n\n"
        finally:
            unsubscribe(conversation_id, q)

    response = StreamingHttpResponse(event_stream(conversation_id), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response



