# Axersa

**Metabolic, biometric and ambient signal intelligence.**

Axersa is a local-first telemetry and signal-observation platform. It ingests timestamped glucose and wearable readings through normalized adapters, records an append-only hash-chained audit trail, computes transparent descriptive trends, and streams a spatial command surface over WebSockets.

> **Safety boundary:** Axersa is a software engineering demo, not a medical device, diagnostic system, treatment tool, or validated cognitive/readiness predictor. Trend labels and 30-minute projections are descriptive extrapolations only. They must not guide insulin or medication dosing, treatment, eating, exercise, work assignment, or emergency decisions. Use a clinician-approved source device/app for health decisions. No Dexcom, Abbott, Apple, Oura, or Garmin account is accessed by this repository; provider-specific authorization and commercial/API approvals are separate integration work.

## Local launch

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
AXERSA_DEMO_ENABLED=true python -m axersa
```

Open http://127.0.0.1:8765. The demo stream is explicitly synthetic and is marked as such in the UI and audit ledger. It is never mixed with provider-origin readings without a visible source label.

## Ingestion contracts

- `POST /api/ingest/cgm/{provider}` accepts normalized timestamped glucose readings (`dexcom`, `abbott`, or `custom`). Provider names identify the adapter envelope; this endpoint does not log in to or claim an official vendor integration.
- `POST /api/ingest/wearable` accepts normalized wearable observations (heart rate, HRV, resting heart rate and sleep duration).
- Optional HMAC-SHA256 webhook verification is enabled by setting `AXERSA_WEBHOOK_SECRET`; send the raw request-body digest in `X-Axersa-Signature: sha256=<hex>`.
- `POST /api/demo/start` and `POST /api/demo/stop` control the labeled local demo generator.

## Audit ledger

The default ledger is `~/.axersa/ledger.sqlite3`. Every accepted observation, derived state change, and dispatched UI/workflow event is recorded as a canonical JSON event linked to the previous event hash. SQLite triggers reject ordinary UPDATE and DELETE statements. `GET /api/ledger/verify` recomputes the chain.

The ledger is tamper-evident, not tamper-proof: an attacker with full filesystem/database control can replace the database or remove triggers. For enterprise assurance, add remote signed checkpoints, key management, backups, access control and an independently administered log sink.

## Operational notes

- Bind to loopback by default. Do not expose unauthenticated biometric endpoints to the public internet.
- Use TLS, authenticated ingestion, tenant isolation, retention/deletion policy, access logging and a formal security review before any multi-user or enterprise deployment.
- Team view is a pseudonymous operational overview, not an employee ranking or fitness-for-duty system.
- The deterministic trend engine intentionally avoids clinical risk labels and diagnostic claims.

## Tests

```bash
pytest -q
```
