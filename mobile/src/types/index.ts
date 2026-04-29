/**
 * types/index.ts (Mobile)
 * Identical to web/src/types/index.ts — synced from web.
 * Do not edit here; edit the web version and copy.
 */

/**
 * types/index.ts
 * Single source of truth for all TypeScript types across the web app.
 * These types mirror the Django REST Framework serializer output exactly.
 * Mobile app maintains an identical copy at mobile/src/types/index.ts.
 */

// ─── User & Auth ──────────────────────────────────────────────────────────────

export type UserRole = "FARMER" | "CUSTOMER" | "DRIVER" | "ADMIN";

export interface User {
  id:           string;
  email:        string;
  phone:        string;
  first_name:   string;
  last_name:    string;
  full_name:    string;
  role:         UserRole;
  avatar:       string | null;
  is_active:    boolean;
  is_verified:  boolean;
  created_at:   string;
}

export interface AuthTokens {
  access:  string;
  refresh: string;
}

// ─── API Response Shapes ──────────────────────────────────────────────────────

export interface APIResponse<T = unknown> {
  success: boolean;
  message: string;
  data:    T;
}

export interface PaginatedResponse<T> {
  success:      boolean;
  count:        number;
  total_pages:  number;
  current_page: number;
  next:         string | null;
  previous:     string | null;
  results:      T[];
}

export interface APIError {
  success: false;
  code:    string;
  message: string;
  errors?: Record<string, string[]>;
  status?: number;
}

// ─── Address ──────────────────────────────────────────────────────────────────

export interface UserAddress {
  id:         string;
  label:      string;
  line1:      string;
  line2:      string;
  city:       string;
  province:   string;
  country:    string;
  latitude:   string | null;
  longitude:  string | null;
  is_default: boolean;
  created_at: string;
}

// ─── Farmer ───────────────────────────────────────────────────────────────────

export type KYCStatus = "PENDING" | "APPROVED" | "REJECTED";

export interface FarmerProfile {
  id:                     string;
  user:                   User;
  display_name:           string;
  farm_name:              string;
  farm_description:       string;
  farm_location:          string;
  province:               string;
  farm_size_hectares:     number | null;
  farm_image:             string | null;
  kyc_status:             KYCStatus;
  kyc_rejection_reason:   string;
  rating:                 number;
  rating_count:           number;
  total_products:         number;
  total_orders:           number;
  is_accepting_orders:    boolean;
  is_active:              boolean;
  created_at:             string;
}

export interface FarmerBankDetails {
  id:                string;
  bank_name:         string;
  account_name:      string;
  account_number:    string;
  branch_code:       string;
  mobile_money_number: string;
}

export interface FarmerDashboardStats {
  total_products:     number;
  active_products:    number;
  total_orders:       number;
  pending_orders:     number;
  total_revenue:      string;
  this_month_revenue: string;
  rating:             number;
  rating_count:       number;
  kyc_status:         KYCStatus;
  kyc_rejection_reason: string;
}

// ─── Customer ─────────────────────────────────────────────────────────────────

export interface CustomerProfile {
  id:          string;
  user:        User;
  preferences: Record<string, unknown>;
}

// ─── Product ──────────────────────────────────────────────────────────────────

export type ProductStatus = "DRAFT" | "ACTIVE" | "OUT_OF_STOCK" | "ARCHIVED";
export type ProductUnit   = "KG" | "TONNE" | "LITRE" | "PIECE" | "BUNDLE" | "BAG" | "BOX" | "DOZEN" | "CRATE";

export interface ProductCategory {
  id:            string;
  name:          string;
  slug:          string;
  icon:          string;
  description:   string;
  display_order: number;
}

export interface ProductImage {
  id:            string;
  image_url:     string;
  alt_text:      string;
  is_primary:    boolean;
  display_order: number;
}

export interface Product {
  id:                     string;
  farmer_id:              string;
  farmer_name:            string;
  farmer:                 FarmerProfile | null;
  category:               ProductCategory | null;
  category_name:          string | null;
  name:                   string;
  description:            string;
  sku:                    string;
  price:                  string;
  compare_at_price:       string | null;
  discount_percent:       number | null;
  unit:                   ProductUnit;
  stock_quantity:         number;
  minimum_order_quantity: number;
  maximum_order_quantity: number | null;
  status:                 ProductStatus;
  images:                 ProductImage[];
  tags:                   string[];
  rating:                 number;
  review_count:           number;
  view_count:             number;
  order_count:            number;
  is_organic:             boolean;
  is_featured:            boolean;
  is_in_stock:            boolean;
  is_low_stock:           boolean;
  harvest_date:           string | null;
  best_before_date:       string | null;
  origin_location:        string;
  created_at:             string;
  updated_at:             string;
}

// ─── Cart ─────────────────────────────────────────────────────────────────────

export interface CartItem {
  id:       string;
  product:  Product;
  quantity: number;
  subtotal: string;
}

export interface Cart {
  id:         string;
  items:      CartItem[];
  total:      string;
  item_count: number;
  notes:      string;
}

// ─── Orders ───────────────────────────────────────────────────────────────────

export type OrderStatus =
  | "PENDING"
  | "ACCEPTED"
  | "PROCESSING"
  | "READY"
  | "DISPATCHED"
  | "DELIVERED"
  | "REJECTED"
  | "CANCELLED";

export interface OrderItem {
  id:           string;
  product_id:   string;
  product_name: string;
  unit:         string;
  unit_price:   string;
  quantity:     number;
  subtotal:     string;
}

export interface OrderStatusEvent {
  id:              string;
  from_status:     string;
  to_status:       string;
  note:            string;
  created_by_name: string | null;
  created_at:      string;
}

export interface Order {
  id:                  string;
  reference:           string;
  customer:            User;
  customer_name:       string;
  farmer:              FarmerProfile;
  farmer_name:         string;
  items:               OrderItem[];
  status:              OrderStatus;
  status_events:       OrderStatusEvent[];
  delivery_address:    UserAddress | null;
  delivery_notes:      string;
  gross_amount:        string;
  delivery_fee:        string;
  discount_amount:     string;
  total_amount:        string;
  commission_percent:  string;
  commission_amount:   string;
  net_amount:          string;
  item_count:          number;
  cancellation_reason: string;
  accepted_at:         string | null;
  dispatched_at:       string | null;
  delivered_at:        string | null;
  cancelled_at:        string | null;
  created_at:          string;
  updated_at:          string;
}

// ─── Payments ─────────────────────────────────────────────────────────────────

export type PaymentMethod =
  | "PAYNOW"
  | "ECOCASH"
  | "ONEMONEY"
  | "CASH";

export type PaymentStatus =
  | "PENDING"
  | "INITIATED"
  | "AWAITING"
  | "PAID"
  | "FAILED"
  | "CANCELLED"
  | "REFUNDED"
  | "PARTIAL_REFUND";

export interface PaymentSplit {
  id:                 string;
  gross_amount:       string;
  commission_percent: string;
  commission_amount:  string;
  net_farmer_amount:  string;
  payout_completed:   boolean;
  payout_completed_at: string | null;
}

export interface Payment {
  id:                   string;
  order_id:             string;
  order_reference:      string;
  method:               PaymentMethod;
  status:               PaymentStatus;
  amount:               string;
  currency:             string;
  reference:            string;
  provider_reference:   string;
  paynow_redirect_url:  string;
  mobile_number:        string;
  confirmed_at:         string | null;
  retry_count:          number;
  split:                PaymentSplit | null;
  created_at:           string;
  updated_at:           string;
}

// ─── Delivery / Logistics ─────────────────────────────────────────────────────

export type DeliveryStatus =
  | "PENDING"
  | "ASSIGNED"
  | "ACCEPTED"
  | "PICKED_UP"
  | "IN_TRANSIT"
  | "DELIVERED"
  | "FAILED"
  | "REASSIGNED";

export interface DeliveryEvent {
  id:              string;
  from_status:     string;
  to_status:       string;
  note:            string;
  latitude:        string | null;
  longitude:       string | null;
  created_by_name: string | null;
  created_at:      string;
}

export interface DriverProfile {
  id:                   string;
  name:                 string;
  vehicle_type:         string;
  vehicle_registration: string;
  vehicle_color:        string;
  vehicle_make_model:   string;
  rating:               number;
  rating_count:         number;
  total_deliveries:     number;
  is_available:         boolean;
  is_online:            boolean;
  is_verified:          boolean;
}

export interface Delivery {
  id:                string;
  order_id:          string;
  order_reference:   string;
  driver:            DriverProfile | null;
  status:            DeliveryStatus;
  pickup_address:    string;
  pickup_latitude:   string | null;
  pickup_longitude:  string | null;
  dropoff_address:   string;
  dropoff_latitude:  string | null;
  dropoff_longitude: string | null;
  delivery_fee:      string;
  driver_fee:        string;
  distance_km:       string | null;
  estimated_minutes: number | null;
  tracking_notes:    string;
  failure_reason:    string;
  customer_name:     string;
  farmer_name:       string;
  events:            DeliveryEvent[];
  assigned_at:       string | null;
  accepted_at:       string | null;
  picked_up_at:      string | null;
  in_transit_at:     string | null;
  delivered_at:      string | null;
  failed_at:         string | null;
  created_at:        string;
  // Live driver location (appended by tracking view)
  driver_latitude?:  string;
  driver_longitude?: string;
  driver_last_seen?: string | null;
}

export interface DeliveryZone {
  id:                          string;
  name:                        string;
  city:                        string;
  province:                    string;
  base_fee:                    string;
  per_km_fee:                  string;
  max_fee:                     string;
  min_order_for_free_delivery: string | null;
  estimated_minutes:           number;
}

// ─── Notifications ────────────────────────────────────────────────────────────

export type NotificationType =
  | "ORDER_PLACED"    | "ORDER_ACCEPTED"  | "ORDER_PROCESSING"
  | "ORDER_READY"     | "ORDER_DISPATCHED"| "ORDER_DELIVERED"
  | "ORDER_CANCELLED" | "ORDER_REJECTED"
  | "PAYMENT_CONFIRMED" | "PAYMENT_FAILED" | "REFUND_INITIATED" | "PAYOUT_INITIATED"
  | "DELIVERY_ASSIGNED" | "DELIVERY_IN_TRANSIT" | "DELIVERY_DELIVERED" | "DELIVERY_FAILED"
  | "KYC_SUBMITTED"   | "KYC_APPROVED"    | "KYC_REJECTED"
  | "LOW_STOCK"       | "OUT_OF_STOCK"
  | "NEW_DELIVERY_ASSIGNED"
  | "OTP_LOGIN"       | "OTP_VERIFY"      | "PASSWORD_RESET"
  | "GENERIC"         | "SYSTEM_ALERT";

export interface Notification {
  id:        string;
  type:      NotificationType;
  title:     string;
  body:      string;
  is_read:   boolean;
  read_at:   string | null;
  metadata:  Record<string, unknown>;
  deep_link: string;
  created_at: string;
}

// ─── Advisory ─────────────────────────────────────────────────────────────────

export interface AdvisoryCategory {
  id:            string;
  name:          string;
  slug:          string;
  icon:          string;
  description:   string;
  display_order: number;
  article_count: number;
  tip_count:     number;
}

export interface AdvisoryTip {
  id:            string;
  title:         string;
  content:       string;
  emoji:         string;
  audience:      string;
  season:        string;
  priority:      number;
  category_name: string | null;
  category_icon: string | null;
}

export interface KnowledgeArticle {
  id:            string;
  title:         string;
  slug:          string;
  summary:       string;
  content:       string;
  audience:      string;
  tags:          string[];
  season:        string;
  view_count:    number;
  helpful_count: number;
  category_name: string | null;
  category_icon: string | null;
  author_name:   string;
  published_at:  string | null;
}

export interface ChatMessage {
  id:         string;
  role:       "user" | "assistant" | "system";
  content:    string;
  metadata:   {
    source?:      "rule" | "ai" | "search" | "fallback";
    confidence?:  number;
    rule_id?:     string | null;
    article_ids?: string[];
  };
  created_at: string;
}

export interface ChatSession {
  id:            string;
  title:         string;
  context:       Record<string, unknown>;
  message_count: number;
  messages:      ChatMessage[];
  created_at:    string;
  updated_at:    string;
}

// ─── Admin / Analytics ────────────────────────────────────────────────────────

export interface DashboardSummary {
  period_days:              number;
  total_orders:             number;
  orders_delivered:         number;
  orders_cancelled:         number;
  total_revenue:            string;
  platform_commission:      string;
  new_users:                number;
  new_farmers:              number;
  new_customers:            number;
  payments_confirmed:       number;
  payments_failed:          number;
  deliveries_completed:     number;
  avg_payment_success_rate: number;
  today_orders:             number;
  today_revenue:            string;
  revenue_trend_7d:         number;
  chart_data: Array<{
    date:       string;
    revenue:    number;
    orders:     number;
    users:      number;
    commission: number;
  }>;
}

export interface LiveKPIs {
  today_orders:          number;
  pending_orders:        number;
  active_deliveries:     number;
  pending_kyc:           number;
  failed_payments_today: number;
  online_drivers:        number;
}

export interface PlatformConfig {
  key:         string;
  value:       string;
  description: string;
  data_type:   "string" | "integer" | "decimal" | "boolean" | "json";
  is_public:   boolean;
  updated_at:  string;
}

// ─── Utility Types ────────────────────────────────────────────────────────────

export type SortDirection   = "asc" | "desc";
export type LoadingState    = "idle" | "loading" | "success" | "error";

export interface PaginationParams {
  page?:     number;
  page_size?: number;
  search?:   string;
  ordering?: string;
}
