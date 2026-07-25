from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Shopify
    shopify_store_domain: str = ""
    shopify_access_token: str = ""
    shopify_api_version: str = "2026-01"

    # MongoDB
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db: str = "analytics_dashboard"

    # Client (Phase 1 single client)
    client_id: str = "osn"
    client_name: str = "One Science Nutrition"
    store_timezone: str = "Asia/Kolkata"
    store_currency: str = "INR"

    # Daily sync schedule (store timezone)
    sync_hour: int = 6
    sync_minute: int = 0

    # ShopifyQL daily-history backfill depth
    shopifyql_backfill_days: int = 365

    # AI Insights
    anthropic_api_key: str = ""
    insights_model: str = "claude-sonnet-5"

    # Auth / sessions
    session_ttl_days: int = 30          # absolute session lifetime
    session_idle_days: int = 7          # sliding idle timeout
    cookie_secure: bool = False         # set true behind HTTPS in production
    login_max_attempts: int = 5         # failures before lockout
    login_lockout_minutes: int = 15

    # First-run super admin (created only if the users collection is empty)
    bootstrap_admin_email: str = ""
    bootstrap_admin_password: str = ""

    # CORS
    cors_origins: str = "http://localhost:5173"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def shopify_graphql_url(self) -> str:
        return (
            f"https://{self.shopify_store_domain}"
            f"/admin/api/{self.shopify_api_version}/graphql.json"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
