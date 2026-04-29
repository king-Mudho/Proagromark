"""apps/advisory/admin.py"""
from django.contrib import admin
from .models import (
    AdvisoryCategory,
    KnowledgeArticle,
    AdvisoryTip,
    ChatSession,
    RuleEngineRule,
    UserAdvisoryProfile,
)


@admin.register(AdvisoryCategory)
class AdvisoryCategoryAdmin(admin.ModelAdmin):
    list_display        = ("name", "icon", "display_order", "is_active")
    list_editable       = ("display_order", "is_active")
    prepopulated_fields = {"slug": ("name",)}
    search_fields       = ("name",)


@admin.register(KnowledgeArticle)
class KnowledgeArticleAdmin(admin.ModelAdmin):
    list_display        = ("title", "category", "audience", "is_published", "view_count", "helpful_count")
    list_filter         = ("audience", "is_published", "category")
    search_fields       = ("title", "content", "tags")
    prepopulated_fields = {"slug": ("title",)}
    list_editable       = ("is_published",)
    readonly_fields     = ("view_count", "helpful_count", "id", "created_at")
    fieldsets = (
        ("Content",    {"fields": ("category", "title", "slug", "summary", "content")}),
        ("Targeting",  {"fields": ("audience", "season", "tags")}),
        ("Publishing", {"fields": ("is_published", "published_at", "author_name")}),
        ("Stats",      {"fields": ("view_count", "helpful_count")}),
    )


@admin.register(AdvisoryTip)
class AdvisoryTipAdmin(admin.ModelAdmin):
    list_display  = ("title", "emoji", "category", "audience", "season", "priority", "is_active")
    list_filter   = ("audience", "season", "is_active")
    list_editable = ("priority", "is_active")
    search_fields = ("title", "content")


@admin.register(RuleEngineRule)
class RuleEngineRuleAdmin(admin.ModelAdmin):
    list_display  = ("question_pattern", "category", "audience", "priority", "confidence", "match_count", "is_active")
    list_filter   = ("audience", "is_active")
    list_editable = ("priority", "is_active")
    search_fields = ("question_pattern", "trigger_keywords", "answer")
    readonly_fields = ("match_count",)


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display  = ("title", "user", "message_count", "is_active", "updated_at")
    list_filter   = ("is_active",)
    search_fields = ("user__email", "title")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(UserAdvisoryProfile)
class UserAdvisoryProfileAdmin(admin.ModelAdmin):
    list_display  = ("user", "farm_province", "experience_years")
    search_fields = ("user__email", "farm_province")
