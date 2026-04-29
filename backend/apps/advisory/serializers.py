"""
apps/advisory/serializers.py
"""

from rest_framework import serializers
from .models import (
    AdvisoryCategory, KnowledgeArticle, AdvisoryTip,
    ChatSession, ChatMessage, RuleEngineRule, UserAdvisoryProfile,
)


class AdvisoryCategorySerializer(serializers.ModelSerializer):
    article_count = serializers.SerializerMethodField()
    tip_count     = serializers.SerializerMethodField()

    class Meta:
        model  = AdvisoryCategory
        fields = ["id", "name", "slug", "description", "icon", "display_order", "article_count", "tip_count"]
        read_only_fields = fields

    def get_article_count(self, obj) -> int:
        return obj.articles.filter(is_published=True, is_active=True).count()

    def get_tip_count(self, obj) -> int:
        return obj.tips.filter(is_active=True).count()


class KnowledgeArticleListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_icon = serializers.CharField(source="category.icon", read_only=True)

    class Meta:
        model  = KnowledgeArticle
        fields = [
            "id", "title", "slug", "summary", "audience",
            "tags", "season", "view_count", "helpful_count",
            "category_name", "category_icon",
            "author_name", "published_at",
        ]
        read_only_fields = fields


class KnowledgeArticleDetailSerializer(serializers.ModelSerializer):
    category = AdvisoryCategorySerializer(read_only=True)

    class Meta:
        model  = KnowledgeArticle
        fields = [
            "id", "title", "slug", "summary", "content",
            "audience", "tags", "season",
            "view_count", "helpful_count",
            "category", "author_name", "published_at",
        ]
        read_only_fields = fields


class AdvisoryTipSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_icon = serializers.CharField(source="category.icon", read_only=True)

    class Meta:
        model  = AdvisoryTip
        fields = [
            "id", "title", "content", "emoji",
            "audience", "season", "priority",
            "category_name", "category_icon",
        ]
        read_only_fields = fields


class ChatMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model  = ChatMessage
        fields = ["id", "role", "content", "metadata", "created_at"]
        read_only_fields = fields


class ChatSessionSerializer(serializers.ModelSerializer):
    messages     = ChatMessageSerializer(many=True, read_only=True)
    message_count = serializers.IntegerField(read_only=True)

    class Meta:
        model  = ChatSession
        fields = ["id", "title", "context", "message_count", "messages", "created_at", "updated_at"]
        read_only_fields = ["id", "message_count", "messages", "created_at", "updated_at"]


class ChatSessionListSerializer(serializers.ModelSerializer):
    message_count = serializers.IntegerField(read_only=True)
    last_message  = serializers.SerializerMethodField()

    class Meta:
        model  = ChatSession
        fields = ["id", "title", "message_count", "last_message", "updated_at"]
        read_only_fields = fields

    def get_last_message(self, obj) -> str | None:
        last = obj.messages.order_by("-created_at").first()
        return last.content[:100] if last else None


class AskQuestionSerializer(serializers.Serializer):
    question   = serializers.CharField(min_length=3, max_length=2000)
    session_id = serializers.UUIDField(required=False, allow_null=True)


class MarkHelpfulSerializer(serializers.Serializer):
    article_id = serializers.UUIDField()
    helpful    = serializers.BooleanField()


class UserAdvisoryProfileSerializer(serializers.ModelSerializer):
    subscribed_categories = AdvisoryCategorySerializer(many=True, read_only=True)
    subscribed_category_ids = serializers.PrimaryKeyRelatedField(
        many=True, queryset=AdvisoryCategory.objects.all(),
        source="subscribed_categories", write_only=True, required=False,
    )

    class Meta:
        model  = UserAdvisoryProfile
        fields = [
            "id", "crop_types", "livestock", "farm_province",
            "farm_size_ha", "experience_years", "preferred_language",
            "subscribed_categories", "subscribed_category_ids",
        ]
        read_only_fields = ["id", "subscribed_categories"]
