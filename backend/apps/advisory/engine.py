"""
apps/advisory/engine.py

Agricultural advisory engine:
  1. RuleEngine    — keyword-matching against DB rules (fast, deterministic)
  2. AIAdvisor     — AI-ready abstraction (Claude API / fallback to rules)
  3. ResponseComposer — assembles the final advisory response

Architecture allows switching AI providers by swapping AIAdvisor._call_ai().
"""

import logging
import re
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger("apps.advisory")


# ─── Response dataclass ───────────────────────────────────────────────────────

@dataclass
class AdvisoryResponse:
    content:        str
    source:         str          # "rule" | "ai" | "fallback" | "search"
    confidence:     float        # 0.0 – 1.0
    rule_id:        Optional[str]  = None
    article_ids:    list[str]      = field(default_factory=list)
    follow_up_tips: list[str]      = field(default_factory=list)


# ─── Rule Engine ──────────────────────────────────────────────────────────────

class RuleEngine:
    """
    Matches user input against keyword rules stored in RuleEngineRule.
    Returns the highest-priority matching rule or None.
    """

    @staticmethod
    def match(text: str, user_role: str = "ALL") -> Optional[AdvisoryResponse]:
        from .models import RuleEngineRule

        rules = RuleEngineRule.objects.filter(is_active=True).order_by("priority")

        for rule in rules:
            if rule.matches(text, user_role):
                # Increment match count async (fire-and-forget)
                RuleEngineRule.all_objects.filter(pk=rule.pk).update(
                    match_count=__import__("django.db.models", fromlist=["F"]).F("match_count") + 1
                )
                return AdvisoryResponse(
                    content=rule.answer,
                    source="rule",
                    confidence=rule.confidence,
                    rule_id=str(rule.id),
                    article_ids=[str(rule.related_article_id)] if rule.related_article_id else [],
                )
        return None

    @staticmethod
    def semantic_search(text: str, limit: int = 3) -> list:
        """
        Full-text search of knowledge articles using pg_trgm trigram similarity.
        Falls back to icontains if trigram not available.
        """
        from .models import KnowledgeArticle
        from django.db.models import Q

        words = [w for w in re.split(r"\W+", text.lower()) if len(w) > 3]
        if not words:
            return []

        query = Q()
        for word in words[:5]:
            query |= (
                Q(title__icontains=word) |
                Q(content__icontains=word) |
                Q(tags__icontains=word)
            )

        return list(
            KnowledgeArticle.objects.filter(query, is_published=True, is_active=True)
            .order_by("-helpful_count", "-view_count")[:limit]
        )


# ─── AI Advisor ───────────────────────────────────────────────────────────────

class AIAdvisor:
    """
    AI-powered advisory using Claude API.
    Falls back gracefully if the API is unavailable or rate-limited.

    To enable: set ADVISORY_AI_ENABLED=True and ANTHROPIC_API_KEY in settings.
    """

    SYSTEM_PROMPT = """You are an expert agricultural advisor for Zimbabwe farmers and customers.
You provide practical, actionable advice about:
- Crop production (maize, tobacco, soya beans, tomatoes, leafy greens, etc.)
- Pest and disease management for Zimbabwean conditions
- Irrigation and soil management
- Market prices and buyer-seller relationships
- Post-harvest handling and storage
- Livestock and small animal husbandry

Keep answers concise, practical, and adapted to Zimbabwe's climate zones and agricultural conditions.
Always suggest consulting a local agronomist for serious crop issues.
Respond in the same language the user writes in (English or Shona).
"""

    @classmethod
    def ask(
        cls,
        question: str,
        history: list[dict],
        user_context: dict,
        article_context: str = "",
    ) -> AdvisoryResponse:
        """
        Send a question to Claude with conversation history and context.
        Falls back to rule engine / search if AI is unavailable.
        """
        from django.conf import settings

        ai_enabled = getattr(settings, "ADVISORY_AI_ENABLED", False)
        api_key    = getattr(settings, "ANTHROPIC_API_KEY", "")

        if not ai_enabled or not api_key:
            logger.info("AI advisory disabled — falling back to rule engine.")
            return cls._fallback_response(question)

        try:
            return cls._call_claude(question, history, user_context, article_context, api_key)
        except Exception as e:
            logger.error("AI advisory failed: %s", e)
            return cls._fallback_response(question)

    @classmethod
    def _call_claude(
        cls,
        question: str,
        history: list[dict],
        user_context: dict,
        article_context: str,
        api_key: str,
    ) -> AdvisoryResponse:
        import anthropic

        client = anthropic.Anthropic(api_key=api_key)

        # Build system prompt with user context
        context_block = ""
        if user_context:
            parts = []
            if user_context.get("crop_types"):
                parts.append(f"Crops: {', '.join(user_context['crop_types'])}")
            if user_context.get("farm_province"):
                parts.append(f"Province: {user_context['farm_province']}")
            if user_context.get("role"):
                parts.append(f"User type: {user_context['role']}")
            if parts:
                context_block = "\n\nUser context:\n" + "\n".join(parts)

        article_block = ""
        if article_context:
            article_block = f"\n\nRelevant knowledge base:\n{article_context}"

        system = cls.SYSTEM_PROMPT + context_block + article_block

        # Convert history to Anthropic format
        messages = []
        for msg in history[-10:]:   # last 10 turns
            messages.append({"role": msg["role"], "content": msg["content"]})
        messages.append({"role": "user", "content": question})

        response = client.messages.create(
            model="claude-opus-4-5",
            max_tokens=1024,
            system=system,
            messages=messages,
        )

        content = response.content[0].text if response.content else "I couldn't process your question. Please try again."

        return AdvisoryResponse(
            content=content,
            source="ai",
            confidence=0.85,
        )

    @classmethod
    def _fallback_response(cls, question: str) -> AdvisoryResponse:
        """Returns a helpful fallback when AI is unavailable."""
        articles = RuleEngine.semantic_search(question, limit=2)
        if articles:
            summaries = "\n\n".join(
                f"**{a.title}**\n{a.summary or a.content[:300]}…" for a in articles
            )
            return AdvisoryResponse(
                content=(
                    f"Here's what I found in our knowledge base:\n\n{summaries}\n\n"
                    "For more detailed advice, please consult a local agronomist."
                ),
                source="search",
                confidence=0.65,
                article_ids=[str(a.id) for a in articles],
            )

        return AdvisoryResponse(
            content=(
                "I'm not able to answer that specific question right now. "
                "Please browse our Tips section for helpful agricultural guidance, "
                "or contact your local agricultural extension officer for personalized advice."
            ),
            source="fallback",
            confidence=0.0,
        )


# ─── Response Composer ────────────────────────────────────────────────────────

class AdvisoryComposer:
    """
    Orchestrates the full advisory pipeline:
      1. Check rule engine (fast, deterministic)
      2. Gather article context
      3. Call AI with context
      4. Return composed response
    """

    @staticmethod
    def compose(
        question: str,
        history: list[dict],
        user,
        session_context: dict = None,
    ) -> AdvisoryResponse:
        user_role = getattr(user, "role", "ALL")

        # Step 1: Rule engine
        rule_match = RuleEngine.match(question, user_role)
        if rule_match and rule_match.confidence >= 0.85:
            return rule_match

        # Step 2: Gather article context for AI
        articles = RuleEngine.semantic_search(question, limit=3)
        article_context = "\n\n".join(
            f"Article: {a.title}\n{a.content[:600]}" for a in articles
        )

        # Step 3: Build user context
        user_context = {"role": user_role}
        try:
            profile = user.advisory_profile
            user_context.update({
                "crop_types":    profile.crop_types,
                "farm_province": profile.farm_province,
                "experience":    profile.experience_years,
            })
        except Exception:
            pass

        if session_context:
            user_context.update(session_context)

        # Step 4: AI or fallback
        ai_response = AIAdvisor.ask(
            question=question,
            history=history,
            user_context=user_context,
            article_context=article_context,
        )

        # Attach article IDs if found
        if articles and not ai_response.article_ids:
            ai_response.article_ids = [str(a.id) for a in articles]

        return ai_response
