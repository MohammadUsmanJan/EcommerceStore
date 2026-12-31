# Deployment and going live

## Single server (simplest)

1. Launch an EC2 instance (2 vCPU, 4 GB is a reasonable start) in `ap-south-1`, install Docker, clone the repository.
2. `cp .env.example .env` and set: `DJANGO_DEBUG=0`, a long `DJANGO_SECRET_KEY`, strong `POSTGRES_PASSWORD`,
   `SITE_URL=https://your.domain`, `CSRF_TRUSTED_ORIGINS=https://your.domain`,
   `ALLOWED_HOSTS=your.domain,backend,localhost`, `HTTPS_ONLY=1`, `ALLOW_MOCK_PAYMENTS=0` and the Razorpay keys.
3. Terminate HTTPS in front of port 8080: an Application Load Balancer with an ACM certificate (then enable the
   `real_ip` lines in `deploy/nginx.conf`), or a TLS proxy on the same machine. Only expose 80/443.
4. `docker compose up -d --build --wait backend frontend nginx worker beat backup`
5. `docker compose exec backend python manage.py seed --with-admin` loads **sample products**. For an empty shop use
   `python manage.py createsuperuser` and add delivery zones in the dashboard.

`SITE_URL` and the `NEXT_PUBLIC_*` values are compiled into the frontend: rebuild after changing them.
Do not expose the backend port directly; rate limits rely on the proxy.

## Larger AWS setup

Run the same two images on ECS behind an ALB (`/api/*`, `/django-admin/*`, `/django-static/*` to the backend,
everything else to the frontend), with RDS PostgreSQL, ElastiCache Redis, S3 + CloudFront for media, and one
`beat` task only. Run `manage.py migrate` as a release step.

## Turning on each service

| Service | Steps |
|---|---|
| Razorpay | Test with `rzp_test_` keys first. Set key id and secret; add a webhook at `https://your.domain/api/webhooks/razorpay` with a secret, for `payment.authorized`, `payment.captured`, `payment.failed`, `refund.processed`, `refund.failed`. Enable UPI, cards, net banking and wallets in the Razorpay dashboard. Then switch to live keys. |
| Shiprocket | Create an API user, set `SHIPPING_PROVIDER=shiprocket`, credentials, pickup location and PIN. For status updates, set a webhook to `https://your.domain/api/webhooks/courier` with the `x-api-key` header equal to `SHIPROCKET_WEBHOOK_TOKEN`. Delhivery is not integrated. |
| Email (SES) | Verify your domain, request production access, set the SMTP values. |
| SMS / WhatsApp | Set Twilio values. SMS to India needs DLT registration; WhatsApp needs approved templates and customer opt-in. |
| S3 + CloudFront | Create a private bucket and a CloudFront distribution with origin access control, give the server an IAM role that can write to the bucket, set `AWS_STORAGE_BUCKET_NAME` and `CLOUDFRONT_DOMAIN`. |
| Google sign-in | Create an OAuth web client, add your site as an authorised origin, set `GOOGLE_CLIENT_ID`. |
| Analytics | Set `NEXT_PUBLIC_GA_ID` and `NEXT_PUBLIC_GOOGLE_SITE_VERIFICATION`, rebuild, submit `/sitemap.xml`. Add a cookie notice if your market requires consent. |

## Operations

- **Backups:** the `backup` service writes a daily dump to the `backups` volume. Copy it to another place (for
  example `aws s3 sync`) and test a restore: `pg_restore -d store --clean file.dump`. Media needs its own backup, or use S3.
- **Logs:** all services log to stdout. For CloudWatch, switch the Docker logging driver to `awslogs`.
- **Monitoring:** check `GET /api/health`; alert on `BACKUP FAILED`, `ERROR` and failed refunds (Admin → Returns and refunds).
- **CI/CD:** `.github/workflows/ci.yml` runs on pushes and pull requests. `deploy.yml` is manual; it needs the
  secrets `DEPLOY_SSH_KEY`, `DEPLOY_HOST` (`user@host`), `DEPLOY_KNOWN_HOSTS` and the variable `DEPLOY_DIR`.
