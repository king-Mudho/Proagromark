/**
 * lib/query-keys.ts
 *
 * Centralised TanStack Query key factory.
 * Using functions (not raw strings) gives:
 *   - Type safety
 *   - Easy invalidation at any granularity
 *   - No cache key mismatches between components
 *
 * Usage:
 *   const { data } = useQuery({ queryKey: QK.products.detail(id), ... })
 *   queryClient.invalidateQueries({ queryKey: QK.products.all() })
 */

export const QK = {
  // ─── Auth ───────────────────────────────────────────────────────────────────
  auth: {
    me: ()                   => ["auth", "me"]              as const,
    addresses: ()            => ["auth", "addresses"]       as const,
  },

  // ─── Products ────────────────────────────────────────────────────────────────
  products: {
    all: ()                              => ["products"]                          as const,
    marketplace: (filters?: object)      => ["products", "marketplace", filters]  as const,
    featured: ()                         => ["products", "featured"]              as const,
    categories: ()                       => ["products", "categories"]            as const,
    detail: (id: string)                 => ["products", "detail", id]            as const,
    mine: (filters?: object)             => ["products", "mine", filters]         as const,
    mineDetail: (id: string)             => ["products", "mine", id]              as const,
    images: (productId: string)          => ["products", "images", productId]     as const,
    inventory: (productId: string)       => ["products", "inventory", productId]  as const,
    priceHistory: (productId: string)    => ["products", "price-history", productId] as const,
  },

  // ─── Cart & Orders ───────────────────────────────────────────────────────────
  cart: ()                               => ["cart"]                              as const,
  cartPreview: ()                        => ["cart", "preview"]                   as const,

  orders: {
    myList: (filters?: object)           => ["orders", "customer", filters]       as const,
    myDetail: (id: string)               => ["orders", "customer", id]            as const,
    farmerList: (filters?: object)       => ["orders", "farmer", filters]         as const,
    farmerDetail: (id: string)           => ["orders", "farmer", id]              as const,
  },

  // ─── Payments ─────────────────────────────────────────────────────────────────
  payments: {
    detail: (orderId: string)            => ["payments", orderId]                 as const,
    status: (orderId: string)            => ["payments", "status", orderId]       as const,
  },

  // ─── Farmers ─────────────────────────────────────────────────────────────────
  farmer: {
    profile: ()                          => ["farmer", "profile"]                 as const,
    dashboard: ()                        => ["farmer", "dashboard"]               as const,
    kyc: ()                              => ["farmer", "kyc"]                     as const,
    bankDetails: ()                      => ["farmer", "bank-details"]            as const,
    payouts: ()                          => ["farmer", "payouts"]                 as const,
    public: (id: string)                 => ["farmer", "public", id]              as const,
  },

  // ─── Customer ─────────────────────────────────────────────────────────────────
  customer: {
    profile: ()                          => ["customer", "profile"]               as const,
    wishlist: ()                         => ["customer", "wishlist"]              as const,
    reviews: ()                          => ["customer", "reviews"]               as const,
  },

  // ─── Drivers ─────────────────────────────────────────────────────────────────
  driver: {
    profile: ()                          => ["driver", "profile"]                 as const,
    deliveries: (filters?: object)       => ["driver", "deliveries", filters]     as const,
    delivery: (id: string)               => ["driver", "delivery", id]            as const,
    activeDelivery: ()                   => ["driver", "active-delivery"]         as const,
    earnings: ()                         => ["driver", "earnings"]                as const,
    earningsSummary: ()                  => ["driver", "earnings", "summary"]     as const,
  },

  // ─── Logistics ───────────────────────────────────────────────────────────────
  logistics: {
    deliveries: (filters?: object)       => ["logistics", "deliveries", filters]  as const,
    delivery: (id: string)               => ["logistics", "delivery", id]         as const,
    availableDrivers: (city?: string)    => ["logistics", "available-drivers", city] as const,
    track: (orderId: string)             => ["logistics", "track", orderId]       as const,
    zones: ()                            => ["logistics", "zones"]                as const,
  },

  // ─── Notifications ────────────────────────────────────────────────────────────
  notifications: {
    list: (unread?: boolean)             => ["notifications", "list", unread]     as const,
    unreadCount: ()                      => ["notifications", "unread-count"]     as const,
    detail: (id: string)                 => ["notifications", id]                 as const,
  },

  // ─── Advisory ────────────────────────────────────────────────────────────────
  advisory: {
    categories: ()                       => ["advisory", "categories"]            as const,
    tips: (limit?: number)               => ["advisory", "tips", limit]           as const,
    articles: (filters?: object)         => ["advisory", "articles", filters]     as const,
    article: (slug: string)              => ["advisory", "article", slug]         as const,
    sessions: ()                         => ["advisory", "sessions"]              as const,
    session: (id: string)                => ["advisory", "session", id]           as const,
    profile: ()                          => ["advisory", "profile"]               as const,
    paymentStatus: (orderId: string)     => ["payment-status", orderId]           as const,
  },

  // ─── Admin ────────────────────────────────────────────────────────────────────
  admin: {
    dashboard: (days?: number)           => ["admin", "dashboard", days]          as const,
    liveKPIs: ()                         => ["admin", "live-kpis"]                as const,
    users: (filters?: object)            => ["admin", "users", filters]           as const,
    user: (id: string)                   => ["admin", "user", id]                 as const,
    topFarmers: (days?: number)          => ["admin", "top-farmers", days]        as const,
    topProducts: (days?: number)         => ["admin", "top-products", days]       as const,
    kycPipeline: ()                      => ["admin", "kyc-pipeline"]             as const,
    config: ()                           => ["admin", "config"]                   as const,
    auditLog: ()                         => ["admin", "audit-log"]                as const,
    revenueChart: (days?: number)        => ["admin", "revenue-chart", days]      as const,
    userGrowth: (days?: number)          => ["admin", "user-growth", days]        as const,
  },
} as const;
