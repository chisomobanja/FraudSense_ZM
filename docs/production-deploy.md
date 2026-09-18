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

For the public launch target, those should point at `https://fraudsenselabs.com` and `https://www.fraudsenselabs.com` (confirmed live; `fraudsenselabs.org` does not currently resolve -- the Caddyfile only routes `.com`).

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

## Optional: Firebase phone-OTP borrower verification

Off by default. The lender borrower-verification gate (`/leads/borrower-verification`)
works without it -- you just don't get a phone-ownership check, and the response's
`known_limitations` will say so.

To turn it on:

1. Create a Firebase project and enable the Phone sign-in provider under Authentication.
2. Generate a service-account key (Project settings -> Service accounts) and set
   `FIREBASE_SERVICE_ACCOUNT_JSON` in `.env.production` to either its file path
   (mounted into the backend container) or the raw JSON content.
3. Set `FIREBASE_PHONE_VERIFICATION_ENABLED=true`.
4. Get the web app config (Project settings -> General -> Your apps) and set
   `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID`,
   `VITE_FIREBASE_APP_ID` in `.env.production` -- these are baked in at frontend
   **build** time, so a plain container restart won't pick up a change; rebuild
   the frontend image.

What this proves and doesn't: it confirms the applicant currently controls the
phone's SIM (via SMS OTP). It does **not** confirm a mobile-money wallet
name-match or detect a recent SIM swap -- those need a telco/aggregator KYC
partnership, which is not integrated.

## Deep Search (name + phone + photo) and the SpiderFoot sidecar

The "Deep Search" tab under Deep Intel Lookup runs as a background job and
depends on a new `spiderfoot` service in both compose files. No API key or
config is required -- it's on by default and self-hosted end to end.

- **Networking**: `spiderfoot` has no `ports:` mapping -- it's reachable only
  as `http://spiderfoot:5001` from other containers. This is a hard
  requirement, not an optimization: SpiderFoot's scan endpoints have no
  authentication, so exposing it publicly would let anyone launch arbitrary
  OSINT scans through this infrastructure. Never add it to
  `infra/nginx/nginx.conf` or the `Caddyfile`.
- **Image provenance**: built from a pinned upstream commit (not a floating
  branch/tag) via a git-URL compose build context, since no trustworthy
  official prebuilt image exists. SpiderFoot's last formal release tag (v4.0)
  is from 2022 and its `master` branch has seen little activity since Nov
  2023 -- periodically check https://github.com/smicallef/spiderfoot for a
  more recent commit worth re-pinning to.
- **Photo matching is fully self-hosted**: perceptual hashing against
  FraudSense's own previously-uploaded deep-search photos, in-process in the
  backend (no new service, no API key, no cost). It does not search the
  wider internet -- see the `known_limitations` field in the API response
  for the exact disclosure shown in the UI.
- If `spiderfoot` is down or unreachable, deep-search jobs degrade to
  `status: partial` (photo check still runs) rather than failing outright.
- Deploying this for the first time: `docker compose --env-file
  .env.production -f docker-compose.prod.yml up -d --build` will build the
  `spiderfoot` image from its pinned upstream commit, which requires network
  access from the VPS at build time (it's a git-URL build context, not a
  local Dockerfile).

## Important notes

- The production compose file does not bind-mount `./backend` into the container, so deploys use the built image instead of live source code.
- The model directory is mounted read-only from `./trained_models` into `/app/ml_models`.
- The bundled Nginx config still contains placeholder TLS comments. For public internet deployment, attach real certificates before exposing port 443.
- If Stripe is not configured, the billing endpoints now return `503` in production instead of pretending checkout succeeded.
