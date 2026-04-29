"""
apps/advisory/views.py
All advisory API views. Thin — delegate to services.
"""

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from drf_spectacular.utils import extend_schema

from apps.core.responses import success_response, created_response, no_content_response
from apps.core.pagination import StandardResultsPagination
from .serializers import (
    AdvisoryCategorySerializer,
    KnowledgeArticleListSerializer,
    KnowledgeArticleDetailSerializer,
    AdvisoryTipSerializer,
    ChatSessionSerializer,
    ChatSessionListSerializer,
    AskQuestionSerializer,
    MarkHelpfulSerializer,
    UserAdvisoryProfileSerializer,
)
from .services import ChatService, ArticleService, TipService, UserProfileService
from .models import AdvisoryCategory


# ─── Categories ───────────────────────────────────────────────────────────────

class AdvisoryCategoryListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(tags=["Advisory"])
    def get(self, request):
        cats = AdvisoryCategory.objects.filter(is_active=True).order_by("display_order")
        return success_response(data=AdvisoryCategorySerializer(cats, many=True).data)


# ─── Tips ─────────────────────────────────────────────────────────────────────

class AdvisoryTipsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Advisory"])
    def get(self, request):
        limit = min(int(request.query_params.get("limit", 10)), 30)
        tips  = TipService.list_tips(request.user, limit=limit)
        return success_response(data=AdvisoryTipSerializer(tips, many=True).data)


# ─── Knowledge Articles ───────────────────────────────────────────────────────

class ArticleListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Advisory"])
    def get(self, request):
        qs        = ArticleService.list_articles(
            user=request.user,
            category_slug=request.query_params.get("category"),
            search=request.query_params.get("search"),
        )
        paginator = StandardResultsPagination()
        page      = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(
            KnowledgeArticleListSerializer(page, many=True).data
        )


class ArticleDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Advisory"])
    def get(self, request, slug):
        article = ArticleService.get_article(slug, request.user)
        return success_response(data=KnowledgeArticleDetailSerializer(article).data)


class ArticleMarkHelpfulView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=MarkHelpfulSerializer, tags=["Advisory"])
    def post(self, request):
        ser = MarkHelpfulSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ArticleService.mark_helpful(
            str(ser.validated_data["article_id"]),
            ser.validated_data["helpful"],
        )
        return success_response(message="Thank you for your feedback.")


# ─── Chat ─────────────────────────────────────────────────────────────────────

class ChatSessionListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Advisory - Chat"])
    def get(self, request):
        sessions = ChatService.list_sessions(request.user)
        return success_response(data=ChatSessionListSerializer(sessions, many=True).data)


class ChatSessionDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Advisory - Chat"])
    def get(self, request, session_id):
        session = ChatService.get_session(request.user, str(session_id))
        return success_response(data=ChatSessionSerializer(session).data)

    @extend_schema(tags=["Advisory - Chat"])
    def delete(self, request, session_id):
        ChatService.delete_session(request.user, str(session_id))
        return no_content_response()


class AskView(APIView):
    """
    Core chat endpoint. Accepts a question (and optional session_id) and
    returns the advisory assistant's response.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(request=AskQuestionSerializer, tags=["Advisory - Chat"])
    def post(self, request):
        ser = AskQuestionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data

        result = ChatService.ask(
            user=request.user,
            question=d["question"],
            session_id=str(d["session_id"]) if d.get("session_id") else None,
        )
        return created_response(data=result, message="Response generated.")


# ─── User Advisory Profile ────────────────────────────────────────────────────

class UserAdvisoryProfileView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Advisory"])
    def get(self, request):
        profile = UserProfileService.get_or_create(request.user)
        return success_response(data=UserAdvisoryProfileSerializer(profile).data)

    @extend_schema(request=UserAdvisoryProfileSerializer, tags=["Advisory"])
    def patch(self, request):
        ser = UserAdvisoryProfileSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        updated = UserProfileService.update(request.user, ser.validated_data)
        return success_response(
            data=UserAdvisoryProfileSerializer(updated).data,
            message="Advisory profile updated.",
        )
