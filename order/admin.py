from django.contrib import admin
from .models import Product, Order, RefundRequest


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "category", "price", "in_stock")
    list_filter = ("category", "in_stock")
    search_fields = ("name", "category")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "product_name",
        "amount",
        "status",
        "carrier",
        "tracking_number",
        "created_at",
    )
    list_filter = ("status", "carrier", "created_at")
    search_fields = ("id", "product_name", "user__username", "tracking_number")


@admin.register(RefundRequest)
class RefundRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "order", "user", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("order__id", "user__username", "reason")
