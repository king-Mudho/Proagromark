"""
apps/products/views.py
All product API views. Views are thin — delegate to services.
"""

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.parsers import MultiPartParser, FormParser
from drf_spectacular.utils import extend_schema

from apps.core.permissions import IsApprovedFarmer, IsFarmer
from apps.core.responses import success_response, created_response, no_content_response
from apps.core.pagination import StandardResultsPagination
from apps.farmers.services import FarmerProfileService
from .serializers import (
    ProductCategorySerializer,
    ProductListSerializer,
    ProductDetailSerializer,
    ProductCreateSerializer,
    ProductUpdateSerializer,
    ProductStatusSerializer,
    ProductImageSerializer,
    ProductImageUploadSerializer,
    InventoryAdjustSerializer,
    InventoryLogSerializer,
    PriceHistorySerializer,
    ProductFilterSerializer,
)
from .services import (
    CategoryService,
    ProductService,
    ImageService,
    InventoryService,
)


# ─── Categories ───────────────────────────────────────────────────────────────

class CategoryListView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(tags=["Products"])
    def get(self, request):
        cats = CategoryService.list_root_categories()
        return success_response(data=ProductCategorySerializer(cats, many=True).data)


# ─── Marketplace (public) ─────────────────────────────────────────────────────

class ProductMarketplaceListView(APIView):
    """Public product search and browsing."""
    permission_classes = [AllowAny]

    @extend_schema(tags=["Products - Marketplace"])
    def get(self, request):
        filter_ser = ProductFilterSerializer(data=request.query_params)
        filter_ser.is_valid(raise_exception=True)

        qs       = ProductService.search_marketplace(filter_ser.validated_data)
        paginator = StandardResultsPagination()
        page     = paginator.paginate_queryset(qs, request)
        data     = ProductListSerializer(page, many=True, context={"request": request}).data
        return paginator.get_paginated_response(data)


class ProductPublicDetailView(APIView):
    """Public product detail — increments view count."""
    permission_classes = [AllowAny]

    @extend_schema(tags=["Products - Marketplace"])
    def get(self, request, product_id):
        product = ProductService.get_public_product(str(product_id))
        # Async view count increment
        from .tasks import increment_product_view
        increment_product_view.delay(str(product_id))
        return success_response(
            data=ProductDetailSerializer(product, context={"request": request}).data
        )


class FeaturedProductsView(APIView):
    """Returns featured and seasonal products for homepage."""
    permission_classes = [AllowAny]

    @extend_schema(tags=["Products - Marketplace"])
    def get(self, request):
        featured = ProductService.search_marketplace({"is_featured": True, "ordering": "-rating"})[:12]
        return success_response(
            data=ProductListSerializer(featured, many=True, context={"request": request}).data
        )


# ─── Farmer Product Management ────────────────────────────────────────────────

class FarmerProductListCreateView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(tags=["Products - Farmer"])
    def get(self, request):
        farmer  = FarmerProfileService.get_profile(request.user)
        filters = {
            "status": request.query_params.get("status"),
            "search": request.query_params.get("search"),
        }
        qs        = ProductService.list_farmer_products(farmer, filters)
        paginator = StandardResultsPagination()
        page      = paginator.paginate_queryset(qs, request)
        data      = ProductListSerializer(page, many=True, context={"request": request}).data
        return paginator.get_paginated_response(data)

    @extend_schema(request=ProductCreateSerializer, tags=["Products - Farmer"])
    def post(self, request):
        farmer = FarmerProfileService.get_profile(request.user)
        ser    = ProductCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        product = ProductService.create_product(farmer, ser.validated_data, request.user)
        return created_response(
            data=ProductDetailSerializer(product, context={"request": request}).data,
            message="Product created as draft. Add images and publish when ready.",
        )


class FarmerProductDetailView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    def _get_product(self, request, product_id):
        farmer = FarmerProfileService.get_profile(request.user)
        return ProductService.get_farmer_product(str(product_id), farmer)

    @extend_schema(tags=["Products - Farmer"])
    def get(self, request, product_id):
        product = self._get_product(request, product_id)
        return success_response(
            data=ProductDetailSerializer(product, context={"request": request}).data
        )

    @extend_schema(request=ProductUpdateSerializer, tags=["Products - Farmer"])
    def patch(self, request, product_id):
        product = self._get_product(request, product_id)
        ser     = ProductUpdateSerializer(product, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        updated = ProductService.update_product(product, ser.validated_data, request.user)
        return success_response(
            data=ProductDetailSerializer(updated, context={"request": request}).data,
            message="Product updated.",
        )

    @extend_schema(tags=["Products - Farmer"])
    def delete(self, request, product_id):
        farmer  = FarmerProfileService.get_profile(request.user)
        product = ProductService.get_farmer_product(str(product_id), farmer)
        ProductService.delete_product(product, farmer)
        return no_content_response()


class ProductSetStatusView(APIView):
    """Publish, unpublish, or archive a product."""
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(request=ProductStatusSerializer, tags=["Products - Farmer"])
    def post(self, request, product_id):
        farmer  = FarmerProfileService.get_profile(request.user)
        product = ProductService.get_farmer_product(str(product_id), farmer)
        ser     = ProductStatusSerializer(data=request.data, context={"product": product})
        ser.is_valid(raise_exception=True)
        updated = ProductService.set_status(product, ser.validated_data["status"], request.user)
        return success_response(
            data=ProductDetailSerializer(updated, context={"request": request}).data,
            message=f"Product status set to {updated.status}.",
        )


# ─── Product Images ───────────────────────────────────────────────────────────

class ProductImageListView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(tags=["Products - Images"])
    def get(self, request, product_id):
        farmer  = FarmerProfileService.get_profile(request.user)
        product = ProductService.get_farmer_product(str(product_id), farmer)
        return success_response(
            data=ProductImageSerializer(
                product.images.filter(is_active=True).order_by("display_order"),
                many=True,
                context={"request": request},
            ).data
        )

    @extend_schema(request=ProductImageUploadSerializer, tags=["Products - Images"])
    def post(self, request, product_id):
        farmer  = FarmerProfileService.get_profile(request.user)
        product = ProductService.get_farmer_product(str(product_id), farmer)
        ser     = ProductImageUploadSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d       = ser.validated_data
        img     = ImageService.add_image(
            product=product,
            image_file=d["image"],
            alt_text=d.get("alt_text", ""),
            is_primary=d.get("is_primary", False),
            display_order=d.get("display_order", 0),
        )
        return created_response(
            data=ProductImageSerializer(img, context={"request": request}).data,
            message="Image uploaded.",
        )


class ProductImageDetailView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(tags=["Products - Images"])
    def delete(self, request, product_id, image_id):
        farmer  = FarmerProfileService.get_profile(request.user)
        product = ProductService.get_farmer_product(str(product_id), farmer)
        ImageService.delete_image(product, str(image_id))
        return no_content_response()


class ProductImageSetPrimaryView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(tags=["Products - Images"])
    def post(self, request, product_id, image_id):
        farmer  = FarmerProfileService.get_profile(request.user)
        product = ProductService.get_farmer_product(str(product_id), farmer)
        img     = ImageService.set_primary(product, str(image_id))
        return success_response(
            data=ProductImageSerializer(img, context={"request": request}).data,
            message="Primary image updated.",
        )


# ─── Inventory ────────────────────────────────────────────────────────────────

class InventoryAdjustView(APIView):
    """Farmer manually adjusts stock levels."""
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(request=InventoryAdjustSerializer, tags=["Products - Inventory"])
    def post(self, request, product_id):
        farmer  = FarmerProfileService.get_profile(request.user)
        product = ProductService.get_farmer_product(str(product_id), farmer)
        ser     = InventoryAdjustSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d       = ser.validated_data
        updated = InventoryService.adjust(
            product=product,
            quantity_change=d["quantity_change"],
            reason=d["reason"],
            notes=d.get("notes", ""),
            reference=d.get("reference", ""),
            user=request.user,
        )
        return success_response(
            data={"stock_quantity": updated.stock_quantity, "status": updated.status},
            message=f"Stock updated. New quantity: {updated.stock_quantity}.",
        )


class InventoryLogListView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(tags=["Products - Inventory"])
    def get(self, request, product_id):
        farmer  = FarmerProfileService.get_profile(request.user)
        product = ProductService.get_farmer_product(str(product_id), farmer)
        logs    = product.inventory_logs.order_by("-created_at")[:50]
        return success_response(data=InventoryLogSerializer(logs, many=True).data)


# ─── Price History ────────────────────────────────────────────────────────────

class PriceHistoryListView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    @extend_schema(tags=["Products - Price History"])
    def get(self, request, product_id):
        farmer  = FarmerProfileService.get_profile(request.user)
        product = ProductService.get_farmer_product(str(product_id), farmer)
        history = product.price_history.order_by("-created_at")[:50]
        return success_response(data=PriceHistorySerializer(history, many=True).data)
