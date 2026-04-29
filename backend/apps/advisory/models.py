"""
apps/advisory/models.py

Agricultural advisory system:
  - AdvisoryCategory   — topic grouping (Pest Control, Irrigation, Market Prices, …)
  - KnowledgeArticle   — rich-text knowledge base entries written by agronomists
  - AdvisoryTip        — short actionable tips (seasonal, role-targeted)
  - ChatSession        — one advisory chat per user per period
  - ChatMessage        — individual turn in a chat (user or assistant)
  - RuleEngineRule     — DB-driven keyword → answer rules for the rule engine
  - UserAdvisoryProfile — tracks topic preferences, crop types, location context
"""

import uuid
from django.db import models
from django.conf import settings
from apps.core.models import BaseModel, ActiveManager


# ─── Advisory Category ───────────────────────────────────────────────────────

class AdvisoryCategory(BaseModel):
    name          = models.CharField(max_length=100, unique=True)
    slug          = models.SlugField(max_length=120, unique=True, blank=True)
    description   = models.TextField(blank=True, default="")
    icon          = models.CharField(max_length=10, default="🌱")   # emoji
    display_order = models.PositiveSmallIntegerField(default=0)
    is_active     = models.BooleanField(default=True, db_index=True)

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "advisory_category"
        ordering = ["display_order", "name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


# ─── Knowledge Article ────────────────────────────────────────────────────────

class KnowledgeArticle(BaseModel):
    """
    Long-form agricultural knowledge articles authored by agronomists or admins.
    Used by the rule engine and AI assistant as context.
    """

    class Audience(models.TextChoices):
        ALL      = "ALL",      "All Users"
        FARMER   = "FARMER",   "Farmers Only"
        CUSTOMER = "CUSTOMER", "Customers Only"

    category       = models.ForeignKey(
        AdvisoryCategory, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="articles",
    )
    title          = models.CharField(max_length=300)
    slug           = models.SlugField(max_length=320, unique=True, blank=True)
    summary        = models.TextField(max_length=500, blank=True, default="")
    content        = models.TextField()
    audience       = models.CharField(
        max_length=20, choices=Audience.choices, default=Audience.ALL, db_index=True
    )
    tags           = models.JSONField(default=list)          # ["maize", "irrigation", "dry season"]
    season         = models.CharField(max_length=50, blank=True, default="")  # "rainy", "dry", "all"
    view_count     = models.PositiveIntegerField(default=0)
    helpful_count  = models.PositiveIntegerField(default=0)
    is_published   = models.BooleanField(default=False, db_index=True)
    published_at   = models.DateTimeField(null=True, blank=True)
    author_name    = models.CharField(max_length=100, blank=True, default="Proagromark Team")

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "advisory_article"
        ordering = ["-published_at", "-created_at"]
        indexes  = [
            models.Index(fields=["is_published", "audience"]),
            models.Index(fields=["category", "is_published"]),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify
            self.slug = slugify(self.title)[:320]
        super().save(*args, **kwargs)


# ─── Advisory Tip ─────────────────────────────────────────────────────────────

class AdvisoryTip(BaseModel):
    """
    Short actionable tips shown on the Tips dashboard.
    Targeted by role, season, and category.
    """

    category     = models.ForeignKey(
        AdvisoryCategory, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="tips",
    )
    title        = models.CharField(max_length=200)
    content      = models.TextField()
    emoji        = models.CharField(max_length=5, default="💡")
    audience     = models.CharField(
        max_length=20,
        choices=[("ALL", "All"), ("FARMER", "Farmers"), ("CUSTOMER", "Customers"), ("DRIVER", "Drivers")],
        default="ALL", db_index=True,
    )
    season       = models.CharField(max_length=50, blank=True, default="all")
    priority     = models.PositiveSmallIntegerField(default=5)   # 1=high, 10=low
    is_active    = models.BooleanField(default=True, db_index=True)

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "advisory_tip"
        ordering = ["priority", "-created_at"]

    def __str__(self):
        return self.title


# ─── Chat Session ─────────────────────────────────────────────────────────────

class ChatSession(BaseModel):
    """One advisory chat conversation per user. A user may have many sessions."""

    user      = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="advisory_sessions",
    )
    title     = models.CharField(max_length=200, blank=True, default="Advisory Chat")
    is_active = models.BooleanField(default=True, db_index=True)
    context   = models.JSONField(default=dict)   # {crop_type, location, season, ...}

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "advisory_chat_session"
        ordering = ["-updated_at"]

    def __str__(self):
        return f"Session({self.user.full_name}) — {self.title}"

    @property
    def message_count(self) -> int:
        return self.messages.count()


# ─── Chat Message ─────────────────────────────────────────────────────────────

class ChatMessage(models.Model):
    """Individual turn in an advisory chat session."""

    class Role(models.TextChoices):
        USER      = "user",      "User"
        ASSISTANT = "assistant", "Assistant"
        SYSTEM    = "system",    "System"

    id         = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session    = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name="messages")
    role       = models.CharField(max_length=20, choices=Role.choices, default=Role.USER, db_index=True)
    content    = models.TextField()
    metadata   = models.JSONField(default=dict)   # {rule_id, article_ids, confidence, ...}
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "advisory_chat_message"
        ordering = ["created_at"]

    def __str__(self):
        return f"[{self.role}] {self.content[:60]}…"


# ─── Rule Engine Rule ─────────────────────────────────────────────────────────

class RuleEngineRule(BaseModel):
    """
    Keyword-matching rule for the advisory engine.
    When user input contains any trigger keyword, the engine returns the answer.
    Ordered by priority — highest priority rule wins.
    Supports fallback to AI when no rule matches.
    """

    trigger_keywords = models.JSONField(
        default=list,
        help_text="List of keywords/phrases that activate this rule (case-insensitive match).",
    )
    question_pattern = models.CharField(
        max_length=500, blank=True, default="",
        help_text="Human-readable description of what triggers this rule.",
    )
    answer          = models.TextField(help_text="The response returned when rule is triggered.")
    category        = models.ForeignKey(
        AdvisoryCategory, on_delete=models.SET_NULL, null=True, blank=True
    )
    audience        = models.CharField(
        max_length=20,
        choices=[("ALL", "All"), ("FARMER", "Farmers"), ("CUSTOMER", "Customers")],
        default="ALL", db_index=True,
    )
    priority        = models.PositiveSmallIntegerField(
        default=5, help_text="1=highest priority, 10=lowest."
    )
    confidence      = models.FloatField(
        default=0.9, help_text="Confidence score returned with this answer (0.0–1.0)."
    )
    related_article = models.ForeignKey(
        KnowledgeArticle, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="rules",
    )
    match_count     = models.PositiveIntegerField(default=0)
    is_active       = models.BooleanField(default=True, db_index=True)

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "advisory_rule"
        ordering = ["priority", "-match_count"]

    def __str__(self):
        return f"Rule[{self.priority}]: {self.question_pattern or str(self.trigger_keywords)[:60]}"

    def matches(self, text: str, user_role: str = "ALL") -> bool:
        """Check if this rule applies to the given text and user role."""
        if self.audience not in ("ALL", user_role):
            return False
        text_lower = text.lower()
        return any(kw.lower() in text_lower for kw in self.trigger_keywords)


# ─── User Advisory Profile ────────────────────────────────────────────────────

class UserAdvisoryProfile(BaseModel):
    """Stores agricultural context for personalizing advisory responses."""

    user          = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="advisory_profile",
    )
    crop_types    = models.JSONField(default=list)    # ["maize", "tomatoes", "tobacco"]
    livestock     = models.JSONField(default=list)    # ["cattle", "chickens"]
    farm_province = models.CharField(max_length=100, blank=True, default="")
    farm_size_ha  = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    experience_years = models.PositiveSmallIntegerField(null=True, blank=True)
    preferred_language = models.CharField(max_length=10, default="en")
    subscribed_categories = models.ManyToManyField(AdvisoryCategory, blank=True)

    objects     = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        db_table = "advisory_user_profile"

    def __str__(self):
        return f"AdvisoryProfile({self.user.full_name})"
