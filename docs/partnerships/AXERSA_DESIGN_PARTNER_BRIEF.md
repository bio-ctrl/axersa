# Axersa — Design Partner Brief

**Product:** Axersa  
**Stage:** early software prototype  
**Initial focus:** diabetes-first signal organization  
**Request:** product feedback and a possible future, appropriately governed design review

## The problem we are exploring

People may review glucose observations, wearable summaries, and personal context in separate applications. It can be difficult to see where information came from, when it was recorded, which unit applies, and what is missing.

Axersa is being built to organize information a person chooses to connect into one source-attributed record.

## What the prototype currently contains

- A React/Vite workspace served by a FastAPI backend.
- SQLite-backed signal, context, and audit storage.
- Normalized glucose and wearable ingestion paths.
- Dexcom OAuth and EGV synchronization code.
- Oura OAuth with PKCE and daily sleep/HRV synchronization code.
- Source, timestamp, and unit preservation in the data model.
- Consent-gated context notes.
- Axi, a local-first record-exploration companion with no hosted-model fallback.
- Automated tests for provider logic using mocked API responses.

**Important implementation boundary:** the provider code is not proof of live vendor access. No live vendor approval, live provider account, clinical validation, production deployment, or independent security certification is claimed. The current authentication model is a single-admin gate, not a multi-tenant product.

## What we want to learn

1. Which parts of the fragmented data-review workflow create the most friction?
2. Which provenance details must be visible at a glance?
3. What causes people to trust or distrust a combined record?
4. Which context-entry and consent choices feel clear?
5. What would make a person return to this workflow?
6. Which interoperability standards and provider relationships matter most?

## What we are asking from a potential design partner

A first conversation could be:
- A 30-minute product review.
- Feedback on the workflow and data-provenance requirements.
- Advice on existing standards, integrations, and user expectations.
- Guidance on the correct privacy/security and research pathway before any pilot.
- If mutual interest exists, a later discussion about a limited synthetic-data design exercise.

We are not asking for patient data, vendor credentials, clinical endorsement, distribution commitments, investment, or a public testimonial.

## Data and safety boundaries

- Initial demonstrations use synthetic records only.
- No personal health records are required for a product review.
- No diagnosis, treatment, medication/insulin dosing, or emergency triage is provided.
- No health outcome or clinical-benefit claim is made.
- Any future real-user pilot requires appropriate identity/tenant isolation, informed consent, privacy/security review, legal review, and any required institutional oversight before data is collected.

## What success looks like

A useful first conversation produces a clear list of workflow problems, integration requirements, trust concerns, and a mutually agreed next step. A conversation is not a partnership; a design review is not a clinical study; and a pilot is not an endorsement.
