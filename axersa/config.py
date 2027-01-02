"""Environment-backed application settings."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _truthy(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True, slots=True)
class Settings:
    host: str = "127.0.0.1"
    port: int = 8765
    ledger_path: Path = Path.home() / ".axersa" / "ledger.sqlite3"
    demo_enabled: bool = False
    webhook_secret: str | None = None
    ambient_llm_api_key: str | None = None
    ambient_llm_model: str = "gpt-6.3-astra"
    token_encryption_key: str | None = None
    data_encryption_key: str | None = None
    oura_client_id: str | None = None
    oura_client_secret: str | None = None
    oura_redirect_uri: str | None = None
    dexcom_client_id: str | None = None
    dexcom_client_secret: str | None = None
    dexcom_redirect_uri: str | None = None
    dexcom_region: str = "us"
    abbott_partner_ingress_secret: str | None = None
    garmin_partner_ingress_secret: str | None = None
    admin_password_hash: str | None = None
    session_secret: str | None = None
    cookie_secure: bool = False

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            host=os.getenv("AXERSA_HOST", "127.0.0.1"),
            port=int(os.getenv("AXERSA_PORT", "8765")),
            ledger_path=Path(
                os.path.expandvars(os.path.expanduser(
                    os.getenv("AXERSA_LEDGER_PATH", "~/.axersa/ledger.sqlite3")
                ))
            ),
            demo_enabled=_truthy(os.getenv("AXERSA_DEMO_ENABLED"), default=False),
            webhook_secret=os.getenv("AXERSA_WEBHOOK_SECRET") or None,
            ambient_llm_api_key=os.getenv("AXERSA_OPENAI_API_KEY") or None,
            ambient_llm_model=os.getenv("AXERSA_AMBIENT_MODEL", "gpt-6.3-astra"),
            token_encryption_key=os.getenv("AXERSA_TOKEN_ENCRYPTION_KEY") or None,
            data_encryption_key=os.getenv("AXERSA_DATA_ENCRYPTION_KEY") or None,
            oura_client_id=os.getenv("AXERSA_OURA_CLIENT_ID") or None,
            oura_client_secret=os.getenv("AXERSA_OURA_CLIENT_SECRET") or None,
            oura_redirect_uri=os.getenv("AXERSA_OURA_REDIRECT_URI") or None,
            dexcom_client_id=os.getenv("AXERSA_DEXCOM_CLIENT_ID") or None,
            dexcom_client_secret=os.getenv("AXERSA_DEXCOM_CLIENT_SECRET") or None,
            dexcom_redirect_uri=os.getenv("AXERSA_DEXCOM_REDIRECT_URI") or None,
            dexcom_region=os.getenv("AXERSA_DEXCOM_REGION", "us").lower(),
            abbott_partner_ingress_secret=os.getenv("AXERSA_ABBOTT_PARTNER_INGRESS_SECRET") or None,
            garmin_partner_ingress_secret=os.getenv("AXERSA_GARMIN_PARTNER_INGRESS_SECRET") or None,
            admin_password_hash=os.getenv("AXERSA_ADMIN_PASSWORD_HASH") or None,
            session_secret=os.getenv("AXERSA_SESSION_SECRET") or None,
            cookie_secure=_truthy(os.getenv("AXERSA_COOKIE_SECURE"), default=False),
        )
