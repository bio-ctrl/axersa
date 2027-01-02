# Axersa

**Personal health intelligence, starting with diabetes.**

Axersa is being built as one company with two connected routes to market: a consumer experience that helps people organize their own health information, and an underlying signal platform that connected-health products can eventually integrate. Its current engineering foundation includes a FastAPI service, a React/Vite dashboard, SQLite storage, source-attributed observations, descriptive signal summaries, explicit consent flows, optional AI-assisted text classification, and provider-specific integration paths. The platform APIs and multi-tenant enterprise product remain gated roadmap work—not shipped capabilities.

> **Important safety boundary:** Axersa is not a medical device, diagnostic service, treatment tool, medication/insulin dosing system, emergency triage service, or validated predictor of health, cognition, recovery, or readiness. The 0–100 daily number is only a data-coverage index. Signal labels and linear extrapolations are descriptive software output, not medical conclusions. Do not use Axersa to make health, medication, food, exercise, work-assignment, or emergency decisions. Use approved source devices and qualified care for those decisions.

## Product scope and current reality

| Capability | Current implementation | Verification boundary |
|---|---|---|
| Signal dashboard | FastAPI + React/Vite + Tailwind CSS + locally owned shadcn/ui components; live WebSocket updates; classic browser UI retained at `/legacy` | CI builds the React bundle and boot-smokes both dashboard routes and static assets |
| Existing telemetry | Normalized CGM and wearable observations, event provenance, descriptive analysis | Automated tests; no production sensor accuracy claim |
| Ambient context | Typed note, explicit local-storage consent, local parser, editable event list | Automated tests; note content is encrypted at rest only when a data key is configured |
| User-started voice transcription | Browser SpeechRecognition where available; explicit mic consent, Start/Stop controls, editable transcript | Browser-dependent; raw audio is not uploaded to Axersa, but the browser speech service may process audio externally |
| Dexcom | Server-side OAuth 2.0 authorization-code flow, token refresh, EGV v3 sync | Mocked API tests; live account access still requires Dexcom app registration/review, credentials, and authorized account |
| Oura | Server-side OAuth 2.0 + PKCE, token refresh, daily sleep/HRV sync | Mocked API tests; live account access still requires a registered Oura app, user grant, and available account data |
| Abbott FreeStyle Libre | Signed normalized partner-ingress endpoint | Not a direct Libre/Abbott OAuth connector; requires Abbott-authorized partner feed/relay |
| Garmin Health | Signed normalized partner-ingress endpoint | Not a direct Garmin Health API client; requires enterprise partner access and approved relay |
| Apple HealthKit | Native Swift read-bridge source under `ios/` | Not yet an Xcode-built/signed iOS app; entitlement, device test, and authenticated upload transport remain to be completed |
| Security | Optional encrypted record storage, encrypted OAuth tokens, single-admin session, CSRF/origin checks, secure-cookie and network-bind startup guards | A protective engineering baseline, not a security audit or production certification |
| Clinical evidence | Intended-use and evidence-planning documents | No clinical study or clinical validation has been performed |

Provider names and normalized source labels are not proof of live vendor connectivity. See [Provider access matrix](docs/PROVIDER_ACCESS_MATRIX.md) for exact boundaries.

## Product thesis: consumer experience + platform core

Axersa is pursuing **Option A and Option B as one architecture**:

1. **Consumer product:** start with adults managing diabetes who want glucose observations, wearable signals, and personal context organized in one understandable record. Prove repeat use and a clear reason to choose Axersa over existing device apps.
2. **Platform core:** build reusable permissioned ingestion, normalization, provenance, context, and audit capabilities so other connected-health products can integrate the same foundation.
3. **Enterprise distribution:** pursue integration partnerships and licensing only after real workflows, buyer demand, identity, consent, tenant isolation, security, and operational reliability are demonstrated.

The sequencing matters: the consumer product is the first proof surface; the underlying core is designed for reuse; a public developer API and multi-tenant enterprise product must not be enabled while the app still has single-admin authorization boundaries.

Mental-health or employee-wellbeing products are not part of Axersa's current scope. In particular, Axersa must not infer an employee's mental state from biometric or workplace telemetry, provide individual stress/readiness scores to employers, or enable employee ranking. A separate workplace product would require its own customer discovery, privacy model, evidence, and product identity.

## Local launch in Codespaces or a local development environment

Python 3.11+ and Node.js 20+ are required. Build the React dashboard once after pulling updates:

```bash
npm install --prefix web/ui
npm run build --prefix web/ui
python -m pip install -e '.[dev]'
AXERSA_DEMO_ENABLED=true python -m axersa
```

Open the forwarded port **8765** in Codespaces or visit `http://127.0.0.1:8765` locally. The React/shadcn dashboard is served at `/`; the preserved classic browser dashboard is at `/legacy`. Re-run the two npm commands after frontend source changes. Keep the forwarded Codespaces port private for development. Synthetic demo records are labeled as synthetic and must never be presented as patient, customer, or field evidence.

Run the tests:

```bash
pytest -q
```

Generate a deterministic 14-day synthetic dataset:

```bash
python scripts/simulate_user.py --days 14 --output axersa-14-day-synthetic.json
```

To ingest the synthetic records into a running local demo:

```bash
python scripts/simulate_user.py --ingest --days 14
```

## Browser voice capture

The dashboard provides a user-started speech-transcription path when the browser supports `SpeechRecognition` or `webkitSpeechRecognition`. The user must explicitly enable microphone use, press Start, press Stop, review/edit the transcript, and separately consent to storing the note. No background listening starts automatically.

Axersa does not post or persist raw audio through this feature. Browser speech recognition may use a browser/vendor transcription service outside the Axersa server; Axersa cannot guarantee on-device processing. HTTPS or localhost and browser permission are required. If voice capture is unavailable, type or paste a transcript.


## Axi companion and local model runtime

Axersa's consumer product starts with people managing Type 1 or Type 2 diabetes. The dashboard is designed around glucose history, connected context, voice journaling, device connections, and **Axi**, an original Axersa companion character. The longer-term company thesis is personal health intelligence infrastructure: a consumer experience plus a reusable signal platform for connected-health builders.

Axi has two explicit modes:

- **Offline preview:** deterministic, in-browser summaries of the currently selected Axersa signal record. This is a working UI preview, not a language model and not a clinical interpretation.
- **Local model:** an OpenAI-compatible model server reachable from the Axersa backend over loopback only. The server-side adapter reads `AXERSA_LOCAL_MODEL_BASE_URL` (default `http://127.0.0.1:8000/v1`) and optionally `AXERSA_LOCAL_MODEL_ID`. Non-loopback endpoints are rejected. There is no hosted-model fallback, no chat-history persistence, and no chat content is written to the audit ledger.

### Muse Glimmer 1.5 on supported hardware

Muse Glimmer 1.5 can be served locally through Meta's Muse Inference. On a supported host, install the runtime, pull the model, and start its local server:

```bash
uv pip install muse-inference
muse-inference pull glimmer_1_5
muse-inference serve
```

Muse Inference serves an OpenAI-compatible API at `http://127.0.0.1:8000`. Axersa detects the loaded model through `/v1/models` and sends the selected subject's reduced, descriptive signal snapshot to `/v1/chat/completions`. Keep the Muse server and Axersa backend on the same host so the loopback-only boundary remains intact.

**Hardware gate:** Meta documents Muse Inference support for Apple Silicon with macOS 26.2 or later, Linux with an NVIDIA GPU and CUDA 13.2-compatible driver, or supported AMD GPUs with ROCm 10.0. A 30B model is not appropriate to blindly download into an ordinary Codespace. Run the dashboard in Codespaces in offline-preview mode unless that environment itself meets the runtime requirements. See [Muse Inference setup](https://github.com/meta-models/muse-inference) and [Meta's local inference guide](https://dev.meta.ai/docs/muse-glimmer/muse-inference).

### Companion safety boundary

Axi is currently an informational prototype. It can organize source measurements and describe recorded fields; it must not diagnose, interpret a glucose value as safe/unsafe, provide treatment/food/exercise guidance, or recommend medication or insulin changes. The server blocks common treatment and dosing requests before model invocation, and the system prompt reinforces the same boundary. These safeguards are not a clinical safety certification. Never use preview output, model output, or synthetic demo data to make care decisions.


### First provider and rollout sequence: Oura first, web first

Axersa's first operational provider target is the Oura Cloud API v2. The current server connector requests only the `daily` scope and reads daily sleep/sleep-HRV summaries. The web dashboard and FastAPI backend are the first product surface; Codespaces is the development/demo environment, while any real provider test belongs in a secured private staging environment. Native iOS follows after the web integration is verified.

Oura requires a registered API application and explicit user authorization. Applications have a 10-user limit before Oura approval is required for wider use. Use OAuth authorization-code flow with PKCE; personal access tokens were deprecated in December 2025. The exact HTTPS callback URL must match the redirect URI registered for the app. Oura documents that sleep data may not be available until the user opens the Oura app and syncs the ring. It recommends an initial historical import followed by webhooks; Axersa currently has bounded historical sync, but **webhook subscriptions/notifications are a future implementation step**.

For the Oura pilot, keep `AXERSA_OURA_CLIENT_ID`, `AXERSA_OURA_CLIENT_SECRET`, `AXERSA_OURA_REDIRECT_URI`, and `AXERSA_TOKEN_ENCRYPTION_KEY` in server-side Codespaces Secrets or a deployment secret manager. Project developer registration and acceptance of vendor terms/agreements must be handled by an authorized adult. Never share credentials or personal health records in chat or commit them to the repository. Do not use real participant data until privacy/security controls and participant authorization are in place.

Official references: [Oura API v2](https://cloud.ouraring.com/v2/docs) · [OAuth authentication](https://cloud.ouraring.com/docs/authentication).

## Provider setup

Credentials and OAuth tokens remain on the server. Never place a provider client secret in browser JavaScript, an iOS bundle, source control, an issue, or a screenshot.

1. Generate independent server secrets with `python scripts/generate_secrets.py`.
2. Store the generated values in Codespaces Secrets or a deployment secret manager.
3. Generate an admin password hash with `python scripts/hash_password.py`.
4. Register the relevant provider developer app and enter its client ID, client secret, and exact callback URL in the server environment.
5. Restart the application and use the Provider Connections section in the dashboard.

The OAuth integrations request only the data scopes presently needed. Dexcom and Oura have rotating/single-use refresh-token handling. Disconnect deletes Axersa's local token bundle; it may not revoke the vendor-side authorization, so users must also check the provider account's connected-app settings.

Abbott and Garmin are intentionally partner-relay interfaces only. A configured shared secret means the relay endpoint is enabled; it does not mean the vendor approved Axersa or an account is connected.

Apple HealthKit requires a separate iOS app target. See [iOS bridge setup](ios/README.md). The Swift reader source has not been built or tested on a signed iOS device in this repository.

## API surface

### Core and legacy telemetry

- `GET /api/health`, `GET /api/config`, `GET /api/state`, `GET /api/fleet`
- `GET /api/timeline?subject_id=<id>`
- `GET /api/ledger`, `GET /api/ledger/verify`
- `POST /api/ingest/cgm/{provider}` — normalized, signed CGM ingress
- `POST /api/ingest/wearable` — normalized, signed wearable ingress
- `POST /api/demo/start`, `POST /api/demo/stop` — opt-in synthetic stream
- `WS /ws/live` — live dashboard snapshots

### Context and coverage

- `POST /api/metabolic/glucose`
- `POST /api/metabolic/biometrics`
- `POST /api/ambient/events` — explicit consent required; remote AI processing is a separate per-event opt-in
- `GET /api/ambient/events?subject_id=<id>`
- `GET /api/ambient/config`
- `GET /api/metabolic/score?subject_id=<id>&score_date=YYYY-MM-DD`
- `GET /api/metabolic/explanation?subject_id=<id>`

### Provider and access control

- `GET /api/providers/config?subject_id=<id>`
- `GET /api/providers/{dexcom|oura}/connect?subject_id=<id>`
- `GET /api/providers/{dexcom|oura}/callback`
- `POST /api/providers/{dexcom|oura}/sync?subject_id=<id>&start_date=YYYY-MM-DD&end_date=YYYY-MM-DD`
- `DELETE /api/providers/{dexcom|oura}?subject_id=<id>`
- `POST /api/providers/abbott/partner-ingest` — HMAC-signed partner feed
- `POST /api/providers/garmin/partner-ingest` — authorized relay token
- `GET /api/auth/status`, `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout`

## Security and deployment modes

The default is loopback-only development. Optional Fernet encryption protects new glucose values, daily biometric values, ambient note bodies, daily score details, and new audit payloads. Provider OAuth token bundles use a separate encryption key.

A non-loopback bind fails closed unless admin authentication, secure cookies, encrypted storage, and an ingestion HMAC secret are configured. It also refuses a database containing legacy plaintext audit or health/context records. Existing audit events are not silently rewritten because modifying historical payloads would invalidate their hash chain. Start a new encrypted database for a clean remote test, or design a reviewed offline migration.

The admin gate is single-admin only. It is not an identity provider, multi-tenant permission system, or distributed session service. Put a TLS-terminating trusted reverse proxy/API gateway in front of a network deployment and configure body-size limits, distributed rate limiting, monitoring, backups, and incident handling.

See [Security and deployment boundary](docs/SECURITY_AND_DEPLOYMENT.md).

## Score and AI semantics

The daily 0–100 display is a transparent four-part data-coverage index: glucose sample coverage, biometric-field coverage, context-category coverage, and spread of observations across the day. It does not evaluate whether physiological values are good or bad and is not a health score.

Ambient parsing uses local rules by default. Optional Structured Outputs requires `AXERSA_OPENAI_API_KEY`, a configured model, and a per-note `allow_external_processing: true` flag. If the remote call fails, local fallback is used and the event is flagged for review. This feature extracts text facts only; it must not provide medical recommendations.

## Clinical, privacy, and production boundaries

No clinical validation, prospective human-subject study, device accuracy study, HIPAA assessment, BAA review, penetration test, independent security audit, production load test, or disaster-recovery exercise is claimed as completed. See [Clinical evidence plan](validation/CLINICAL_EVIDENCE_PLAN.md) and [Evidence matrix](validation/EVIDENCE_MATRIX.md).

This is a tested engineering prototype and product foundation—not a finished medical or enterprise platform.
