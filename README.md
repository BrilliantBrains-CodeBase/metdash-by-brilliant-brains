# SaaS Analytics Dashboard — Phase 1

Client-facing Shopify analytics dashboard (single client, no auth) with a dark
"executive BI" theme. FastAPI + MongoDB backend, Vite/React/TS frontend.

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
`ANTHROPIC_API_KEY` (for AI Insights), `CLIENT_ID` / `CLIENT_NAME`.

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

All `GET /api/...`, period = `yesterday|7d|30d|90d|all`:
`/metrics/summary`, `/sales-breakdown`, `/customers`, `/products`,
`/products/table`, `/variants`, `/geo?by=state|city`, `/geo/product-city`,
`/returns`, `/funnel`, `/sessions?by=location|referrer|landing_page`,
`/orders-by-hour`, `/insights`, `/meta/last-sync`, `/meta/client`.

## Not yet wired

- **Sessions / funnel** widgets read from `daily_sessions`, populated by porting
  the client's existing n8n analytics queries into the sync (pending the n8n
  export). Until then those widgets show "not connected yet".

## Future scope (schema already supports it)

Multi-client + multi-source (every document carries `client_id` + `source`),
auth, and blended ad metrics (MER, CAC, pacing) — the per-source daily rollup
shape makes these additive, not a migration. See the approved plan in
`~/.claude/plans/`.
