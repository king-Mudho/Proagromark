"""
apps/advisory/tasks.py
Celery tasks for the advisory module.
"""
import logging
from celery import shared_task
from django.utils.text import slugify

logger = logging.getLogger("apps.advisory")


@shared_task(bind=True, max_retries=2)
def increment_article_view(self, article_id: str):
    try:
        from django.db.models import F
        from .models import KnowledgeArticle
        KnowledgeArticle.all_objects.filter(id=article_id).update(
            view_count=F("view_count") + 1
        )
    except Exception as exc:
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def seed_default_tips(self):
    """
    One-time task: seed the DB with default agricultural tips for Zimbabwe.
    Safe to run multiple times — uses get_or_create on title.
    """
    try:
        from .models import AdvisoryCategory, AdvisoryTip

        categories_data = [
            {"name": "Pest Control",     "icon": "🐛", "display_order": 1},
            {"name": "Irrigation",       "icon": "💧", "display_order": 2},
            {"name": "Soil Management",  "icon": "🌱", "display_order": 3},
            {"name": "Market Prices",    "icon": "💰", "display_order": 4},
            {"name": "Post-Harvest",     "icon": "📦", "display_order": 5},
            {"name": "Crop Diseases",    "icon": "🍃", "display_order": 6},
            {"name": "Livestock",        "icon": "🐄", "display_order": 7},
            {"name": "Weather & Season", "icon": "☁️",  "display_order": 8},
        ]
        for cat_data in categories_data:
            AdvisoryCategory.objects.get_or_create(
                name=cat_data["name"],
                defaults={**cat_data, "slug": slugify(cat_data["name"])},
            )

        tips_data = [
            {
                "category_name": "Pest Control",
                "title": "Identify fall armyworm early",
                "content": (
                    "Check maize leaves for small holes and frass near the whorl. "
                    "Early detection allows targeted pesticide application and saves up to 50% of your crop."
                ),
                "emoji": "🐛",
                "audience": "FARMER",
                "season": "rainy",
                "priority": 1,
            },
            {
                "category_name": "Irrigation",
                "title": "Water tomatoes at root level",
                "content": (
                    "Use drip irrigation or water at the base of plants to prevent leaf blight. "
                    "Water in the morning so leaves dry before evening."
                ),
                "emoji": "💧",
                "audience": "FARMER",
                "season": "dry",
                "priority": 2,
            },
            {
                "category_name": "Market Prices",
                "title": "Check GMB price floors",
                "content": (
                    "The Grain Marketing Board sets minimum prices for maize and wheat each season. "
                    "Always check the current price floor before selling."
                ),
                "emoji": "💰",
                "audience": "FARMER",
                "season": "all",
                "priority": 3,
            },
            {
                "category_name": "Post-Harvest",
                "title": "Store grain below 13% moisture",
                "content": (
                    "Properly dried grain stored below 13% moisture content prevents aflatoxin contamination. "
                    "Use a moisture meter before bagging."
                ),
                "emoji": "📦",
                "audience": "FARMER",
                "season": "all",
                "priority": 2,
            },
            {
                "category_name": "Soil Management",
                "title": "Rotate crops to fix nitrogen",
                "content": (
                    "Plant legumes before maize. They fix atmospheric nitrogen and can reduce "
                    "fertilizer needs by up to 40% in the following season."
                ),
                "emoji": "🌱",
                "audience": "FARMER",
                "season": "all",
                "priority": 3,
            },
            {
                "category_name": "Market Prices",
                "title": "Buy fresh, seasonal produce",
                "content": (
                    "Produce bought in-season is fresher, more nutritious, and cheaper. "
                    "Ask farmers on Proagromark when their seasonal crops will be ready."
                ),
                "emoji": "🛒",
                "audience": "CUSTOMER",
                "season": "all",
                "priority": 2,
            },
            {
                "category_name": "Weather & Season",
                "title": "Zimbabwe rainy season planning",
                "content": (
                    "The main rainy season runs November–March. "
                    "Plant maize within 2 weeks of the first effective rains (25mm+) to maximize the growing season."
                ),
                "emoji": "☁️",
                "audience": "FARMER",
                "season": "rainy",
                "priority": 1,
            },
        ]

        for tip_data in tips_data:
            cat_name = tip_data.pop("category_name")
            try:
                cat = AdvisoryCategory.objects.get(name=cat_name)
                tip_data["category"] = cat
            except AdvisoryCategory.DoesNotExist:
                pass
            AdvisoryTip.objects.get_or_create(title=tip_data["title"], defaults=tip_data)

        logger.info("Default advisory tips seeded.")
    except Exception as exc:
        logger.error("seed_default_tips failed: %s", exc)
        raise self.retry(exc=exc)
