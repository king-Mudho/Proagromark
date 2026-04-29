# Proagromark — Complete API Routes Reference

Base URL: `https://proagromark.com/api/v1/`
Auth: `Authorization: Bearer <access_token>` on all protected routes
Docs: `GET /api/docs/` (Swagger UI)

## Auth  `/api/v1/auth/`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `register/` | Public | Create account (FARMER/CUSTOMER/DRIVER) |
| POST | `otp/request/` | Public | Request OTP (phone_verify/login/password_reset) |
| POST | `otp/verify-phone/` | Public | Verify phone with OTP |
| POST | `login/phone/initiate/` | Public | Send OTP for phone login |
| POST | `login/phone/complete/` | Public | Complete phone login with OTP → tokens |
| POST | `login/` | Public | Email + password login → tokens |
| POST | `social/` | Public | Google/Facebook social login |
| POST | `token/refresh/` | Public | Refresh access token |
| POST | `token/blacklist/` | Bearer | Logout (blacklist refresh token) |
| GET | `me/` | Bearer | Get current user profile |
| PATCH | `me/` | Bearer | Update profile (name, avatar) |
| POST | `password/change/` | Bearer | Change password |
| POST | `password/forgot/` | Public | Send password reset email |
| POST | `password/reset/` | Public | Reset password with token |
| POST | `fcm-token/` | Bearer | Register device push token |
| GET | `addresses/` | Bearer | List saved addresses |
| POST | `addresses/` | Bearer | Add new address |
| PATCH | `addresses/<id>/` | Bearer | Update address |
| DELETE | `addresses/<id>/` | Bearer | Delete address |
| POST | `addresses/<id>/set-default/` | Bearer | Set default address |

## Farmers  `/api/v1/farmers/`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `profile/` | Farmer | Get own farmer profile |
| PATCH | `profile/` | Farmer | Update farm info |
| GET | `profile/public/<id>/` | Public | Get public farmer profile |
| GET | `dashboard/` | Farmer | KPI stats (revenue, orders, rating) |
| POST | `kyc/submit/` | Farmer | Submit KYC documents |
| GET | `kyc/status/` | Farmer | Get KYC review status |
| POST | `kyc/<id>/approve/` | Admin | Approve KYC |
| POST | `kyc/<id>/reject/` | Admin | Reject KYC with reason |
| GET | `bank-details/` | Farmer | Get bank payout details |
| POST | `bank-details/` | Farmer | Save bank details |
| GET | `payouts/` | Farmer | List payout history |
| GET | `ratings/` | Farmer | List customer ratings received |
| GET | `accepting-orders/` | Farmer | Get accepting-orders toggle |
| POST | `accepting-orders/` | Farmer | Toggle accepting orders on/off |

## Customers  `/api/v1/customers/`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `profile/` | Customer | Get customer profile |
| PATCH | `profile/` | Customer | Update preferences |
| GET | `wishlist/` | Customer | List wishlist items |
| POST | `wishlist/` | Customer | Add product to wishlist |
| DELETE | `wishlist/<id>/` | Customer | Remove from wishlist |
| GET | `reviews/` | Customer | List reviews written |
| POST | `reviews/` | Customer | Submit product review |

## Products  `/api/v1/products/`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `` | Public | Marketplace search (9 filters) |
| GET | `featured/` | Public | Featured products for homepage |
| GET | `<id>/` | Public | Product detail (increments view count) |
| GET | `categories/` | Public | All product categories |
| GET | `mine/` | Farmer | List own products |
| POST | `mine/` | Farmer✓KYC | Create product (DRAFT) |
| GET | `mine/<id>/` | Farmer | Get own product |
| PATCH | `mine/<id>/` | Farmer | Update product |
| DELETE | `mine/<id>/` | Farmer | Soft-delete product |
| POST | `mine/<id>/status/` | Farmer | Publish / unpublish / archive |
| GET | `mine/<id>/images/` | Farmer | List product images |
| POST | `mine/<id>/images/` | Farmer | Upload image (max 8) |
| DELETE | `mine/<id>/images/<img_id>/` | Farmer | Delete image |
| POST | `mine/<id>/images/<img_id>/set-primary/` | Farmer | Set primary image |
| POST | `mine/<id>/inventory/adjust/` | Farmer | Adjust stock |
| GET | `mine/<id>/inventory/logs/` | Farmer | Stock change history |
| GET | `mine/<id>/price-history/` | Farmer | Price change history |

## Orders  `/api/v1/orders/`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `cart/` | Customer | Get current cart |
| POST | `cart/` | Customer | Add item to cart |
| DELETE | `cart/` | Customer | Clear entire cart |
| GET | `cart/preview/` | Customer | Preview totals before checkout |
| PATCH | `cart/items/<id>/` | Customer | Update item quantity |
| DELETE | `cart/items/<id>/` | Customer | Remove cart item |
| POST | `checkout/` | Customer | Place order (atomic) |
| GET | `my-orders/` | Customer | List own orders |
| GET | `my-orders/<id>/` | Customer | Order detail + timeline |
| POST | `my-orders/<id>/cancel/` | Customer | Cancel PENDING order |
| GET | `farmer-orders/` | Farmer | List incoming orders |
| GET | `farmer-orders/<id>/` | Farmer | Order detail |
| POST | `farmer-orders/<id>/status/` | Farmer | Accept / reject / process / ready |
| GET | `farmer-orders/<id>/notes/` | Farmer | List order notes |
| POST | `farmer-orders/<id>/notes/` | Farmer | Add internal note |

## Payments  `/api/v1/payments/`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `initiate/` | Customer | Initiate payment (Paynow/EcoCash/OneMoney/Cash) |
| GET | `order/<order_id>/` | Bearer | Payment detail for order |
| GET | `order/<order_id>/status/` | Bearer | Poll payment status (3s interval) |
| GET | `return/` | Customer | Paynow return URL handler |
| POST | `<payment_id>/retry/` | Customer | Retry failed payment (max 5x) |
| POST | `webhook/paynow/` | None | Paynow result URL webhook (hash-verified) |
| POST | `refund/` | Admin | Initiate refund |
| GET | `webhook-logs/` | Admin | Webhook audit log |

## Logistics  `/api/v1/logistics/`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `` | Admin | All deliveries (filterable) |
| GET | `<id>/` | Admin | Delivery detail |
| POST | `<id>/assign/` | Admin | Assign driver |
| POST | `<id>/reassign/` | Admin | Reassign driver |
| GET | `available-drivers/` | Admin | Online + available drivers |
| GET | `track/<order_id>/` | Bearer | Customer delivery tracking (with live GPS) |
| GET | `zones/` | Public | Delivery zones + fees |

## Drivers  `/api/v1/drivers/`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `profile/` | Driver | Get own driver profile |
| PATCH | `profile/` | Driver | Update vehicle info |
| POST | `availability/` | Driver | Toggle online/available |
| POST | `location/` | Driver | Push GPS coordinates (every 10s) |
| GET | `deliveries/` | Driver | List own deliveries |
| GET | `deliveries/<id>/` | Driver | Delivery detail |
| POST | `deliveries/<id>/status/` | Driver | Update delivery status |
| GET | `earnings/` | Driver | Earnings history |
| GET | `earnings/summary/` | Driver | Earnings summary + stats |

## Notifications  `/api/v1/notifications/`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `` | Bearer | List notifications (supports `?unread=true`) |
| GET | `unread-count/` | Bearer | Unread badge count (poll every 30s) |
| POST | `mark-read/` | Bearer | Mark IDs read or mark_all=true |
| GET | `<id>/` | Bearer | Get notification (auto-marks read) |
| DELETE | `<id>/` | Bearer | Soft-delete notification |

## Advisory  `/api/v1/advisory/`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `categories/` | Bearer | Advisory topic categories |
| GET | `tips/` | Bearer | Contextual tips (role + season aware) |
| GET | `articles/` | Bearer | Knowledge base articles |
| GET | `articles/<slug>/` | Bearer | Article detail (increments view) |
| POST | `articles/helpful/` | Bearer | Mark article helpful/not helpful |
| GET | `chat/` | Bearer | List chat sessions |
| POST | `chat/ask/` | Bearer | Ask a question (rule → AI → fallback) |
| GET | `chat/<id>/` | Bearer | Get session with messages |
| DELETE | `chat/<id>/` | Bearer | Archive session |
| GET | `profile/` | Bearer | Get advisory profile (crops, province) |
| PATCH | `profile/` | Bearer | Update advisory profile |

## Admin Panel  `/api/v1/admin-panel/`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `dashboard/` | Admin | 30/7/90-day aggregated metrics |
| GET | `dashboard/live/` | Admin | Real-time KPI counters (15s refresh) |
| GET | `analytics/revenue/` | Admin | Revenue chart data |
| GET | `analytics/top-farmers/` | Admin | Top farmers by period revenue |
| GET | `analytics/top-products/` | Admin | Top products by period sales |
| GET | `analytics/user-growth/` | Admin | Daily user registrations by role |
| GET | `analytics/by-province/` | Admin | Revenue breakdown by province |
| GET | `analytics/kyc-pipeline/` | Admin | KYC funnel counts |
| GET | `analytics/snapshots/` | Admin | Daily snapshot records |
| GET | `users/` | Admin | User list (search, role, active filter) |
| GET | `users/<id>/` | Admin | User detail |
| PATCH | `users/<id>/` | Admin | Activate / deactivate user |
| GET | `config/` | Admin | Platform config key-value list |
| PATCH | `config/<key>/` | Admin | Update config value |
| GET | `config/public/` | Public | Public platform config values |
| GET | `audit-log/` | Admin | Admin action audit trail |

## Health  `/api/health/`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `` | Public | Full health check (DB + Redis + Celery) |
| GET | `ready/` | Public | Readiness probe (DB only) |
| GET | `live/` | Public | Liveness probe (process alive) |
