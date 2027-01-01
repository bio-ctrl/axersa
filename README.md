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


## Additive context and scoring layer

The context extension creates versioned tables alongside the existing audit ledger; it does not replace or rewrite the original telemetry schema. New routes are:

- `POST /api/metabolic/glucose` — normalized timestamped glucose observations with Dexcom, Libre, Nightscout, custom, or demo source labels.
- `POST /api/metabolic/biometrics` — daily HRV, resting heart rate, sleep score/duration, and strain summaries.
- `POST /api/ambient/events` — explicitly user-submitted text or an approved voice transcript. Storage requires `consent_confirmed: true`.
- `GET /api/ambient/events?subject_id=<id>` — list a subject's recent context notes.
- `GET /api/metabolic/score?subject_id=<id>&score_date=YYYY-MM-DD` — compute and persist a daily 0–100 context-coverage index.
- `GET /api/metabolic/explanation?subject_id=<id>` — explain the configured descriptive state rule and expose the sample count, linear-extrapolation method, and residual-variation input.
- `GET /api/ambient/config` — report parser mode and consent settings.

**Explainability:** the dashboard's “Why this label” section explains the exact deterministic rule, observation count, and the inputs behind the existing linear extrapolation. It is explanatory provenance, not a new alarm or clinical forecast.

**Score semantics:** the number is a data-completeness/context-coverage index, not a measure of metabolic health, glucose control, recovery, or readiness. Its four equally weighted components are glucose sample coverage, biometric-field coverage, logged context-category coverage, and time-window coverage. Physiological values are not scored as good or bad. The color labels are neutral/amber/blue to avoid implying clinical risk or health status.

**Ambient AI:** local rules are the default. Set `AXERSA_OPENAI_API_KEY` and optionally `AXERSA_AMBIENT_MODEL` to enable the remote Structured Outputs parser. An individual event must also set `allow_external_processing: true`; otherwise its text is never sent to the external parser. If the remote parser fails, Axersa falls back to local rules and flags uncertain notes for review. The dashboard does not activate a microphone; it accepts text or a transcript that a user chooses to paste.

**Synthetic data:** after installing the package, run:

```bash
python scripts/simulate_user.py --days 14 --output axersa-14-day-synthetic.json
```

To ingest the generated synthetic records into a running local instance (and populate both the new context panels and the original signal core):

```bash
AXERSA_DEMO_ENABLED=true python -m axersa
# In another terminal:
python scripts/simulate_user.py --ingest --days 14
```

Every generated record is marked `demo`. This generator creates software test data, not patient, customer, or field evidence.
