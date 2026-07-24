"""Shopify GraphQL Admin API client.

Handles cost-based rate limiting (retry on THROTTLED with backoff), bulk
operations for full-history backfill (JSONL reassembly), and cursor
pagination for incremental daily syncs.
"""

import asyncio
import json
import logging
from pathlib import Path

import httpx

from ..config import Settings

logger = logging.getLogger(__name__)

_QUERY_DIR = Path(__file__).parent / "queries"


def load_query(name: str) -> str:
    return (_QUERY_DIR / name).read_text()


class ShopifyError(Exception):
    pass


class ShopifyClient:
    def __init__(self, settings: Settings):
        self._url = settings.shopify_graphql_url
        self._headers = {
            "X-Shopify-Access-Token": settings.shopify_access_token,
            "Content-Type": "application/json",
        }

    async def _post(
        self, client: httpx.AsyncClient, query: str, variables: dict | None = None
    ) -> dict:
        """POST a GraphQL request, retrying on throttling and 429s."""
        max_attempts = 6
        for attempt in range(max_attempts):
            resp = await client.post(
                self._url,
                headers=self._headers,
                json={"query": query, "variables": variables or {}},
            )
            if resp.status_code == 429:
                wait = float(resp.headers.get("Retry-After", 2))
                logger.warning("HTTP 429 from Shopify, sleeping %.1fs", wait)
                await asyncio.sleep(wait)
                continue

            resp.raise_for_status()
            body = resp.json()

            errors = body.get("errors")
            if errors:
                throttled = any(
                    e.get("extensions", {}).get("code") == "THROTTLED"
                    for e in errors
                )
                if throttled and attempt < max_attempts - 1:
                    wait = self._throttle_wait(body)
                    logger.warning("Throttled by Shopify, sleeping %.1fs", wait)
                    await asyncio.sleep(wait)
                    continue
                raise ShopifyError(f"GraphQL errors: {errors}")

            return body["data"]

        raise ShopifyError("Exceeded retry attempts due to throttling")

    @staticmethod
    def _throttle_wait(body: dict) -> float:
        """Compute how long to wait for the query cost bucket to refill."""
        try:
            cost = body["extensions"]["cost"]
            status = cost["throttleStatus"]
            needed = cost["requestedQueryCost"]
            available = status["currentlyAvailable"]
            restore_rate = status["restoreRate"]
            deficit = max(needed - available, 0)
            return max(deficit / restore_rate, 1.0)
        except (KeyError, ZeroDivisionError, TypeError):
            return 2.0

    # ---- Bulk operations (backfill) ----

    async def run_bulk_query(self, query_body: str, poll_interval: float = 3.0) -> str | None:
        """Start a bulk query and poll until complete. Returns the JSONL URL
        (None if the result set was empty)."""
        mutation = """
        mutation bulkOperationRunQuery($query: String!) {
          bulkOperationRunQuery(query: $query) {
            bulkOperation { id status }
            userErrors { field message }
          }
        }
        """
        async with httpx.AsyncClient(timeout=60) as client:
            data = await self._post(client, mutation, {"query": query_body})
            payload = data["bulkOperationRunQuery"]
            if payload["userErrors"]:
                raise ShopifyError(f"Bulk start errors: {payload['userErrors']}")

            poll_query = """
            {
              currentBulkOperation(type: QUERY) {
                id status errorCode objectCount url
              }
            }
            """
            while True:
                await asyncio.sleep(poll_interval)
                data = await self._post(client, poll_query)
                op = data["currentBulkOperation"]
                status = op["status"]
                if status == "COMPLETED":
                    logger.info("Bulk op complete: %s objects", op["objectCount"])
                    return op["url"]
                if status in ("FAILED", "CANCELED", "EXPIRED"):
                    raise ShopifyError(
                        f"Bulk op {status}: {op.get('errorCode')}"
                    )
                logger.info("Bulk op %s (%s objects)...", status, op["objectCount"])

    async def fetch_bulk_lines(self, url: str) -> list[dict]:
        """Download a bulk JSONL result and return the parsed objects."""
        lines: list[dict] = []
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream("GET", url) as resp:
                resp.raise_for_status()
                async for raw in resp.aiter_lines():
                    raw = raw.strip()
                    if raw:
                        lines.append(json.loads(raw))
        return lines

    async def backfill_orders(self) -> list[dict]:
        url = await self.run_bulk_query(load_query("orders_bulk.graphql"))
        if not url:
            return []
        lines = await self.fetch_bulk_lines(url)
        return reassemble_orders(lines)

    async def backfill_products(self) -> list[dict]:
        url = await self.run_bulk_query(load_query("products_bulk.graphql"))
        if not url:
            return []
        lines = await self.fetch_bulk_lines(url)
        return reassemble_products(lines)

    # ---- Incremental pagination (daily) ----

    async def orders_updated_since(self, since_iso: str) -> list[dict]:
        """Fetch orders with updated_at >= since_iso via cursor pagination.

        Catches new orders AND refunds/edits to existing ones.
        """
        query = load_query("orders_incremental.graphql")
        filter_str = f"updated_at:>='{since_iso}'"
        orders: list[dict] = []
        cursor: str | None = None
        async with httpx.AsyncClient(timeout=60) as client:
            while True:
                data = await self._post(
                    client, query, {"cursor": cursor, "query": filter_str}
                )
                conn = data["orders"]
                for edge in conn["edges"]:
                    orders.append(_flatten_order(edge["node"]))
                page = conn["pageInfo"]
                if not page["hasNextPage"]:
                    break
                cursor = page["endCursor"]
        return orders

    # ---- ShopifyQL (authoritative analytics) ----

    async def run_shopifyql(self, shopifyql: str) -> list[dict]:
        """Run a ShopifyQL query and return rows as dicts keyed by column name.

        Shopify's `sales`/`sessions` datasets are its own accounting engine, so
        these numbers match the Shopify Analytics reports (unlike raw-order
        re-aggregation)."""
        gql = (
            "query($q: String!) { shopifyqlQuery(query: $q) "
            "{ tableData { columns { name } rows } parseErrors } }"
        )
        async with httpx.AsyncClient(timeout=120) as client:
            data = await self._post(client, gql, {"q": shopifyql})
        sq = data.get("shopifyqlQuery")
        if not sq or sq.get("parseErrors"):
            raise ShopifyError(
                f"ShopifyQL error: {sq.get('parseErrors') if sq else data}"
            )
        td = sq.get("tableData") or {}
        cols = [c["name"] for c in (td.get("columns") or [])]
        rows = td.get("rows") or []
        # Rows may arrive as dicts (keyed by column) or positional arrays.
        return [r if isinstance(r, dict) else dict(zip(cols, r)) for r in rows]

    async def orders_count(self, date: str) -> int:
        """Order count for a single local (store-timezone) day. Bare dates are
        required — explicit timestamp bounds return wrong counts on Shopify."""
        gql = (
            "query($q: String!) { ordersCount(query: $q, limit: null) "
            "{ count } }"
        )
        q = f"created_at:>={date} created_at:<{date}"
        async with httpx.AsyncClient(timeout=30) as client:
            data = await self._post(client, gql, {"q": q})
        return int((data.get("ordersCount") or {}).get("count") or 0)


# ---- JSONL reassembly (bulk output flattens connections) ----

def _money(node: dict | None, path: str = "shopMoney") -> float:
    if not node:
        return 0.0
    inner = node.get(path) or {}
    try:
        return float(inner.get("amount") or 0)
    except (TypeError, ValueError):
        return 0.0


def _line_item_from_node(node: dict) -> dict:
    variant = node.get("variant") or {}
    product = node.get("product") or {}
    return {
        "quantity": node.get("quantity", 0),
        "sku": node.get("sku"),
        "title": node.get("title"),
        "variant_title": node.get("variantTitle"),
        "variant_id": variant.get("id"),
        "variant_name": variant.get("title"),
        "product_id": product.get("id"),
        "product_title": product.get("title"),
        "gross": _money(node.get("originalTotalSet")),
        "discount": _money(node.get("totalDiscountSet")),
    }


def _order_base(node: dict) -> dict:
    customer = node.get("customer") or {}
    addr = node.get("shippingAddress") or {}
    return {
        "order_id": node["id"],
        "name": node.get("name"),
        "created_at": node.get("createdAt"),
        "updated_at": node.get("updatedAt"),
        "financial_status": node.get("displayFinancialStatus"),
        "current_total": _money(node.get("currentTotalPriceSet")),
        "total_price": _money(node.get("totalPriceSet")),
        "subtotal": _money(node.get("subtotalPriceSet")),
        "discounts": _money(node.get("totalDiscountsSet")),
        "tax": _money(node.get("totalTaxSet")),
        "refunded": _money(node.get("totalRefundedSet")),
        "shipping": _money(node.get("totalShippingPriceSet")),
        "currency": (node.get("currentTotalPriceSet") or {})
        .get("shopMoney", {})
        .get("currencyCode"),
        "customer_id": customer.get("id"),
        "customer_order_count": customer.get("numberOfOrders"),
        "city": addr.get("city"),
        "state": addr.get("province"),
        "state_code": addr.get("provinceCode"),
        "country": addr.get("country"),
        "country_code": addr.get("countryCodeV2"),
    }


def _flatten_order(node: dict) -> dict:
    """Turn a non-bulk (paginated) order node into our storage shape."""
    order = _order_base(node)
    order["line_items"] = [
        _line_item_from_node(e["node"])
        for e in node.get("lineItems", {}).get("edges", [])
    ]
    return order


def reassemble_orders(lines: list[dict]) -> list[dict]:
    """Reassemble bulk JSONL: order rows have no __parentId; line-item rows
    carry __parentId pointing at their order id."""
    orders: dict[str, dict] = {}
    line_items: dict[str, list[dict]] = {}
    for row in lines:
        parent = row.get("__parentId")
        if parent is None:
            order = _order_base(row)
            order["line_items"] = []
            orders[row["id"]] = order
        else:
            line_items.setdefault(parent, []).append(_line_item_from_node(row))
    for oid, items in line_items.items():
        if oid in orders:
            orders[oid]["line_items"] = items
    return list(orders.values())


def reassemble_products(lines: list[dict]) -> list[dict]:
    products: dict[str, dict] = {}
    variants: dict[str, list[dict]] = {}
    for row in lines:
        parent = row.get("__parentId")
        rid = row.get("id", "")
        if parent is None and rid.startswith("gid://shopify/Product/"):
            products[rid] = {
                "product_id": rid,
                "title": row.get("title"),
                "status": row.get("status"),
                "product_type": row.get("productType"),
                "vendor": row.get("vendor"),
                "image": (row.get("featuredImage") or {}).get("url"),
                "variants": [],
            }
        elif parent is not None:
            variants.setdefault(parent, []).append(
                {
                    "variant_id": rid,
                    "title": row.get("title"),
                    "sku": row.get("sku"),
                }
            )
    for pid, vs in variants.items():
        if pid in products:
            products[pid]["variants"] = vs
    return list(products.values())
