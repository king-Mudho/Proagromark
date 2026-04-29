/**
 * app/(tabs)/index.tsx (Mobile - Customer home/shop)
 * Product marketplace with FlashList for 60fps scrolling.
 */

import React, { useState, useCallback, useRef } from "react";
import {
  View, Text, StyleSheet, TouchableOpacity,
  TextInput, RefreshControl, Platform, ActivityIndicator,
} from "react-native";
import { FlashList } from "@shopify/flash-list";
import { Image } from "expo-image";
import { router } from "expo-router";
import { useInfiniteQuery } from "@tanstack/react-query";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { productService } from "@/services/product.service";
import { useAuthStore } from "@/store/auth.store";
import type { Product } from "@/types";

const BRAND_GREEN = "#16a34a";

// ─── Product Card ─────────────────────────────────────────────────────────────

function ProductCard({ product }: { product: Product }) {
  const primaryImage = product.images?.find((i: any) => i.is_primary)?.image_url
    || product.images?.[0]?.image_url;

  return (
    <TouchableOpacity
      style={styles.productCard}
      onPress={() => router.push({ pathname: "/(tabs)/product-detail", params: { id: product.id } } as any)}
      activeOpacity={0.85}
    >
      {/* Image */}
      <View style={styles.imageContainer}>
        {primaryImage ? (
          <Image source={{ uri: primaryImage }} style={styles.productImage} contentFit="cover" />
        ) : (
          <View style={[styles.productImage, styles.imagePlaceholder]}>
            <Text style={styles.placeholderEmoji}>🌿</Text>
          </View>
        )}
        {product.is_organic && (
          <View style={styles.organicBadge}>
            <Text style={styles.organicText}>🌿 Organic</Text>
          </View>
        )}
        {!product.is_in_stock && (
          <View style={styles.outOfStockOverlay}>
            <Text style={styles.outOfStockText}>Out of Stock</Text>
          </View>
        )}
      </View>

      {/* Info */}
      <View style={styles.cardInfo}>
        <Text style={styles.productName} numberOfLines={2}>{product.name}</Text>
        <Text style={styles.farmerName} numberOfLines={1}>{product.farmer_name}</Text>
        <View style={styles.priceRow}>
          <Text style={styles.price}>
            ${product.price}/{product.unit?.toLowerCase()}
          </Text>
          {Number(product.rating) > 0 && (
            <View style={styles.ratingRow}>
              <Text style={styles.star}>★</Text>
              <Text style={styles.ratingText}>{Number(product.rating).toFixed(1)}</Text>
            </View>
          )}
        </View>
      </View>
    </TouchableOpacity>
  );
}

// ─── Category Pill ────────────────────────────────────────────────────────────

function CategoryPill({ cat, selected, onPress }: {
  cat: any; selected: boolean; onPress: () => void;
}) {
  return (
    <TouchableOpacity
      style={[styles.catPill, selected && styles.catPillActive]}
      onPress={onPress}
      activeOpacity={0.75}
    >
      <Text style={styles.catEmoji}>{cat.icon || "🌿"}</Text>
      <Text style={[styles.catText, selected && styles.catTextActive]}>{cat.name}</Text>
    </TouchableOpacity>
  );
}

// ─── Main Screen ──────────────────────────────────────────────────────────────

export default function ShopScreen() {
  const insets  = useSafeAreaInsets();
  const user    = useAuthStore((s) => s.user);
  const [search,   setSearch]   = useState("");
  const [category, setCategory] = useState<string | null>(null);
  const [categories, setCategories] = useState<any[]>([]);
  const searchTimeout = useRef<ReturnType<typeof setTimeout>>();

  const {
    data, fetchNextPage, hasNextPage,
    isFetchingNextPage, isLoading, refetch, isRefetching,
  } = useInfiniteQuery({
    queryKey: ["products", "marketplace", search, category],
    queryFn: ({ pageParam = 1 }) =>
      productService.listMarketplace({
        page: pageParam,
        page_size: 20,
        ...(search ? { search } : {}),
        ...(category ? { category } : {}),
      }),
    getNextPageParam: (lastPage: any) =>
      lastPage.next ? lastPage.current_page + 1 : undefined,
    initialPageParam: 1,
  });

  // Load categories once
  React.useEffect(() => {
    productService.listCategories().then((res: any) => {
      setCategories([{ id: null, name: "All", slug: null, icon: "🏪" }, ...(res.data ?? [])]);
    }).catch(() => {});
  }, []);

  const products: Product[] = data?.pages.flatMap((p: any) => p.results) ?? [];

  function handleSearch(text: string) {
    setSearch(text);
    clearTimeout(searchTimeout.current);
  }

  const renderProduct = useCallback(({ item }: { item: Product }) => (
    <ProductCard product={item} />
  ), []);

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      {/* Header */}
      <View style={styles.header}>
        <View>
          <Text style={styles.greeting}>Fresh from the Farm</Text>
          <Text style={styles.subtitle}>Zimbabwe's marketplace</Text>
        </View>
        <TouchableOpacity
          style={styles.notifBtn}
          onPress={() => router.push("/(tabs)/notifications" as any)}
        >
          <Text style={styles.notifIcon}>🔔</Text>
        </TouchableOpacity>
      </View>

      {/* Search */}
      <View style={styles.searchRow}>
        <Text style={styles.searchIcon}>🔍</Text>
        <TextInput
          value={search}
          onChangeText={handleSearch}
          placeholder="Search produce, farmers…"
          placeholderTextColor="#a3a3a3"
          style={styles.searchInput}
          returnKeyType="search"
        />
        {search.length > 0 && (
          <TouchableOpacity onPress={() => setSearch("")}>
            <Text style={styles.clearSearch}>✕</Text>
          </TouchableOpacity>
        )}
      </View>

      <FlashList
        data={products}
        renderItem={renderProduct}
        estimatedItemSize={260}
        numColumns={2}
        keyExtractor={(item) => item.id}
        showsVerticalScrollIndicator={false}
        contentContainerStyle={{ paddingHorizontal: 12, paddingBottom: 100 }}
        refreshControl={
          <RefreshControl refreshing={isRefetching} onRefresh={refetch} tintColor={BRAND_GREEN} />
        }
        ListHeaderComponent={
          <View>
            {/* Categories */}
            <FlashList
              data={categories}
              horizontal
              estimatedItemSize={80}
              showsHorizontalScrollIndicator={false}
              contentContainerStyle={{ paddingVertical: 12, paddingHorizontal: 0 }}
              renderItem={({ item }) => (
                <CategoryPill
                  cat={item}
                  selected={category === item.slug}
                  onPress={() => setCategory(item.slug === category ? null : item.slug)}
                />
              )}
              keyExtractor={(item) => item.id ?? "all"}
            />
          </View>
        }
        ListEmptyComponent={
          isLoading ? (
            <View style={styles.loadingContainer}>
              <ActivityIndicator color={BRAND_GREEN} size="large" />
            </View>
          ) : (
            <View style={styles.emptyContainer}>
              <Text style={styles.emptyEmoji}>🌱</Text>
              <Text style={styles.emptyTitle}>No products found</Text>
              <Text style={styles.emptySubtitle}>Try adjusting your search or browse all categories</Text>
            </View>
          )
        }
        ListFooterComponent={
          isFetchingNextPage ? (
            <View style={{ paddingVertical: 20 }}>
              <ActivityIndicator color={BRAND_GREEN} />
            </View>
          ) : null
        }
        onEndReached={() => { if (hasNextPage) fetchNextPage(); }}
        onEndReachedThreshold={0.4}
      />
    </View>
  );
}

// ─── Styles ───────────────────────────────────────────────────────────────────

const styles = StyleSheet.create({
  container:         { flex: 1, backgroundColor: "#fafafa" },
  header:            { flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingHorizontal: 16, paddingBottom: 12, paddingTop: 8 },
  greeting:          { fontSize: 20, fontWeight: "700", color: "#171717" },
  subtitle:          { fontSize: 13, color: "#737373", marginTop: 2 },
  notifBtn:          { width: 40, height: 40, borderRadius: 12, backgroundColor: "#fff", alignItems: "center", justifyContent: "center", shadowColor: "#000", shadowOffset: { width: 0, height: 1 }, shadowOpacity: 0.06, elevation: 2 },
  notifIcon:         { fontSize: 18 },
  searchRow:         { flexDirection: "row", alignItems: "center", marginHorizontal: 16, marginBottom: 4, backgroundColor: "#fff", borderRadius: 14, paddingHorizontal: 14, height: 44, borderWidth: 1.5, borderColor: "#e5e5e5" },
  searchIcon:        { fontSize: 16, marginRight: 8 },
  searchInput:       { flex: 1, fontSize: 14, color: "#171717" },
  clearSearch:       { fontSize: 14, color: "#a3a3a3", paddingLeft: 8 },
  catPill:           { flexDirection: "row", alignItems: "center", gap: 6, paddingHorizontal: 14, paddingVertical: 8, borderRadius: 20, backgroundColor: "#fff", marginRight: 8, borderWidth: 1.5, borderColor: "#e5e5e5" },
  catPillActive:     { backgroundColor: "#f0fdf4", borderColor: BRAND_GREEN },
  catEmoji:          { fontSize: 16 },
  catText:           { fontSize: 13, fontWeight: "500", color: "#525252" },
  catTextActive:     { color: BRAND_GREEN, fontWeight: "600" },
  productCard:       { flex: 1, margin: 4, backgroundColor: "#fff", borderRadius: 16, overflow: "hidden", shadowColor: "#000", shadowOffset: { width: 0, height: 1 }, shadowOpacity: 0.06, elevation: 2 },
  imageContainer:    { position: "relative" },
  productImage:      { width: "100%", height: 140 },
  imagePlaceholder:  { backgroundColor: "#f5f5f5", alignItems: "center", justifyContent: "center" },
  placeholderEmoji:  { fontSize: 32 },
  organicBadge:      { position: "absolute", top: 6, left: 6, backgroundColor: "#f0fdf4", borderRadius: 8, paddingHorizontal: 6, paddingVertical: 2 },
  organicText:       { fontSize: 10, color: BRAND_GREEN, fontWeight: "600" },
  outOfStockOverlay: { position: "absolute", inset: 0, backgroundColor: "rgba(0,0,0,0.45)", alignItems: "center", justifyContent: "center" },
  outOfStockText:    { color: "#fff", fontSize: 12, fontWeight: "600" },
  cardInfo:          { padding: 10 },
  productName:       { fontSize: 13, fontWeight: "600", color: "#171717", lineHeight: 18 },
  farmerName:        { fontSize: 11, color: "#737373", marginTop: 2 },
  priceRow:          { flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginTop: 6 },
  price:             { fontSize: 13, fontWeight: "700", color: BRAND_GREEN },
  ratingRow:         { flexDirection: "row", alignItems: "center", gap: 2 },
  star:              { fontSize: 12, color: "#f59e0b" },
  ratingText:        { fontSize: 11, color: "#737373" },
  loadingContainer:  { flex: 1, paddingTop: 60, alignItems: "center" },
  emptyContainer:    { flex: 1, paddingTop: 60, alignItems: "center" },
  emptyEmoji:        { fontSize: 48, marginBottom: 12 },
  emptyTitle:        { fontSize: 16, fontWeight: "700", color: "#171717" },
  emptySubtitle:     { fontSize: 13, color: "#737373", textAlign: "center", marginTop: 4, paddingHorizontal: 20 },
});
