from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import Order,RefundRequest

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
    # Add refund request logic here later

    refunds = order.refund_requests.all()
    context = {
        "order": order,
        "refunds": refunds,
    }
    return render(request, 'order_detail.html', context)
