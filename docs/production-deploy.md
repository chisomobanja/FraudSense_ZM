# Production Deployment

This project now has a dedicated production compose path that avoids the local-development shortcuts in `docker-compose.yml`.

## What changed

- Production no longer seeds demo data by default.
- Production no longer retrains models during container startup.
- The API now enforces production-safe settings for `SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, and `ALLOWED_HOSTS`.
- API docs are disabled by default in production.
- Reverse-proxy headers are now honored correctly behind Nginx or another load balancer.
- Billing checkout/portal routes fail closed in production until Stripe secrets are configured.

## Files to use

- Prod env template: `/home/chisomo/Desktop/Projects/FraudSense_ZM/.env.production.example`
- Prod compose file: `/home/chisomo/Desktop/Projects/FraudSense_ZM/docker-compose.prod.yml`
- Nginx config: `/home/chisomo/Desktop/Projects/FraudSense_ZM/infra/nginx/nginx.conf`

## Before first deploy

1. Copy the production env template:

```bash
cp .env.production.example .env.production
```

2. Edit these required values in `.env.production`:

- `SECRET_KEY`
- `POSTGRES_PASSWORD`
- `REDIS_PASSWORD`
- `NEO4J_PASSWORD`
- `CORS_ORIGINS`
- `ALLOWED_HOSTS`

For the public launch target, those should point at `https://fraudsenselabs.org` and `https://www.fraudsenselabs.org`.

3. Make sure `trained_models/` contains the production model bundle you want to serve.

4. If you want paid billing in production, also set:

- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`

## Deploy

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml up -d --build
```

## Health check

```bash
curl http://localhost/health
```

Healthy startup should show:

- `"status": "healthy"`
- `"environment": "production"`
- `"models_loaded": true`

## Important notes

- The production compose file does not bind-mount `./backend` into the container, so deploys use the built image instead of live source code.
- The model directory is mounted read-only from `./trained_models` into `/app/ml_models`.
- The bundled Nginx config still contains placeholder TLS comments. For public internet deployment, attach real certificates before exposing port 443.
- If Stripe is not configured, the billing endpoints now return `503` in production instead of pretending checkout succeeded.
