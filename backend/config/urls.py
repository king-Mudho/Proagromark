"""
PROAGROMARK — Root URL Configuration
All API routes versioned under /api/v1/
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView

urlpatterns = [
    # Django Admin (IP-restricted at Nginx in production)
    path("admin/", admin.site.urls),

    # Health checks (Docker, load-balancer, uptime monitors)
    path("api/health/", include("apps.core.health_urls")),

    # API v1 — all routes versioned
    path("api/v1/", include([
        path("auth/",          include("apps.accounts.urls")),
        path("farmers/",       include("apps.farmers.urls")),
        path("customers/",     include("apps.customers.urls")),
        path("drivers/",       include("apps.drivers.urls")),
        path("products/",      include("apps.products.urls")),
        path("orders/",        include("apps.orders.urls")),
        path("payments/",      include("apps.payments.urls")),
        path("logistics/",     include("apps.logistics.urls")),
        path("notifications/", include("apps.notifications.urls")),
        path("advisory/",      include("apps.advisory.urls")),
        path("admin-panel/",   include("apps.admin_panel.urls")),
    ])),

    # OpenAPI docs
    path("api/schema/", SpectacularAPIView.as_view(),                       name="schema"),
    path("api/docs/",   SpectacularSwaggerView.as_view(url_name="schema"),  name="swagger-ui"),
    path("api/redoc/",  SpectacularRedocView.as_view(url_name="schema"),     name="redoc"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += [path("silk/", include("silk.urls", namespace="silk"))]
