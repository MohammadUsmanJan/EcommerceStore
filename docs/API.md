# API

Base path `/api`. JSON in and out. Sessions use cookies; every write needs the `X-CSRFToken` header
(get it from `GET /auth/me`). Interactive docs: `/api/docs` (staff sign-in outside debug).
Guests read their own order by sending its secret as `X-Order-Token` or `?token=`.

## Store
| Method and path | Body or query |
|---|---|
| GET `/config`, `/home`, `/categories`, `/collections` | |
| GET `/products` | `q, category, collection, colour, material, pattern, min_price, max_price, available=1, sort=popular\|newest\|price_asc\|price_desc\|rating, page` |
| GET `/products/autocomplete`, `/products/facets`, `/products/{slug}` | `q`, `category` |
| POST `/products/{slug}/reviews` | `rating, title, body` |
| GET `/delivery` | `pincode, country` |
| POST `/newsletter`, `/newsletter/unsubscribe` | `email` / `token` |
| POST `/contact` | `name, email, order_number, subject, message` |
| POST `/stock-alerts` | `variant_id, email` |

## Account
| Method and path | Body |
|---|---|
| GET `/auth/me`; POST `/auth/logout`, `/auth/resend` | |
| POST `/auth/register` | `identifier` (email or mobile), `password, first_name, marketing_consent` |
| POST `/auth/login`, `/auth/google` | `identifier, password` / `credential` |
| POST `/auth/verify` | `code` |
| POST `/auth/password/forgot`, `/reset`, `/change` | `identifier` / `identifier, code, password` / `current, password` |
| PATCH `/account/profile`; GET `/account/orders` | |
| GET, POST `/addresses`; PATCH, DELETE `/addresses/{id}` | address fields |
| GET, POST `/wishlist` | `product_id` (toggles) |

## Cart, checkout, orders
| Method and path | Body |
|---|---|
| GET `/cart` | `pincode, country, payment_method` |
| POST `/cart/items`; PATCH, DELETE `/cart/items/{id}` | `variant_id, quantity` / `quantity, saved_for_later` |
| POST, DELETE `/cart/coupon`; POST `/cart/reminders-off` | `code` |
| POST `/checkout` (header `Idempotency-Key`) | `email, address_id` or `address, payment_method=online\|cod, save_address, reminder_consent` |
| GET `/orders/{number}`, `/orders/{number}/invoice` | |
| POST `/orders/{number}/pay`, `/verify` | `razorpay_order_id, razorpay_payment_id, razorpay_signature` |
| POST `/orders/{number}/cancel`, `/return` | `reason` |
| POST `/orders/track` | `number, contact` |
| POST `/webhooks/razorpay`, `/webhooks/courier` | signed by the provider |

## Admin (`/admin/...`, staff or admin role)
`analytics`, `settings`, and CRUD on `products` (plus `export`, `import`), `variants`, `images`, `categories`,
`collections`, `coupons`, `sales`, `banners`, `testimonials`, `reviews`, `subscribers`, `tickets`, `zones`,
`customers`, `audit`; `inventory` (`{id}/adjust`, `history`); `orders` (`{number}/status`, `shipment`, `book`,
`invoice`, `export`); `returns` (`{id}/resolve`, `{id}/refund-paid`).
