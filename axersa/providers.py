"""Official OAuth integrations for Dexcom API v3 and Oura Cloud API v2.

Credentials and tokens remain server-side. Provider access/approval is external:
this code does not create Dexcom partner status or an Oura API application.
"""
from __future__ import annotations

import hashlib
import json
import secrets
import threading
import time
from datetime import date, datetime, time as day_time, timedelta, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

from axersa.ambient_models import BiometricSummary, GlucoseReading
from axersa.config import Settings
from axersa.provider_store import ProviderStore
from axersa.service import AxersaService, DuplicateEventError
from axersa.ambient_store import AmbientStore
from axersa.ledger import AuditLedger


class ProviderIntegrationError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


DEXCOM_BASES = {
    "us": "https://api.dexcom.com",
    "eu": "https://api.dexcom.eu",
    "jp": "https://api.dexcom.jp",
    "sandbox": "https://sandbox-api.dexcom.com",
}
OURA_AUTHORIZE_URL = "https://cloud.ouraring.com/oauth/authorize"
OURA_TOKEN_URL = "https://api.ouraring.com/oauth/token"
OURA_API_BASE = "https://api.ouraring.com"
OURA_SCOPES = ["daily"]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso_date_time(value: date, end: bool = False) -> str:
    stamp = datetime.combine(value, day_time.max if end else day_time.min, tzinfo=timezone.utc)
    return stamp.isoformat().replace("+00:00", "Z")


def _http_json(url: str, *, method: str = "GET", headers: dict[str, str] | None = None,
               form: dict[str, str] | None = None, timeout: float = 20.0) -> dict[str, Any]:
    payload = urlencode(form).encode("utf-8") if form is not None else None
    request_headers = {"Accept": "application/json", "User-Agent": "Axersa/0.2.0"}
    if headers:
        request_headers.update(headers)
    if form is not None:
        request_headers["Content-Type"] = "application/x-www-form-urlencoded"
    request = Request(url, data=payload, headers=request_headers, method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            raise ProviderIntegrationError("provider response exceeded the 8 MiB safety limit")
        parsed = json.loads(raw.decode("utf-8"))
    except HTTPError as exc:
        # Do not include provider response bodies: they can contain account data.
        raise ProviderIntegrationError(
            f"provider returned HTTP {exc.code}", status_code=exc.code
        ) from exc
    except (URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError, OSError) as exc:
        raise ProviderIntegrationError("provider request failed") from exc
    if not isinstance(parsed, dict):
        raise ProviderIntegrationError("provider response was not a JSON object")
    return parsed


def _pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    import base64
    import hashlib
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode("ascii")).digest()
    ).decode("ascii").rstrip("=")
    return verifier, challenge


class ProviderIntegrationService:
    def __init__(
        self,
        settings: Settings,
        token_store: ProviderStore,
        ambient_store: AmbientStore,
        service: AxersaService,
        ledger: AuditLedger,
    ):
        self.settings = settings
        self.token_store = token_store
        self.ambient_store = ambient_store
        self.service = service
        self.ledger = ledger
        # In-process serialization avoids two concurrent requests consuming the same
        # rotating refresh token. Distributed deployments still need a shared lock.
        self._refresh_lock = threading.RLock()

    def _provider_config(self, provider: str) -> dict[str, Any]:
        if provider == "dexcom":
            required = (
                self.settings.dexcom_client_id,
                self.settings.dexcom_client_secret,
                self.settings.dexcom_redirect_uri,
            )
            if not all(required):
                raise ProviderIntegrationError("Dexcom app credentials and redirect URI are not configured")
            region = self.settings.dexcom_region
            if region not in DEXCOM_BASES:
                raise ProviderIntegrationError("AXERSA_DEXCOM_REGION must be us, eu, jp, or sandbox")
            return {
                "client_id": self.settings.dexcom_client_id,
                "client_secret": self.settings.dexcom_client_secret,
                "redirect_uri": self.settings.dexcom_redirect_uri,
                "base_url": DEXCOM_BASES[region],
                "authorize_url": DEXCOM_BASES[region] + "/v3/oauth2/login",
                "token_url": DEXCOM_BASES[region] + "/v3/oauth2/token",
                "scopes": ["offline_access"],
            }
        if provider == "oura":
            required = (
                self.settings.oura_client_id,
                self.settings.oura_client_secret,
                self.settings.oura_redirect_uri,
            )
            if not all(required):
                raise ProviderIntegrationError("Oura API app credentials and redirect URI are not configured")
            return {
                "client_id": self.settings.oura_client_id,
                "client_secret": self.settings.oura_client_secret,
                "redirect_uri": self.settings.oura_redirect_uri,
                "base_url": OURA_API_BASE,
                "authorize_url": OURA_AUTHORIZE_URL,
                "token_url": OURA_TOKEN_URL,
                "scopes": OURA_SCOPES,
            }
        raise ProviderIntegrationError("unsupported OAuth provider")

    def start_connect(self, provider: str, subject_id: str) -> str:
        if not subject_id or len(subject_id) > 80:
            raise ProviderIntegrationError("a valid subject_id is required")
        config = self._provider_config(provider)
        state = secrets.token_urlsafe(32)
        verifier = None
        params = {
            "client_id": config["client_id"],
            "redirect_uri": config["redirect_uri"],
            "response_type": "code",
            "scope": " ".join(config["scopes"]),
            "state": state,
        }
        if provider == "oura":
            verifier, challenge = _pkce_pair()
            params["code_challenge"] = challenge
            params["code_challenge_method"] = "S256"
        self.token_store.save_oauth_state(state, provider, subject_id, verifier)
        return config["authorize_url"] + "?" + urlencode(params)

    def finish_connect(self, provider: str, code: str, state: str) -> dict[str, Any]:
        if not code or not state:
            raise ProviderIntegrationError("authorization code and state are required")
        context = self.token_store.consume_oauth_state(state, provider)
        if not context:
            raise ProviderIntegrationError("OAuth state is invalid, expired, or already used")
        config = self._provider_config(provider)
        form = {
            "grant_type": "authorization_code",
            "code": code,
            "client_id": config["client_id"],
            "client_secret": config["client_secret"],
            "redirect_uri": config["redirect_uri"],
        }
        if provider == "oura" and context["verifier"]:
            form["code_verifier"] = context["verifier"]
        token_payload = _http_json(config["token_url"], method="POST", form=form)
        bundle = self._token_bundle(token_payload)
        self.token_store.save_tokens(provider, context["subject_id"], bundle, config["scopes"])
        self.ledger.append(
            "provider.connected",
            {"provider": provider, "scopes": config["scopes"], "token_storage": "fernet_encrypted"},
            subject_id=context["subject_id"],
            source="axersa.provider_oauth",
        )
        return {"provider": provider, "subject_id": context["subject_id"], "scopes": config["scopes"]}

    @staticmethod
    def _token_bundle(payload: dict[str, Any]) -> dict[str, Any]:
        access_token = payload.get("access_token")
        refresh_token = payload.get("refresh_token")
        if not isinstance(access_token, str) or not access_token:
            raise ProviderIntegrationError("token endpoint did not return an access token")
        if not isinstance(refresh_token, str) or not refresh_token:
            raise ProviderIntegrationError("token endpoint did not return a replacement refresh token")
        expires = payload.get("expires_in", 3600)
        try:
            expires_at = int(time.time()) + max(60, int(expires))
        except (TypeError, ValueError):
            expires_at = int(time.time()) + 3600
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_at": expires_at,
            "token_type": str(payload.get("token_type") or "Bearer"),
        }

    def _access_token(
        self,
        provider: str,
        subject_id: str,
        *,
        force_refresh: bool = False,
        rejected_access_token: str | None = None,
    ) -> tuple[str, str]:
        config = self._provider_config(provider)
        with self._refresh_lock:
            # Re-read after acquiring the lock: another request may have refreshed
            # while this request was waiting. Do not rotate a token twice.
            bundle = self.token_store.get_tokens(provider, subject_id)
            if not bundle:
                raise ProviderIntegrationError("provider is not connected for this subject")
            current_access = str(bundle.get("access_token") or "")
            expires_at = int(bundle.get("expires_at") or 0)
            now = int(time.time())
            if (
                rejected_access_token
                and current_access != rejected_access_token
                and expires_at > now + 90
            ):
                return current_access, str(config["base_url"])

            if force_refresh or expires_at <= now + 90:
                refresh_token = bundle.get("refresh_token")
                if not refresh_token:
                    self.token_store.delete_tokens(provider, subject_id)
                    raise ProviderIntegrationError(
                        "provider authorization expired; reconnect the account"
                    )
                form = {
                    "grant_type": "refresh_token",
                    "refresh_token": str(refresh_token),
                    "client_id": config["client_id"],
                    "client_secret": config["client_secret"],
                }
                try:
                    payload = _http_json(config["token_url"], method="POST", form=form)
                except ProviderIntegrationError as exc:
                    if exc.status_code in {400, 401}:
                        self.token_store.delete_tokens(provider, subject_id)
                        raise ProviderIntegrationError(
                            "provider refresh token is no longer valid; reconnect the account"
                        ) from exc
                    raise
                try:
                    bundle = self._token_bundle(payload)
                except ProviderIntegrationError as exc:
                    # These providers use rotating single-use refresh tokens. Reusing
                    # the old value after a successful refresh response is unsafe.
                    self.token_store.delete_tokens(provider, subject_id)
                    raise ProviderIntegrationError(
                        "provider did not return a replacement refresh token; reconnect the account"
                    ) from exc
                self.token_store.save_tokens(provider, subject_id, bundle, config["scopes"])
            return str(bundle["access_token"]), str(config["base_url"])

    def _get_provider_data(self, provider: str, subject_id: str, endpoint: str,
                           params: dict[str, str]) -> dict[str, Any]:
        token, base_url = self._access_token(provider, subject_id)
        query = urlencode(params)
        url = base_url + endpoint + ("?" + query if query else "")
        headers = {"Authorization": "Bearer " + token, "User-Agent": "Axersa/0.2.0"}
        try:
            return _http_json(url, headers=headers)
        except ProviderIntegrationError as exc:
            if exc.status_code != 401:
                raise
            # Dexcom explicitly instructs clients to refresh after a data-request 401.
            # Retry once; a second failure surfaces to the caller without a loop.
            token, base_url = self._access_token(
                provider,
                subject_id,
                force_refresh=True,
                rejected_access_token=token,
            )
            retry_url = base_url + endpoint + ("?" + query if query else "")
            retry_headers = {
                "Authorization": "Bearer " + token,
                "User-Agent": "Axersa/0.2.0",
            }
            return _http_json(retry_url, headers=retry_headers)

    def sync(self, provider: str, subject_id: str, start_date: date, end_date: date) -> dict[str, Any]:
        if start_date > end_date:
            raise ProviderIntegrationError("start_date must be on or before end_date")
        if (end_date - start_date).days > 29:
            raise ProviderIntegrationError("sync window is limited to 30 calendar days per request")
        if provider == "dexcom":
            return self._sync_dexcom(subject_id, start_date, end_date)
        if provider == "oura":
            return self._sync_oura(subject_id, start_date, end_date)
        raise ProviderIntegrationError("unsupported OAuth provider")

    def _sync_dexcom(self, subject_id: str, start_date: date, end_date: date) -> dict[str, Any]:
        # Dexcom specifies startDate inclusive/endDate exclusive; use the day after the selected end.
        exclusive_end = end_date + timedelta(days=1)
        response = self._get_provider_data(
            "dexcom", subject_id, "/v3/users/self/egvs",
            {"startDate": _iso_date_time(start_date), "endDate": _iso_date_time(exclusive_end)},
        )
        records = response.get("records") or response.get("egvs") or []
        if not isinstance(records, list):
            raise ProviderIntegrationError("Dexcom EGV response did not contain a record list")
        accepted = 0
        skipped = 0
        for row in records:
            if not isinstance(row, dict):
                skipped += 1
                continue
            value = row.get("value")
            stamp = row.get("systemTime") or row.get("displayTime")
            unit = str(row.get("unit") or "").strip().lower().replace(" ", "")
            if value is None or not stamp or unit not in {"mg/dl", "mmol/l"}:
                skipped += 1
                continue
            try:
                numeric_value = float(value)
                glucose_mg_dl = numeric_value * 18.0182 if unit == "mmol/l" else numeric_value
                parsed_stamp = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
                if parsed_stamp.tzinfo is None:
                    # Dexcom receiver timestamps may omit an offset; systemTime is UTC.
                    parsed_stamp = parsed_stamp.replace(tzinfo=timezone.utc)
                event_identity = str(
                    row.get("id")
                    or f"{stamp}|{numeric_value}|{row.get('displayTime') or ''}"
                )
                event_id = "dexcom-" + hashlib.sha256(event_identity.encode("utf-8")).hexdigest()[:32]
                reading = GlucoseReading(
                    event_id=event_id,
                    subject_id=subject_id,
                    timestamp=parsed_stamp,
                    glucose_mg_dl=glucose_mg_dl,
                    trend_arrow=str(row.get("trend")) if row.get("trend") is not None else None,
                    source="dexcom",
                )
                payload = reading.model_dump(mode="json")
                payload["trend"] = payload.pop("trend_arrow")
                try:
                    self.service.ingest_cgm(payload, "dexcom")
                    accepted += 1
                except DuplicateEventError:
                    # A repeated provider record is idempotent; do not duplicate it.
                    skipped += 1
            except (ValueError, TypeError, OverflowError):
                skipped += 1
        self.ledger.append(
            "provider.sync.completed",
            {"provider": "dexcom", "accepted": accepted, "skipped": skipped,
             "window_start": start_date.isoformat(), "window_end": end_date.isoformat(),
             "source_scope": "provider_user_authorized"},
            subject_id=subject_id,
            source="axersa.provider_sync",
        )
        return {
            "provider": "dexcom",
            "accepted": accepted,
            "skipped": skipped,
            "availability_note": (
                "Dexcom documents an approximate one-hour US mobile-app upload delay "
                "(three hours outside the US). Recent values may not yet be available."
            ),
        }

    def _oura_records(self, subject_id: str, endpoint: str, start_date: date,
                      end_date: date) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        next_token: str | None = None
        for page in range(20):
            params = {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()}
            if next_token:
                params["next_token"] = next_token
            payload = self._get_provider_data("oura", subject_id, endpoint, params)
            batch = payload.get("data") or []
            if not isinstance(batch, list):
                raise ProviderIntegrationError("Oura response did not contain a data list")
            records.extend(item for item in batch if isinstance(item, dict))
            next_token = payload.get("next_token")
            if not next_token:
                return records
        if next_token:
            raise ProviderIntegrationError(
                "Oura returned more than 20 pages; narrow the requested date range"
            )
        return records

    def _sync_oura(self, subject_id: str, start_date: date, end_date: date) -> dict[str, Any]:
        sleep = self._oura_records(
            subject_id, "/v2/usercollection/sleep", start_date, end_date
        )
        daily_sleep = self._oura_records(
            subject_id, "/v2/usercollection/daily_sleep", start_date, end_date
        )
        by_day: dict[str, dict[str, Any]] = {}
        for row in sleep:
            day = row.get("day") or str(row.get("bedtime_end") or "")[:10]
            if not day:
                continue
            target = by_day.setdefault(
                day, {"_hrv_weighted_total": 0.0, "_hrv_weight_total": 0.0, "_sleep_seconds": 0.0}
            )
            try:
                hrv_value = row.get("average_hrv")
                sleep_seconds = float(row.get("total_sleep_duration") or 0)
                if hrv_value is not None:
                    hrv_numeric = float(hrv_value)
                    weight = sleep_seconds if sleep_seconds > 0 else 1.0
                    target["_hrv_weighted_total"] += hrv_numeric * weight
                    target["_hrv_weight_total"] += weight
                if sleep_seconds > 0:
                    target["_sleep_seconds"] += sleep_seconds
            except (TypeError, ValueError, OverflowError):
                continue
        for metrics in by_day.values():
            if metrics["_hrv_weight_total"] > 0:
                metrics["hrv_ms"] = (
                    metrics["_hrv_weighted_total"] / metrics["_hrv_weight_total"]
                )
            if metrics["_sleep_seconds"] > 0:
                metrics["sleep_minutes"] = int(round(metrics["_sleep_seconds"] / 60))
            metrics.pop("_hrv_weighted_total", None)
            metrics.pop("_hrv_weight_total", None)
            metrics.pop("_sleep_seconds", None)
        for row in daily_sleep:
            day = row.get("day")
            if not day:
                continue
            target = by_day.setdefault(str(day), {})
            if row.get("score") is not None:
                target["sleep_score"] = row["score"]

        accepted = 0
        skipped = 0
        for day_text, metrics in sorted(by_day.items()):
            try:
                day = date.fromisoformat(day_text)
                summary = BiometricSummary(
                    subject_id=subject_id,
                    summary_date=day,
                    hrv_ms=metrics.get("hrv_ms"),
                    resting_heart_rate_bpm=metrics.get("resting_heart_rate_bpm"),
                    sleep_score=metrics.get("sleep_score"),
                    sleep_minutes=metrics.get("sleep_minutes"),
                    source="oura",
                )
                saved = self.ambient_store.record_biometrics(summary)
                stable_event_id = "oura-" + hashlib.sha256(
                    (subject_id + "|" + day.isoformat()).encode("utf-8")
                ).hexdigest()[:32]
                try:
                    self.service.ingest_wearable({
                    "event_id": stable_event_id,
                    "subject_id": subject_id,
                    "timestamp": datetime.combine(day, day_time.max, tzinfo=timezone.utc).isoformat(),
                    "source": "oura",
                    "hrv_ms": saved.get("hrv_ms"),
                    "resting_heart_rate_bpm": saved.get("resting_heart_rate_bpm"),
                    "sleep_minutes": saved.get("sleep_minutes"),
                    })
                    accepted += 1
                except DuplicateEventError:
                    # Daily Oura summaries are upserted; avoid duplicate audit records on resync.
                    skipped += 1
            except (ValueError, TypeError):
                skipped += 1
        self.ledger.append(
            "provider.sync.completed",
            {"provider": "oura", "accepted_daily_summaries": accepted, "skipped": skipped,
             "window_start": start_date.isoformat(), "window_end": end_date.isoformat()},
            subject_id=subject_id,
            source="axersa.provider_sync",
        )
        return {"provider": "oura", "accepted_daily_summaries": accepted, "skipped": skipped}

    def disconnect(self, provider: str, subject_id: str) -> bool:
        removed = self.token_store.delete_tokens(provider, subject_id)
        if removed:
            self.ledger.append(
                "provider.disconnected",
                {"provider": provider, "token_bundle_deleted": True},
                subject_id=subject_id,
                source="axersa.provider_oauth",
            )
        return removed
