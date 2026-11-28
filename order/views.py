from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import Order, RefundRequest
from support.models import Conversation

# Create your views here.


@login_required
def orders_list(request):
    # Strict privacy: Each logged-in user ONLY sees their own orders
    orders = Order.objects.filter(user=request.user).order_by('-created_at')

    context = {
        'orders': orders,
    }
    return render(request, 'orders_list.html', context)


@login_required
def order_detail(request, order_id):
    # Strict privacy: Customers can only view details of their own order
    order = get_object_or_404(Order, id=order_id, user=request.user)

    refunds = order.refund_requests.all()

    # Load existing chat conversation & messages for this order and user (Lesson 54)
    conversation = Conversation.objects.filter(user=request.user, order=order).first()
    chat_messages = conversation.messages.all().order_by('created_at') if conversation else []

    context = {
        "order": order,
        "refunds": refunds,
        "chat_messages": chat_messages,
    }
    return render(request, 'order_detail.html', context)
