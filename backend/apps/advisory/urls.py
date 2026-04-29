"""apps/advisory/urls.py"""
from django.urls import path
from .views import (
    AdvisoryCategoryListView,
    AdvisoryTipsView,
    ArticleListView,
    ArticleDetailView,
    ArticleMarkHelpfulView,
    ChatSessionListView,
    ChatSessionDetailView,
    AskView,
    UserAdvisoryProfileView,
)

urlpatterns = [
    # Categories
    path("categories/",             AdvisoryCategoryListView.as_view(), name="advisory-categories"),

    # Tips
    path("tips/",                   AdvisoryTipsView.as_view(),         name="advisory-tips"),

    # Articles
    path("articles/",               ArticleListView.as_view(),          name="advisory-articles"),
    path("articles/<slug:slug>/",   ArticleDetailView.as_view(),        name="advisory-article-detail"),
    path("articles/helpful/",       ArticleMarkHelpfulView.as_view(),   name="advisory-article-helpful"),

    # Chat
    path("chat/",                   ChatSessionListView.as_view(),      name="advisory-chat-list"),
    path("chat/ask/",               AskView.as_view(),                  name="advisory-ask"),
    path("chat/<uuid:session_id>/", ChatSessionDetailView.as_view(),    name="advisory-chat-detail"),

    # User profile
    path("profile/",                UserAdvisoryProfileView.as_view(),  name="advisory-profile"),
]
