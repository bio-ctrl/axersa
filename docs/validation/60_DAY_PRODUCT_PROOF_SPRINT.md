# Axersa — 60-Day Product Proof Sprint

**Purpose:** move Axersa from a functioning engineering prototype toward a product whose usefulness, reliability, and partner fit can be demonstrated with evidence.

**This is an execution plan, not a claim that a pilot, user cohort, clinical study, provider connection, or partnership already exists.**

## The result to earn in 60 days

By the end of the sprint, the team should be able to demonstrate one complete, repeatable workflow:

1. A test user chooses a supported source and understands the permission request.
2. An approved sandbox or authorized account completes OAuth.
3. Axersa imports observations and preserves source, timestamp, unit, and provider identity.
4. Repeated syncs do not duplicate observations.
5. The workspace shows actual connection state, data freshness, and gaps.
6. The user adds optional context with explicit storage consent.
7. Axi answers factual questions about recorded fields and clearly says when information is absent.
8. The user can disconnect the provider and understand what local deletion does and does not revoke.

No care outcome or clinical benefit is an acceptance criterion.

## Starting point verified in the repository

The active feature branch already contains:
- FastAPI backend and React/Vite dashboard.
- SQLite-backed signal/context storage and an append-only hash-chained audit ledger.
- Dexcom OAuth authorization-code flow, token refresh, EGV v3 normalization, and bounded sync.
- Oura OAuth with S256 PKCE, rotating refresh-token handling, pagination, and daily sleep/HRV summaries.
- Encrypted provider-token storage when the token-encryption key is configured.
- Consent-gated ambient notes and an optional, separately consented external text-processing path.
- Axi's loopback-only local-model adapter and explicit offline preview.
- Automated tests for mocked provider responses, token rotation, normalization, idempotency, consent, and server behavior.

**Not established:** live vendor app approval, real vendor-account authorization, production provider sync, multiple independent user accounts, tenant isolation, a public B2B API, a signed HealthKit app, product-market fit, paying customers, clinical validation, or production security certification.

## Guardrails before any participant data

- Use provider-approved sandbox accounts and synthetic datasets first.
- Do not upload another person's health records into the current shared instance. The current authentication is a single-admin access gate; a `subject_id` is not proof of ownership and is not a multi-user security boundary.
- Do not conduct a research study or collect health information from participants until an appropriate adult, qualified privacy/legal advisers, and any required research/ethics reviewers have approved the protocol.
- Initial usability sessions should use synthetic records and avoid collecting personal health information.
- Any eventual real-user pilot must be voluntary, purpose-limited, informed, and independently reviewed for privacy/security and applicable legal requirements.
- Never put provider secrets, OAuth tokens, personal health records, or identifiable screenshots in GitHub, CI logs, chat, or shared documents.
- Axi stays informational. No diagnosis, dosing, medication, treatment, food/exercise direction, or emergency triage.

## Work plan

### Days 1–7 — Lock the actual baseline

- Pull the current feature branch and record the tested commit.
- Run the frontend production build and full Python test suite.
- Add route-level tests for OAuth start/callback, encrypted token persistence, provider sync, duplicate replay, disconnect, and authentication gating.
- Capture screenshots from a synthetic-data environment at desktop and mobile widths.
- Fix any reproducible defect before inviting external reviewers.

**Deliverable:** reproducible CI evidence and a verified synthetic demo.

### Days 8–14 — Prove one provider path

- Select the provider environment with approved credentials available. The existing implementation supports Dexcom sandbox configuration and Oura OAuth/PKCE; do not claim either is live until the actual authorization and sync succeed.
- Configure secrets only in a private development/staging secret store.
- Test state mismatch, expired/replayed state, user denial, token exchange, refresh rotation, provider 401 retry, malformed records, unit conversion, missing timestamps, pagination, duplicate import, empty data, and disconnect.
- Record sanitized evidence only: provider environment, test run ID, accepted/skipped counts, timestamps of the test run, and pass/fail outcomes. Do not record glucose values or tokens in project evidence.

**Deliverable:** one end-to-end provider verification record, with clear sandbox/live labeling.

### Days 15–28 — Test whether the workflow makes sense

Run moderated, non-clinical usability sessions using synthetic records. Ask adults who have relevant lived experience or experience supporting diabetes communities to review the workflow voluntarily; do not recruit minors into data collection through this project.

Tasks:
- Identify which source supplied an observation.
- Find the exact recorded timestamp and unit.
- Explain what a missing field means.
- Find whether a source is connected, merely configured, or unavailable.
- Add a context note and understand the storage/external-processing choices.
- Ask Axi where a field came from and what data is absent.
- Disconnect a source and explain what happens next.

Track:
- Task completion and where participants get stuck.
- Time to locate source, timestamp, and unit.
- Whether users distinguish configured from connected.
- Whether Axi responses stay grounded in the record.
- Whether the participant would return to use the workflow, and why.
- Confusing, repetitive, or untrusted parts of the experience.

Do not collect clinical outcomes, treatment changes, glucose-control improvements, or identifiable health records as product-success metrics.

**Deliverable:** anonymized usability findings and a ranked list of product fixes.

### Days 29–42 — Iterate and earn a design-partner conversation

- Fix the highest-frequency usability problems.
- Prepare a stable, synthetic-data demonstration and a one-page design-partner brief.
- Hold discovery conversations with relevant diabetes organizations, interoperability platforms, and healthtech ecosystem programs.
- Ask for critique, user-workflow insight, and a possible future supervised design review—not an endorsement, patient-data feed, or clinical partnership.
- Record every conversation accurately. A warm introduction is not a partnership; a conversation is not a pilot.

**Deliverable:** a small, factual partner pipeline with next actions and explicit status.

### Days 43–60 — Prove repeat use and define the platform gate

- Invite a limited set of reviewers to return to the synthetic demo or a properly approved private test environment.
- Evaluate whether they return voluntarily and what task brings them back.
- Produce a sanitized engineering evidence report: OAuth and sync reliability, data integrity, UI task completion, error recovery, source freshness, Axi grounding, and unresolved risks.
- Complete the identity/tenant architecture decision before exposing any API to another organization.
- Write an API contract and SDK acceptance plan, but do not expose cross-user records until ownership and tenant isolation are implemented and tested.
- Decide whether the product has earned a controlled design pilot, needs another iteration, or should change direction.

**Deliverable:** a go/no-go decision backed by observed evidence—not vanity metrics.

## Suggested early validation targets

These are proposed learning thresholds, not existing results or claims of market demand:

| Measure | Initial target | What it tells us |
|---|---:|---|
| Core usability tasks completed without coaching | At least 4 of 5 test sessions | Whether the workflow is understandable |
| Source/timestamp/unit correctly identified | At least 4 of 5 sessions | Whether provenance is visible |
| Axi answers to test questions grounded in the record | 100% of defined test cases | Whether Axi avoids inventing missing fields |
| Duplicate provider replay | 0 duplicate stored observations | Whether ingestion is idempotent |
| Required source fields preserved | 100% of accepted test records | Whether data integrity holds |
| Return use in a 7-day test window | Observe and report, no forced target | Whether the product earns repeat use |

A small usability sample is directional, not statistically representative. Report denominators and raw counts; never inflate results into clinical or market validation.

## Product proof packet

Keep one versioned evidence folder for:
- Commit SHA and successful CI run.
- Provider sandbox/live verification record with credentials excluded.
- Synthetic demonstration screenshots.
- Test scenarios and results.
- Anonymized usability notes and task-completion counts.
- Known defects and mitigations.
- Consent, privacy, and security review status.
- Partner conversations with date, organization, participants, and factual next step.

## Exit decision

The sprint is complete only when the evidence distinguishes:
- software that works in CI;
- provider flows tested against mocks;
- provider flows verified against an approved sandbox;
- live account connections actually completed;
- voluntary user feedback;
- repeat use;
- signed commercial or institutional agreements.

These are different evidence classes and must never be merged into one headline claim.
