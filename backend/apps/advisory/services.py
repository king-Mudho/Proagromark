"""
apps/advisory/services.py
All advisory business logic.
"""

import logging
from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import BusinessRuleViolation, ResourceNotFound
from .models import (
    ChatSession, ChatMessage, KnowledgeArticle,
    AdvisoryTip, UserAdvisoryProfile,
)
from .engine import AdvisoryComposer

logger = logging.getLogger("apps.advisory")

MAX_MESSAGES_PER_SESSION = 100
MAX_SESSIONS_PER_USER    = 20


class ChatService:

    @staticmethod
    def get_or_create_session(user, session_id: str = None) -> ChatSession:
        """Get existing session by ID or create a new one."""
        if session_id:
            try:
                return ChatSession.objects.get(id=session_id, user=user, is_active=True)
            except ChatSession.DoesNotExist:
                raise ResourceNotFound("ChatSession", session_id)

        # Auto-create a new session
        # Enforce session cap
        session_count = ChatSession.objects.filter(user=user, is_active=True).count()
        if session_count >= MAX_SESSIONS_PER_USER:
            # Archive the oldest
            oldest = ChatSession.objects.filter(
                user=user, is_active=True
            ).order_by("updated_at").first()
            if oldest:
                oldest.is_active = False
                oldest.save(update_fields=["is_active"])

        return ChatSession.objects.create(user=user, title="Advisory Chat")

    @staticmethod
    @transaction.atomic
    def ask(user, question: str, session_id: str = None) -> dict:
        """
        Process a question through the advisory engine and persist the exchange.
        Returns the assistant response and updated session.
        """
        session = ChatService.get_or_create_session(user, session_id)

        # Enforce message cap
        if session.messages.count() >= MAX_MESSAGES_PER_SESSION:
            raise BusinessRuleViolation(
                "This chat has reached its message limit. Please start a new conversation."
            )

        # Save user message
        ChatMessage.objects.create(
            session=session,
            role=ChatMessage.Role.USER,
            content=question,
        )

        # Build history (last 10 turns = 20 messages)
        history = list(
            session.messages.order_by("-created_at")[:20]
            .values("role", "content")
        )
        history.reverse()

        # Compose response via engine
        response = AdvisoryComposer.compose(
            question=question,
            history=history[:-1],  # exclude the message we just saved
            user=user,
            session_context=session.context,
        )

        # Save assistant message
        assistant_msg = ChatMessage.objects.create(
            session=session,
            role=ChatMessage.Role.ASSISTANT,
            content=response.content,
            metadata={
                "source":      response.source,
                "confidence":  response.confidence,
                "rule_id":     response.rule_id,
                "article_ids": response.article_ids,
            },
        )

        # Update session timestamp
        session.save(update_fields=["updated_at"])

        # Auto-update session title from first question
        if session.message_count <= 2 and session.title == "Advisory Chat":
            title = question[:80].strip()
            session.title = title
            session.save(update_fields=["title"])

        return {
            "session_id": str(session.id),
            "session_title": session.title,
            "message": {
                "id":         str(assistant_msg.id),
                "role":       "assistant",
                "content":    response.content,
                "source":     response.source,
                "confidence": response.confidence,
                "article_ids": response.article_ids,
                "created_at": assistant_msg.created_at.isoformat(),
            },
        }

    @staticmethod
    def list_sessions(user):
        return ChatSession.objects.filter(user=user, is_active=True).order_by("-updated_at")

    @staticmethod
    def get_session(user, session_id: str) -> ChatSession:
        try:
            return ChatSession.objects.prefetch_related("messages").get(
                id=session_id, user=user, is_active=True
            )
        except ChatSession.DoesNotExist:
            raise ResourceNotFound("ChatSession", session_id)

    @staticmethod
    def delete_session(user, session_id: str) -> None:
        try:
            session = ChatSession.objects.get(id=session_id, user=user, is_active=True)
        except ChatSession.DoesNotExist:
            raise ResourceNotFound("ChatSession", session_id)
        session.is_active = False
        session.save(update_fields=["is_active"])


class ArticleService:

    @staticmethod
    def list_articles(user, category_slug: str = None, search: str = None):
        from django.db.models import Q

        role = getattr(user, "role", "CUSTOMER") if user and user.is_authenticated else "CUSTOMER"
        audience_filter = Q(audience="ALL") | Q(audience=role)

        qs = KnowledgeArticle.objects.filter(
            audience_filter, is_published=True, is_active=True
        ).select_related("category")

        if category_slug:
            qs = qs.filter(category__slug=category_slug)

        if search:
            qs = qs.filter(
                Q(title__icontains=search) |
                Q(summary__icontains=search) |
                Q(tags__icontains=search)
            )

        return qs.order_by("-published_at")

    @staticmethod
    def get_article(slug: str, user) -> KnowledgeArticle:
        role = getattr(user, "role", "CUSTOMER") if user and user.is_authenticated else "CUSTOMER"
        from django.db.models import Q
        audience_filter = Q(audience="ALL") | Q(audience=role)
        try:
            article = KnowledgeArticle.objects.select_related("category").get(
                slug=slug, is_published=True, is_active=True
            )
        except KnowledgeArticle.DoesNotExist:
            raise ResourceNotFound("Article", slug)

        # Increment view count async
        from .tasks import increment_article_view
        increment_article_view.delay(str(article.id))
        return article

    @staticmethod
    def mark_helpful(article_id: str, helpful: bool) -> None:
        from django.db.models import F
        if helpful:
            KnowledgeArticle.all_objects.filter(id=article_id).update(
                helpful_count=F("helpful_count") + 1
            )


class TipService:

    @staticmethod
    def list_tips(user, limit: int = 10) -> list:
        role = getattr(user, "role", "ALL") if user and user.is_authenticated else "ALL"
        from django.db.models import Q

        audience_filter = Q(audience="ALL") | Q(audience=role)
        return list(
            AdvisoryTip.objects.filter(audience_filter, is_active=True)
            .order_by("priority", "?")[:limit]
        )


class UserProfileService:

    @staticmethod
    def get_or_create(user) -> UserAdvisoryProfile:
        profile, _ = UserAdvisoryProfile.objects.get_or_create(user=user)
        return profile

    @staticmethod
    def update(user, data: dict) -> UserAdvisoryProfile:
        profile = UserProfileService.get_or_create(user)
        category_ids = data.pop("subscribed_categories", None)

        for field, value in data.items():
            setattr(profile, field, value)
        profile.save()

        if category_ids is not None:
            from .models import AdvisoryCategory
            profile.subscribed_categories.set(category_ids)

        return profile
