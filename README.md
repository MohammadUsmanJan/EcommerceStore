# Stoles, shawls and ghutras store

A working online shop: a Next.js storefront and admin dashboard over a Django REST API, with PostgreSQL, Redis and Celery. "Saanjh" is a placeholder name; change it under **Admin → Settings**.

## Run it locally with Docker

```bash
cp .env.example .env
# fill in DJANGO_SECRET_KEY, POSTGRES_PASSWORD and SEED_ADMIN_PASSWORD
docker compose up -d --build --wait backend frontend nginx worker beat backup
docker compose exec backend python manage.py seed --with-admin
```

- Shop: http://localhost:8080
- Admin: http://localhost:8080/admin (sign in with `SEED_ADMIN_EMAIL` and `SEED_ADMIN_PASSWORD`)
- Emails and SMS are printed in `docker compose logs worker` until providers are set.
- With no Razorpay keys, checkout uses a **payment simulator**. See the warning in `.env.example`.

## Run it without Docker

Needs Python 3.13, Node 22, PostgreSQL 16 and Redis 7.

```bash
# database: create role "store" (password "store"), database "store", and `create extension pg_trgm`
cd backend && python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
export DJANGO_DEBUG=1 CELERY_EAGER=1
python manage.py migrate && python manage.py seed --with-admin
python manage.py runserver

cd ../frontend && npm ci && npm run dev   # http://localhost:3000
```

## Tests

```bash
cd backend && python -m pytest        # checkout, payments, inventory, orders, accounts
cd e2e && node flow.mjs               # browser run; needs Playwright and a seeded running stack
```

## Layout

| Path | What is in it |
|---|---|
| `backend/apps/` | accounts, catalog, inventory, cart, shipping, orders, marketing, notifications, adminapi |
| `frontend/app/(shop)/` | storefront pages |
| `frontend/app/admin/` | dashboard |
| `deploy/` | Nginx and backup script |
| `docs/` | [API](docs/API.md), [OpenAPI schema](docs/openapi.yaml), [deployment and going live](docs/DEPLOYMENT.md) |

## How money and stock are kept right

- Stock is held when an order is placed and sold only after the server verifies payment. Each change is one conditional database update, so the last piece cannot be sold twice.
- Unpaid orders are checked with the gateway, then released after the hold time.
- Checkout needs an `Idempotency-Key`; webhooks are signature-checked and processed once; a second charge on the same order is refunded.
- Order lines store the price, discount and GST at the time of purchase.

## Roles

`customer`; `staff` (run the dashboard); `admin` (also cancels, refunds, edits coupons, zones and settings). To make someone staff, set their role in `python manage.py shell`.

## Not finished or not verified

- Razorpay, Shiprocket, Twilio, SES, S3/CloudFront and Google sign-in are wired in code but have **not been run against real accounts**.
- Product photos, descriptions, testimonials and policy pages are placeholders.
- GST is worked out per line as included in the price. Have an accountant confirm rates, HSN codes, invoice format (including CGST/SGST/IGST split, which the invoice does not show) and tax on delivery charges.
- Payments are in rupees only. International delivery zones can be added, without Cash on Delivery or courier integration.
- The AWS deployment has not been run.
