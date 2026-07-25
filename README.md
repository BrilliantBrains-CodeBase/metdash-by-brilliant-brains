# SaaS Analytics Dashboard — Phase 1

Agency-style Shopify analytics dashboard with role-based access control and a
dark "executive BI" theme. FastAPI + MongoDB backend, Vite/React/TS frontend.
Agency staff (Super Admin, Admin) see every brand; client-side users (Brand
Manager, Analyst, Viewer) see only the brands they're granted.

- **Backend** sources headline metrics from **ShopifyQL** (Shopify's own
  analytics engine — matches the Shopify Analytics reports exactly), keeps raw
  orders only for the breakdowns ShopifyQL lacks (variant, new/returning,
  product×city), serves period-scoped read endpoints, and generates AI Insights
  via the Claude API after each daily sync.

### Data sources (why numbers match Shopify)

Headline KPIs, sales reconciliation, sales-by-product, geo, orders-by-hour, and
sessions come from **ShopifyQL** (`FROM sales` / `FROM sessions`), so they match
the Shopify Analytics UI and the client's n8n daily reports to the paisa (e.g.
23-Jul: gross ₹503,117.75, net ₹429,924.32, 97 orders, AOV ₹4,934.25, 9,079
sessions — all exact). Discounts/reversals are attributed by Shopify's own
accounting (reversals by refund date), which raw-order re-aggregation cannot
reproduce.

The variant leaderboard, new-vs-returning split, and product×city table come
from **raw order records** (ShopifyQL doesn't expose `variant_title` /
`customer_type`); these are labeled "based on order records" and may differ
slightly from Shopify. ShopifyQL requires API version 2026-01.
- **Frontend** renders the rollups: executive KPIs, sales reconciliation,
  customer / product / variant / geographic intelligence, sessions + funnel,
  returns, orders-by-hour, and AI insights.

Data refreshes once daily (default 06:00 store time via APScheduler); the header
shows "Data as of {yesterday}".

## Prerequisites

- Python 3.11+, Node 18+, MongoDB running locally (`brew services start mongodb-community`)

## Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # fill in Shopify + Anthropic credentials
uvicorn app.main:app --port 8000
```

Key `.env` values: `SHOPIFY_STORE_DOMAIN`, `SHOPIFY_ACCESS_TOKEN` (custom app,
scopes `read_orders` + `read_products`), `MONGODB_URI`, `STORE_TIMEZONE`,
`ANTHROPIC_API_KEY` (for AI Insights), `CLIENT_ID` / `CLIENT_NAME`, and
`BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD` (min 12 chars).

### First login (auth bootstrap)

On first startup, if the `users` collection is empty and the two bootstrap
values are set, a **Super Admin** is created with `must_change_password=true`.
Log in at the frontend, set a new password, then invite the rest of the team
from **Settings → Users** (no email service is wired yet, so you copy the
one-time invite link and send it yourself). Roles, from most to least
privileged: `super_admin`, `admin`, `brand_manager`, `analyst`, `viewer`. The
permission matrix lives in `app/auth/permissions.py` (the single source of
truth); the frontend mirror in `frontend/src/lib/permissions.ts` only decides
what to render.

### First data load

```bash
# Full history backfill (bulk operation) then rollups + insights:
curl -X POST "localhost:8000/api/admin/sync?mode=backfill&wait=true"
```

The daily incremental sync runs automatically on the scheduler. Trigger it
manually with `?mode=daily`. Inspect runs at `GET /api/admin/sync-runs`.

### Demo data (no Shopify needed)

```bash
python seed_demo.py           # seeds ~2,300 realistic orders + sessions + insights
```

## Frontend

```bash
cd frontend
npm install
npm run dev                   # http://localhost:5173  (proxies /api → :8000)
```

## API surface

Every `/api/*` endpoint (except `POST /api/auth/login` and
`POST /api/auth/accept-invite`) requires an authenticated session cookie; data
routes also take `?brand=<client_id>` (defaults to the caller's brand) and are
authorized by `brand_scope`.

Metrics — `GET /api/...`, period = `yesterday|7d|30d|90d|all`:
`/metrics/summary`, `/sales-breakdown`, `/customers`, `/products`,
`/products/table`, `/variants`, `/geo?by=state|city`, `/geo/product-city`,
`/returns`, `/funnel`, `/sessions?by=location|referrer|landing_page`,
`/orders-by-hour`, `/insights`, `/meta/last-sync`, `/meta/client`.

Auth & admin: `/api/auth/{login,logout,me,change-password,accept-invite}`,
`/api/users` + `/api/invitations` (CRUD), `/api/brands` (list/create/update),
`/api/audit`, `/api/admin/sync` + `/api/admin/sync-runs`.

## Tests

```bash
cd backend && source .venv/bin/activate
python -m pytest            # needs a local MongoDB; uses a throwaway test DB
```

The suite is the RBAC regression net: the permission matrix (role × endpoint),
cross-brand isolation on every metric endpoint, a deny-by-default check that no
`/api` route ships without a guard, plus escalation and session-revocation
tests.

## Not yet wired

- **Sessions / funnel** widgets read from `daily_sessions`, populated by porting
  the client's existing n8n analytics queries into the sync (pending the n8n
  export). Until then those widgets show "not connected yet".

## Future scope (schema already supports it)

Multi-source blended ad metrics (MER, CAC, pacing) — every document carries
`client_id` + `source`, so the per-source daily rollup shape makes these
additive, not a migration.

Auth follow-ons (documented in the approved plan under `~/.claude/plans/`):
**per-brand Shopify credentials + multi-brand sync** (today `run_sync` and the
scheduler still use one token from settings, so a newly created brand can be
managed but not yet synced), and **scoped API keys / service accounts** so n8n
and cron stop needing a human login.
