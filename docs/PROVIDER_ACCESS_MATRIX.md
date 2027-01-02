# Provider access and integration matrix

This document separates code that exists from external access gates.

| Provider | Server/client implementation | Access requirement | Evidence status |
|---|---|---|---|
| Dexcom | Server-side OAuth authorization-code flow, refresh-token replacement, EGV v3 normalization and bounded historical sync | Register a Developer Program app; configure exact HTTPS redirect URI and server-side credentials; pass sandbox and vendor access review | Mocked OAuth/sync tests exist; no live vendor credential, approved account or live sync has been verified |
| Oura | **First operational provider target.** OAuth 2.0 authorization-code + S256 PKCE, daily scope, single-use refresh-token replacement, paginated sleep/daily-sleep sync | Registered Oura API app; exact HTTPS redirect URI; explicit user grant; Oura approval required beyond the 10-user application limit | Mocked API tests pass; no live app/account connection or webhook verification recorded |
| Abbott Libre | HMAC-signed normalized partner relay only | Prior Abbott authorization/whitelisting and a partner relay | No direct public OAuth or vendor endpoint implementation claimed |
| Garmin Health | Bearer-secret normalized partner relay only | Garmin Health API enterprise/partner approval and approved relay | No direct Garmin Health API client implementation claimed |
| Apple HealthKit | Swift read/export bridge source only; requests per-type read authorization and does not request HealthKit write access | Create and sign an iOS app target, enable HealthKit entitlement, declare usage description, build on macOS, test permission states on device, then add a secure authenticated upload/pairing flow | Not operational: no Xcode project, signed app, device test, pairing service or upload client exists in this repository |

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


## Dexcom and Apple release gates — 2027-01-02

### Dexcom: web OAuth, server-side token custody

The current web connection path is implemented, but only mock-tested. The Connect action sends the browser to Dexcom's authorization endpoint; Axersa exchanges the returned code on the server, stores encrypted tokens, refreshes expiring credentials, and syncs EGV records through the official v3 endpoint. Client secrets and provider tokens must never enter browser code.

Required external sequence:

1. Register an Axersa application through the Dexcom Developer Program and use the official sandbox first.
2. Put the client ID, client secret, region and exact HTTPS callback URI in server-side deployment secrets. Keep `AXERSA_TOKEN_ENCRYPTION_KEY` separate from the data-encryption key.
3. Verify the full callback flow against the sandbox: state mismatch, expired/replayed state, token exchange, refresh-token rotation, revoked authorization, empty results, unsupported units, duplicate imports, and partial failures.
4. Complete Dexcom's access review for the intended use. Sandbox access is not production access. Limited and Full Access are separate vendor gates.
5. Only after approved credentials exist, run a consented live-account verification and record source timestamps, accepted/skipped counts, token-refresh behavior, and disconnect behavior without copying glucose values or credentials into logs or tickets.

Current software limits: sync is manually initiated for a bounded 30-calendar-day request; the dashboard currently asks for the recent seven-day window. Provider data may be delayed. This is not a real-time alerting path. The recent-data UI now reports API accepted/skipped counts; those counts confirm ingestion handling, not data accuracy or clinical usefulness.

### Apple Health: native iOS app plus authenticated upload

The Swift bridge can request read access to selected HealthKit sample types and export normalized records. A browser cannot request HealthKit permissions. The bridge is not an iOS application and is not yet connected to an authenticated Axersa upload endpoint.

Required engineering sequence:

1. Create an Xcode iOS target on a Mac, enable the HealthKit capability/entitlement, add the required HealthKit usage-description strings, and implement the permission explanation and per-type read request.
2. Keep the read-only scope narrow: blood glucose, HRV SDNN, resting heart rate and sleep analysis only where those types are supported and authorized. Never request HealthKit write access for this bridge.
3. Add a server-issued, one-time pairing flow initiated from an authenticated Axersa session. The pairing code must expire quickly and be single-use. Exchange it for a device-scoped upload credential; store that credential in the iOS Keychain, support rotation/revocation, and do not embed any server or provider client secret in the app.
4. Upload only over HTTPS to a narrowly scoped endpoint. Enforce subject/device binding, payload-size limits, date-window limits, replay-safe sample identifiers, idempotency, and audit metadata. Do not trust a client-supplied subject ID without checking its server-side pairing association.
5. Compile and sign the app, test on supported Apple hardware, verify permission-denied/limited-history/empty-data cases, test interrupted uploads and duplicate retries, and prove disconnect/revocation behavior.
6. Only label Apple Health connected after device pairing and a successful authenticated upload—not merely after a local HealthKit permission prompt.

The bridge now derives glucose event IDs from HealthKit's stable sample UUID, so repeating the same export does not create a new random Axersa event ID for the same HealthKit sample. This source change still requires an Xcode build and device verification.


### Refresh-token reliability follow-up

The integration now requires the token endpoint to return a replacement refresh token; it will not silently keep a single-use token after a refresh. If a refresh fails with an invalid/unauthorized token, or the provider fails to return a replacement, the locally stored token bundle is removed and the connection must be re-authorized. A data request that returns HTTP 401 triggers one serialized refresh-and-retry attempt. The retry is bounded to one attempt to avoid loops. Automated tests cover a stale access-token 401 and missing refresh-token replacement. These tests still use mocked HTTP responses.
