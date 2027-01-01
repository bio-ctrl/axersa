# Provider access and integration matrix

This document separates code that exists from external access gates.

| Provider | Server/client implementation | Access requirement | Evidence status |
|---|---|---|---|
| Dexcom | OAuth authorization-code flow, server-only credentials, refresh-token replacement, EGV v3 normalization | Register Developer Program app; complete access review; set region and redirect URI | Mocked API tests pass when CI passes; no live app credentials or live account test recorded |
| Oura | **First operational provider target.** OAuth 2.0 authorization-code + S256 PKCE, daily scope, single-use refresh-token replacement, paginated sleep/daily-sleep sync | Registered Oura API app; exact HTTPS redirect URI; explicit user grant; Oura approval required beyond the 10-user application limit | Mocked API tests pass; no live app/account connection or webhook verification recorded |
| Abbott Libre | HMAC-signed normalized partner relay only | Prior Abbott authorization/whitelisting and a partner relay | No direct public OAuth or vendor endpoint implementation claimed |
| Garmin Health | Bearer-secret normalized partner relay only | Garmin Health API enterprise/partner approval and approved relay | No direct Garmin Health API client implementation claimed |
| Apple HealthKit | Native Swift reader source; per-data-type HealthKit read permission | Xcode iOS target, HealthKit entitlement, purpose string, Apple signing and on-device test | Source added; Xcode build and device permissions not yet verified |

## Operational details

- Provider credentials are configured only in the server environment.
- Provider tokens are encrypted at rest using `AXERSA_TOKEN_ENCRYPTION_KEY`.
- PKCE verifier material and one-use OAuth state are stored server-side; OAuth state is hashed and expires.
- Dexcom sync is limited to a maximum 30-calendar-day query window. Provider records can lag behind the source device/app; the application does not claim real-time availability.
- Dexcom records with an unsupported/unknown unit are skipped rather than interpreted as mg/dL. mmol/L values are converted to mg/dL, and provider-record event IDs are deterministic for replay safety.
- OAuth refresh is serialized within one application process. Multi-worker/multi-instance deployments still require a distributed per-account refresh lock.
- Oura sync reads only the `daily` scope currently requested. It does not request personal, heartrate, workout, or other scopes.
- Oura's lowest-heart-rate field is deliberately not relabeled as resting heart rate. Multiple sleep periods for a day are combined for duration and HRV coverage.
- Oura refresh tokens are single-use. As with Dexcom, refresh is serialized only within one process.
- No provider adapter is allowed to invent values when a field is missing. Missing source measurements stay missing.
- Disconnect deletes Axersa's local token bundle. It is not necessarily a vendor-side authorization revocation.
- All real-world provider tests remain pending until approved credentials and an authorized test account are supplied by the provider.


## Oura-first rollout notes — 2027-01-01

- **Scope discipline:** Axersa requests only `daily`. The current connector consumes the `sleep` and `daily_sleep` v2 collections; it does not currently request or ingest Oura email, personal profile, workout, or time-series heartrate scopes.
- **OAuth:** The current authorization flow sends an S256 PKCE challenge and uses the original verifier during code exchange. Refresh tokens are single-use and must be replaced after each successful refresh.
- **Application access:** Oura's current documentation requires a registered API application and notes a 10-user limit before approval is required for a wider release. Personal access tokens were deprecated in December 2025; use OAuth.
- **Data freshness:** Sleep, readiness, and sleep-time values may only become available after a user opens the Oura app and syncs the ring. Do not present this connector as real-time.
- **Ongoing updates:** Oura recommends one initial historical fetch followed by webhook subscriptions. Axersa currently implements bounded manual historical sync only. Webhook subscription lifecycle, inbound verification, retries, idempotency, delete/tombstone handling, and reconciliation are queued work.
- **Live test:** Use an authorized test account only after app credentials, redirect URI, explicit consent, privacy controls, and applicable vendor approval are in place. Do not store credentials in source control or share account data in issue threads.

Official references: [Oura API v2](https://cloud.ouraring.com/v2/docs) and [Oura OAuth authentication](https://cloud.ouraring.com/docs/authentication).
