from django.contrib import admin
from .models import Conversation, Message, AgentLog


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0


class AgentLogInline(admin.TabularInline):
    model = AgentLog
    extra = 0


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "order", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__username", "order__id")
    inlines = [MessageInline, AgentLogInline]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "role", "short_content", "created_at")
    list_filter = ("role", "created_at")
    search_fields = ("content",)

    def short_content(self, obj):
        return obj.content[:50]
    short_content.short_description = "Content"


@admin.register(AgentLog)
class AgentLogAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "event_type", "short_message", "created_at")
    list_filter = ("event_type", "created_at")
    search_fields = ("message",)

    def short_message(self, obj):
        return obj.message[:50]
    short_message.short_description = "Message"
