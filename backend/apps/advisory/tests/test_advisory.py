"""
apps/advisory/tests/test_advisory.py
Full test coverage: rule engine, chat flow, articles, tips, profile.
"""

import pytest
from django.urls import reverse
from rest_framework import status
from unittest.mock import patch, MagicMock


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def category(db):
    from apps.advisory.models import AdvisoryCategory
    return AdvisoryCategory.objects.create(name="Pest Control", slug="pest-control", icon="🐛")


@pytest.fixture
def article(category, db):
    from apps.advisory.models import KnowledgeArticle
    return KnowledgeArticle.objects.create(
        category=category,
        title="Fall Armyworm Control",
        slug="fall-armyworm-control",
        summary="How to manage fall armyworm in maize.",
        content="Fall armyworm is a major pest of maize in Zimbabwe. Early identification is key...",
        audience="FARMER",
        tags=["maize", "pest", "armyworm"],
        is_published=True,
    )


@pytest.fixture
def tip(category, db):
    from apps.advisory.models import AdvisoryTip
    return AdvisoryTip.objects.create(
        category=category,
        title="Check leaves for pests daily",
        content="Inspect maize leaves every morning for signs of pest damage.",
        emoji="🐛",
        audience="FARMER",
        priority=1,
    )


@pytest.fixture
def rule(category, db):
    from apps.advisory.models import RuleEngineRule
    return RuleEngineRule.objects.create(
        trigger_keywords=["armyworm", "maize pest", "fall armyworm"],
        question_pattern="What is fall armyworm?",
        answer="Fall armyworm (Spodoptera frugiperda) is an invasive pest that attacks maize crops. Apply recommended pesticides at the early whorl stage for best results.",
        category=category,
        audience="ALL",
        priority=1,
        confidence=0.95,
    )


# ─── Rule Engine ──────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestRuleEngine:

    def test_rule_matches_keyword(self, rule):
        from apps.advisory.engine import RuleEngine
        result = RuleEngine.match("How do I deal with armyworm?", "FARMER")
        assert result is not None
        assert result.source == "rule"
        assert result.confidence == 0.95
        assert "armyworm" in result.content.lower() or "fall armyworm" in result.content.lower()

    def test_rule_no_match_returns_none(self, rule):
        from apps.advisory.engine import RuleEngine
        result = RuleEngine.match("What is the weather today?", "FARMER")
        assert result is None

    def test_rule_audience_filter(self, rule, db):
        from apps.advisory.models import RuleEngineRule
        farmer_only_rule = RuleEngineRule.objects.create(
            trigger_keywords=["fertilizer subsidy"],
            question_pattern="Fertilizer subsidy for farmers",
            answer="Farmers can access subsidized fertilizer through Agritex.",
            audience="FARMER",
            priority=2,
            confidence=0.9,
        )
        # Customer asks — should NOT match farmer-only rule
        result = RuleEngine.match("Tell me about the fertilizer subsidy", "CUSTOMER")
        assert result is None

        # Farmer asks — should match
        result = RuleEngine.match("Tell me about the fertilizer subsidy", "FARMER")
        assert result is not None

    def test_semantic_search_finds_relevant_article(self, article):
        from apps.advisory.engine import RuleEngine
        results = RuleEngine.semantic_search("armyworm maize control", limit=3)
        assert len(results) >= 1
        assert any("armyworm" in r.title.lower() or "armyworm" in r.content.lower() for r in results)


# ─── Chat ─────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestChat:

    def test_ask_creates_session_and_messages(self, farmer_client, rule):
        resp = farmer_client.post(reverse("advisory-ask"), {
            "question": "How do I control armyworm in my maize crop?",
        }, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        data = resp.data["data"]
        assert "session_id" in data
        assert "message" in data
        assert data["message"]["role"] == "assistant"
        assert len(data["message"]["content"]) > 10

    def test_ask_with_existing_session(self, farmer_client, farmer_user, rule, db):
        from apps.advisory.models import ChatSession
        session = ChatSession.objects.create(user=farmer_user, title="Test Session")

        resp = farmer_client.post(reverse("advisory-ask"), {
            "question":  "What pesticide kills armyworm?",
            "session_id": str(session.id),
        }, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        assert resp.data["data"]["session_id"] == str(session.id)

    def test_ask_returns_rule_engine_response(self, farmer_client, rule):
        resp = farmer_client.post(reverse("advisory-ask"), {
            "question": "armyworm is destroying my maize, help!",
        }, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        msg = resp.data["data"]["message"]
        assert msg["source"] == "rule"
        assert msg["confidence"] >= 0.9

    def test_ask_falls_back_when_no_rule(self, farmer_client):
        """When no rule matches and AI is disabled, should return a fallback."""
        resp = farmer_client.post(reverse("advisory-ask"), {
            "question": "completely random topic xyz123",
        }, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        msg = resp.data["data"]["message"]
        assert msg["source"] in ("rule", "search", "fallback", "ai")
        assert len(msg["content"]) > 0

    def test_list_sessions(self, farmer_client, farmer_user, db):
        from apps.advisory.models import ChatSession
        ChatSession.objects.create(user=farmer_user, title="Session A")
        ChatSession.objects.create(user=farmer_user, title="Session B")
        resp = farmer_client.get(reverse("advisory-chat-list"))
        assert resp.status_code == status.HTTP_200_OK
        assert len(resp.data["data"]) == 2

    def test_get_session_messages(self, farmer_client, farmer_user, db):
        from apps.advisory.models import ChatSession, ChatMessage
        session = ChatSession.objects.create(user=farmer_user, title="Detail Session")
        ChatMessage.objects.create(session=session, role="user", content="Hello")
        ChatMessage.objects.create(session=session, role="assistant", content="How can I help?")

        resp = farmer_client.get(reverse("advisory-chat-detail", kwargs={"session_id": session.id}))
        assert resp.status_code == status.HTTP_200_OK
        assert len(resp.data["data"]["messages"]) == 2

    def test_delete_session(self, farmer_client, farmer_user, db):
        from apps.advisory.models import ChatSession
        session = ChatSession.objects.create(user=farmer_user, title="Delete Me")
        resp    = farmer_client.delete(reverse("advisory-chat-detail", kwargs={"session_id": session.id}))
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        session.refresh_from_db()
        assert session.is_active is False

    def test_cannot_access_other_users_session(self, customer_client, farmer_user, db):
        from apps.advisory.models import ChatSession
        session = ChatSession.objects.create(user=farmer_user, title="Private Session")
        resp    = customer_client.get(reverse("advisory-chat-detail", kwargs={"session_id": session.id}))
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_message_cap_enforced(self, farmer_client, farmer_user, db):
        from apps.advisory.models import ChatSession, ChatMessage
        from apps.advisory.services import MAX_MESSAGES_PER_SESSION

        session = ChatSession.objects.create(user=farmer_user, title="Full Session")
        for i in range(MAX_MESSAGES_PER_SESSION):
            ChatMessage.objects.create(session=session, role="user", content=f"Msg {i}")

        resp = farmer_client.post(reverse("advisory-ask"), {
            "question":  "One more question",
            "session_id": str(session.id),
        }, format="json")
        assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# ─── Articles ─────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestArticles:

    def test_list_articles(self, farmer_client, article):
        resp = farmer_client.get(reverse("advisory-articles"))
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["count"] >= 1

    def test_article_audience_filtering(self, farmer_client, customer_client, db):
        from apps.advisory.models import KnowledgeArticle, AdvisoryCategory
        cat = AdvisoryCategory.objects.create(name="Finance", slug="finance", icon="💰")
        customer_article = KnowledgeArticle.objects.create(
            title="How to buy on Proagromark",
            slug="how-to-buy",
            content="Step 1...",
            audience="CUSTOMER",
            is_published=True,
            category=cat,
        )
        # Farmer should NOT see CUSTOMER articles
        resp = farmer_client.get(reverse("advisory-articles"))
        ids  = [a["slug"] for a in resp.data["results"]]
        assert "how-to-buy" not in ids

        # Customer SHOULD see CUSTOMER articles
        resp2 = customer_client.get(reverse("advisory-articles"))
        ids2  = [a["slug"] for a in resp2.data["results"]]
        assert "how-to-buy" in ids2

    def test_get_article_detail(self, farmer_client, article):
        with patch("apps.advisory.tasks.increment_article_view.delay"):
            resp = farmer_client.get(
                reverse("advisory-article-detail", kwargs={"slug": article.slug})
            )
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["title"] == article.title

    def test_search_articles(self, farmer_client, article):
        resp = farmer_client.get(reverse("advisory-articles") + "?search=armyworm")
        assert resp.status_code == status.HTTP_200_OK
        assert any("armyworm" in a["title"].lower() for a in resp.data["results"])

    def test_mark_helpful(self, farmer_client, article):
        resp = farmer_client.post(reverse("advisory-article-helpful"), {
            "article_id": str(article.id),
            "helpful":    True,
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        article.refresh_from_db()
        assert article.helpful_count == 1


# ─── Tips ─────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestTips:

    def test_list_tips_for_farmer(self, farmer_client, tip):
        resp = farmer_client.get(reverse("advisory-tips"))
        assert resp.status_code == status.HTTP_200_OK
        assert any(t["title"] == tip.title for t in resp.data["data"])

    def test_tip_audience_filtering(self, customer_client, db):
        from apps.advisory.models import AdvisoryTip, AdvisoryCategory
        cat = AdvisoryCategory.objects.create(name="Tips Cat", slug="tips-cat", icon="💡")
        farmer_tip = AdvisoryTip.objects.create(
            title="Farmer-only tip", content="...",
            audience="FARMER", category=cat, priority=1,
        )
        resp = customer_client.get(reverse("advisory-tips"))
        titles = [t["title"] for t in resp.data["data"]]
        assert "Farmer-only tip" not in titles


# ─── User Advisory Profile ────────────────────────────────────────────────────

@pytest.mark.django_db
class TestAdvisoryProfile:

    def test_get_or_create_profile(self, farmer_client):
        resp = farmer_client.get(reverse("advisory-profile"))
        assert resp.status_code == status.HTTP_200_OK
        assert "crop_types" in resp.data["data"]

    def test_update_profile(self, farmer_client):
        resp = farmer_client.patch(reverse("advisory-profile"), {
            "crop_types":   ["maize", "tobacco"],
            "farm_province": "Mashonaland East",
            "experience_years": 5,
        }, format="json")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["data"]["crop_types"] == ["maize", "tobacco"]
        assert resp.data["data"]["farm_province"] == "Mashonaland East"
