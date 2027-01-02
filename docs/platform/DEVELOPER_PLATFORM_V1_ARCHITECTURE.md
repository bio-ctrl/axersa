# Axersa — Developer Platform V1 Architecture

**Status:** architecture proposal only; no public B2B API is being claimed as shipped.

## Why the platform comes later

The current Axersa deployment uses a single-admin login. A `subject_id` in a URL or request body identifies a record but does not establish that a caller owns it. There is no organization account system, per-user role model, tenant isolation, scoped API-key system, or independently enforced subject-level authorization.

The current app must not be exposed as a multi-customer developer API. Adding `x-api-key` checks without tenant and subject authorization would create a false sense of security.

## Platform goal

Offer a stable, permissioned interface through which an approved developer or organization can access only the records a subject has explicitly authorized for a defined purpose.

The public API must preserve Axersa's core data rules:
- Original source attribution is never discarded.
- Recorded timestamps are timezone-aware and normalized without losing source timestamp metadata.
- Units are explicit; conversions are documented and traceable.
- Missing observations remain missing.
- Provider authorization and sync state are not inferred from source labels.
- Every transformation has a version and traceable input.
- Consumer and institutional access are separately authorized and auditable.

## Required identity and tenancy layer

Before public API release, implement:
1. Accounts and organization/tenant records.
2. Authenticated user identities with roles and membership.
3. Server-side subject ownership and explicit subject-to-organization grants.
4. Per-subject and per-organization access policy.
5. Consent scope, purpose, expiry, withdrawal, and audit history.
6. Provider credentials bound to the authorized subject and tenant.
7. Cross-tenant isolation tests on every list, read, write, export, and background job path.

Never trust a caller-supplied `subject_id` as proof of authorization.

## Credential model

Use API credentials that are:
- Created only by an authenticated organization administrator.
- Shown once at creation and stored only as a strong salted/peppered hash.
- Prefixed with a non-secret key identifier so the key can be located without storing plaintext.
- Bound to one organization, a defined set of subjects, explicit scopes, and an expiry date.
- Rotatable and revocable, with last-used metadata.
- Protected by rate limits, quotas, anomaly detection, and audit logging.

Proposed scopes:
- `observations:read`
- `sources:read`
- `context:read`
- `context:write`
- `exports:create`

No wildcard or unrestricted cross-tenant scope should exist in the first release.

## Candidate V1 API contract

These are proposed routes, not live endpoints:

- `GET /v1/subjects/{subject_id}/observations`
  - Filters: `metric_type`, `source`, `from`, `to`, bounded pagination.
  - Returns: canonical observation, original source identifier, normalized value/unit, original unit when converted, recorded timestamp, ingestion timestamp, source timezone/offset when available, provider record ID hash, data-quality flags, schema version.
- `GET /v1/subjects/{subject_id}/sources`
  - Returns actual provider authorization and last-sync metadata; never treats configuration as a live connection.
- `GET /v1/subjects/{subject_id}/context`
  - Returns only context fields covered by the subject's grant and the caller's scope.
- `POST /v1/subjects/{subject_id}/context`
  - Requires `context:write`, explicit subject permission, idempotency key, bounded text, and an auditable purpose.
- `POST /v1/subjects/{subject_id}/exports`
  - Creates a bounded, auditable export job, never a synchronous unbounded data dump.

Responses should include a versioned schema identifier, request ID, pagination cursor, and source/provenance metadata. Do not return secrets, OAuth tokens, or internal encryption keys.

## Operational requirements

Before public release:
- HTTPS/TLS and trusted proxy configuration.
- Distributed rate limits and request-size limits.
- Tenant-scoped database constraints and authorization middleware.
- Idempotency for writes and export jobs.
- Audit of every credential use, consent change, data export, and access denial.
- No health values, raw context, tokens, or identifiers in routine application logs.
- Per-tenant quotas, abuse monitoring, and deletion/retention controls.
- Key management, secure backups, restore tests, incident response, and independent security assessment.
- Stable OpenAPI schema, migration/versioning policy, deprecation policy, support contact, and developer documentation.

## SDK strategy

Do not publish an SDK before:
1. The V1 API contract has been reviewed by at least two prospective integration partners.
2. The API passes cross-tenant authorization and adversarial tests.
3. The schema and pagination behavior are stable.
4. Error responses, retries, idempotency, and rate limits are documented.

Then release one reference SDK first (Python is the initial candidate), generated or tested against the OpenAPI schema. Add a TypeScript SDK only after one external integration has used the contract successfully.

## First partner integration

The first integration should be a narrow design exercise with synthetic data and a written purpose. Confirm which party is data controller/processor, what consent is required, what data is exchanged, how access is revoked, and who handles incidents before any real health data is exchanged.

## Release gate

No public `/v1` endpoint may expose another person's record until all identity, consent, tenant-isolation, audit, retention, and security acceptance tests pass. A version prefix does not make an API production-ready.
