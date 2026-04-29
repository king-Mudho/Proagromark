from django.urls import path
from .views import (
    CustomerProfileView,
    WishlistView,
    SearchHistoryView,
    ProductReviewCreateView,
)

urlpatterns = [
    path("profile/",       CustomerProfileView.as_view(),    name="customer-profile"),
    path("wishlist/",      WishlistView.as_view(),           name="customer-wishlist"),
    path("search-history/", SearchHistoryView.as_view(),     name="customer-search-history"),
    path("reviews/",       ProductReviewCreateView.as_view(), name="customer-review-create"),
]
