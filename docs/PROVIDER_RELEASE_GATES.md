# Provider Integration Release Gates

This document is an engineering checklist. It does not claim live provider approval, production readiness or clinical validation.

## Dexcom (official server-side OAuth)

**Existing:** OAuth authorization-code flow, state validation, encrypted server-side token storage, refresh handling, EGV v3 sync, unit normalization, deterministic event IDs and mocked tests.

**Not yet proven:** approved production app, live account grant, live data retrieval, revocation behavior against a vendor account, or end-to-end production operation.

### Required sequence

- [ ] Register Axersa's application in the official Dexcom Developer Program.
- [ ] Configure a vendor-approved sandbox app and exact HTTPS callback: `/api/providers/dexcom/callback`.
- [ ] Set `AXERSA_DEXCOM_CLIENT_ID`, `AXERSA_DEXCOM_CLIENT_SECRET`, `AXERSA_DEXCOM_REDIRECT_URI`, `AXERSA_DEXCOM_REGION=sandbox` and `AXERSA_TOKEN_ENCRYPTION_KEY` in server-side secrets only.
- [ ] Confirm the browser never receives the client secret or access/refresh tokens.
- [ ] Test callback state mismatch, expired state, replayed state, provider denial, missing token fields, token refresh and rotated refresh token, expired/revoked authorization, empty response, bad unit, malformed timestamp, duplicate records and partial batches.
- [ ] Verify the bounded sync window and provider freshness note.
- [ ] Complete the required Dexcom access review before using production endpoints or real accounts. Sandbox samples are synthetic and do not represent real users.
- [ ] Record evidence from a vendor-authorized live verification without placing readings, credentials or tokens in CI logs, screenshots or public issues.

**User experience:** the dashboard now restores the selected pseudonymous subject after OAuth returns and reports accepted/skipped import counts. A successful OAuth callback means credentials were saved; a successful sync means the provider response was processed. Neither implies clinical validity or real-time availability.

## Apple HealthKit (native iOS)

**Existing:** `ios/AxersaHealthKitBridge.swift` can request read authorization for selected HealthKit types and export normalized records.

**Missing:** Xcode project/app target, signed app, entitlement/usage strings, secure app-to-server pairing, authenticated upload client, on-device verification and app release process.

### Required sequence

- [ ] Create a native iOS target on a Mac and enable the HealthKit capability and required entitlement.
- [ ] Add the HealthKit usage-description text and an understandable permission explanation.
- [ ] Request only the intended read types. The current bridge does not request HealthKit write access.
- [ ] Add a server-side one-time pairing flow. Bind a short-lived single-use code to an authenticated Axersa session, subject and device; exchange it for a device-scoped credential.
- [ ] Store the device credential in iOS Keychain. Support expiry, rotation, disconnect and server-side revocation.
- [ ] Add narrowly scoped HTTPS batch-upload endpoints. Enforce subject/device binding, size/date limits, validation, replay protection, stable sample IDs, idempotency and audit records.
- [ ] Test no permission, limited history, empty samples, partial sample types, interrupted upload, retry, duplicate samples, revoked pairing, new device and app reinstall cases.
- [ ] Build/sign and verify on real supported Apple hardware. No connection badge may appear until pairing and an authenticated import succeed.

**Important platform limit:** a browser-only dashboard cannot read Apple HealthKit. The user must authorize access inside the native iOS app.

## Shared acceptance criteria

- Provider status reflects a real account/device connection, not a source label or configured secret.
- Missing observations stay missing; no synthetic values are substituted.
- Source, timestamp, unit, accepted count, skipped count and last-sync state remain traceable.
- Disconnect removes Axersa's local credentials and explains whether vendor-side permission must also be revoked.
- No health-related display is framed as diagnosis, treatment, an emergency alert or a recommendation.
- No real-user data is used in CI or design screenshots.
