# Axersa — Project Status

**Last updated:** 2027-01-01  
**Repository:** [bio-ctrl/axersa](https://github.com/bio-ctrl/axersa)  
**Default branch:** `main`  
**Current verified HEAD:** `534f4b66ddf798232128b8c8d43ae16878dd3930`

---

## Mission

Axersa is a local-first, hardware-agnostic biometric telemetry and signal-observation platform. The current software foundation accepts normalized glucose and wearable measurements, stores source-attributed events in a hash-chained SQLite ledger, computes transparent descriptive trends, and streams updates to a custom command dashboard.

The platform is an engineering prototype and demo foundation. It is **not** a medical device, diagnostic service, treatment tool, validated cognitive/readiness predictor, or fitness-for-duty system.

## Current implementation

| Area | Current state | Evidence / notes |
|---|---|---|
| FastAPI application | Implemented | `axersa/api.py`; local service binds to `127.0.0.1:8765` by default |
| Normalized CGM ingestion | Implemented | `POST /api/ingest/cgm/{provider}`; accepted adapter labels: `dexcom`, `abbott`, `custom` |
| Wearable ingestion | Implemented | `POST /api/ingest/wearable`; heart rate, HRV, resting heart rate, sleep duration, optional strain |
| Webhook signature verification | Implemented | Optional HMAC-SHA256 using `AXERSA_WEBHOOK_SECRET` and `X-Axersa-Signature` |
| Signal analysis | Implemented | Deterministic glucose slope, coefficient of variation, reference-band sample percentage, HRV delta, resting HR, sleep interval, and linear extrapolation |
| Descriptive state labels | Implemented | `INSUFFICIENT_DATA`, `GLUCOSE_RISING`, `RECOVERY_SIGNAL_GAP`, `STABLE_SIGNALS` |
| Audit ledger | Implemented | SQLite at `~/.axersa/ledger.sqlite3`; canonical JSON and SHA-256 hash chaining; UPDATE/DELETE guards |
| Informational dispatcher | Implemented | Emits auditable state-transition events for the local command surface; does not operate medical devices |
| WebSocket stream | Implemented | `/ws/live` broadcasts snapshots to connected clients |
| Command UI | Implemented | `web/index.html`, `web/styles.css`, `web/app.js`; signal core, charts, pseudonymous fleet view, event feed, ledger inspector |
| Synthetic demo generator | Implemented | Explicitly labeled `DEMO — SYNTHETIC SIGNALS`; opt-in with `AXERSA_DEMO_ENABLED=true` |
| Automated tests | Implemented and CI-verified | 21 tests passed in GitHub Actions run 53119799196 |
| Server boot smoke test | CI-verified | Passed in GitHub Actions run 53119799196 |

## Verification record

### Confirmed on 2027-01-01

- Initial application build committed to `main`: `a18124ba69080e08ce433a0690de7d070c1ec716`.
- CI caught an API exception-ordering defect in malformed CGM payload handling (the validation exception was initially being treated as a generic `ValueError`).
- Corrective commit: `534f4b66ddf798232128b8c8d43ae16878dd3930`.
- GitHub Actions workflow run [53119799196](https://github.com/bio-ctrl/axersa/actions/runs/53119799196) completed with conclusion `success`.
- `pytest`: **21 passed**.
- `boot-smoke`: **passed**; CI started the FastAPI server and checked the dashboard, health endpoint, and ledger verification endpoint.

These results establish the CI state for the named commit and workflow run. They do not establish third-party provider connectivity, clinical validity, security certification, or production readiness.

## Run locally

```bash
python -m pip install -e '.[dev]'
AXERSA_DEMO_ENABLED=true python -m axersa
```

Open `http://127.0.0.1:8765`.

Run tests:

```bash
pytest -q
```

## API surface

- `GET /api/health` — application and ledger status.
- `GET /api/config` — demo availability and adapter labels.
- `GET /api/state` — current descriptive signal snapshots.
- `GET /api/fleet` — pseudonymous fleet summary.
- `GET /api/timeline?subject_id=<id>` — recent glucose and HRV points plus simple extrapolation.
- `GET /api/ledger` — recent audit events.
- `GET /api/ledger/verify` — recompute the audit hash chain.
- `POST /api/ingest/cgm/{provider}` — normalized CGM observation.
- `POST /api/ingest/wearable` — normalized wearable observation.
- `POST /api/demo/start` / `POST /api/demo/stop` — opt-in local synthetic demo stream.
- `WS /ws/live` — live dashboard updates.

The exact request schemas are enforced by Pydantic models in `axersa/models.py`.

## Evidence boundaries and known limitations

1. **No official provider integrations yet.** Provider path names are normalized ingestion adapters, not authenticated Dexcom, Abbott, Apple HealthKit, Oura, or Garmin connections. Real integrations need the relevant API access, OAuth/permissions, source-specific payload mapping, refresh handling, and provider approval where required.
2. **No production biometric or CGM field data is included.** Demo measurements are generated locally and marked as synthetic in their source attribution. Do not present them as customer or field data.
3. **The 30-minute line is not a validated prediction.** It is a straight-line extrapolation of recent samples and can be misleading when physiology or sensor data changes.
4. **Signal labels are descriptive only.** They must not be used for diagnosis, medication or insulin dosing, treatment, emergency triage, cognitive performance claims, workplace readiness decisions, or employee ranking.
5. **Ledger protection has limits.** SQLite append-only triggers and a hash chain detect ordinary edits and many forms of tampering, but a person with full filesystem/database control can replace the database or remove triggers. Enterprise-grade assurance requires protected backups, remote signed checkpoints, managed keys, access controls, and an independently administered log sink.
6. **Security hardening remains.** The local default is loopback. Before multi-user or network deployment, implement authentication/authorization, TLS termination, tenant isolation, rate limits, secrets management, privacy/retention controls, access logging, threat modeling, and independent security review.
7. **Operational deployment is not yet validated.** No production hosting, monitoring, backup/restore exercise, load testing, disaster recovery, or uptime commitment has been established.

## Next engineering priorities

- Add provider-specific, permissioned ingestion connectors with documented payload mappings and integration tests using provider-approved test environments.
- Add a persistent configuration and tenant boundary model before any enterprise multi-subject deployment.
- Add remote audit checkpoints, signing/key lifecycle management, export tooling, and restore verification.
- Add load, concurrency, reconnect, malformed-input, rate-limit, and fault-injection tests.
- Improve chart axes and projection visualization so differently scaled signals are not represented on a misleading shared scale.
- Add observability, backup/restore procedures, deployment automation, and security review.
- Keep all health-related labels and outputs informational until their validity, intended use, regulatory position, and safety requirements have been independently assessed.

## Commit history

| Commit | Change |
|---|---|
| `cfbc48ff21a7d1e42bf25b1d5671773640bdf1fa` | Repository README and operating boundaries |
| `a18124ba69080e08ce433a0690de7d070c1ec716` | Initial Axersa backend, signal engine, ledger, dashboard, tests, and CI |
| `534f4b66ddf798232128b8c8d43ae16878dd3930` | Fix malformed CGM payload validation handling; CI passed |

---

**Status summary:** The initial Axersa software foundation is committed to `main`. The named CI run passed all 21 tests and the boot smoke check. Official provider connectivity, clinical validation, and production security/operations remain future work and must not be represented as completed.
