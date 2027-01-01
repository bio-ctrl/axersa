# Provider access and integration matrix

This document separates code that exists from external access gates.

| Provider | Server/client implementation | Access requirement | Evidence status |
|---|---|---|---|
| Dexcom | OAuth authorization-code flow, server-only credentials, refresh-token replacement, EGV v3 normalization | Register Developer Program app; complete access review; set region and redirect URI | Mocked API tests pass when CI passes; no live app credentials or live account test recorded |
| Oura | OAuth 2.0 + PKCE, daily scope, refresh-token handling, sleep and daily-sleep sync | Register Oura API app; configure redirect URI; user grants scope; user account must have data access | Mocked API tests pass when CI passes; no live account test recorded |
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
