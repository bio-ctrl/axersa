"""Provider-neutral ingestion adapters and webhook authentication."""

from __future__ import annotations

import hashlib
import hmac

from pydantic import ValidationError

from axersa.models import CGMReading, WearableReading


SUPPORTED_CGM_PROVIDERS = {"dexcom", "abbott", "custom"}


def verify_webhook_signature(raw_body: bytes, signature: str | None, secret: str | None) -> bool:
    """Verify X-Axersa-Signature: sha256=<hex>; fail closed when a secret is configured."""
    if not secret:
        return True
    if not signature or not signature.startswith("sha256="):
        return False
    supplied = signature.removeprefix("sha256=").strip()
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(supplied, expected)


def parse_cgm_payload(provider: str, raw_body: bytes) -> tuple[CGMReading, str]:
    provider = provider.lower()
    if provider not in SUPPORTED_CGM_PROVIDERS:
        raise ValueError(f"unsupported CGM adapter: {provider}")
    reading = CGMReading.model_validate_json(raw_body)
    return reading, provider


def parse_wearable_payload(raw_body: bytes) -> WearableReading:
    return WearableReading.model_validate_json(raw_body)


__all__ = [
    "SUPPORTED_CGM_PROVIDERS",
    "ValidationError",
    "parse_cgm_payload",
    "parse_wearable_payload",
    "verify_webhook_signature",
]
