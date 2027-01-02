# Axersa Design System

**Purpose:** A high-trust, diabetes-first signal record with a quiet biometric aesthetic. Axersa organizes user-authorized observations; Axi helps people navigate that record without turning measurements into unsupported medical conclusions.

## Visual direction

- **Surface:** clinical alabaster `#FAFAFA`, white data surfaces, near-black typography.
- **Borders:** ultra-hairline neutral dividers, approximately `rgba(0,0,0,0.08)`.
- **Typography:** clean geometric sans-serif for interface and headings. All values, units, counts and timestamps use tabular numerals.
- **Density:** one primary signal at a time. Secondary data sits in simple rows; use a card only when it represents a meaningful task or record boundary.
- **Tone:** restrained, exact and calm. No hype copy, emoji decoration, neon gradients, generic SaaS illustration, decorative chart motion or artificial urgency.

## Color and clinical semantics

The base palette is neutral. Muted sage and muted amber may communicate application states such as confirmed connection or attention required. Warm terracotta may be used for ordinary destructive/error UI only.

**Do not assign color-coded in-range/high/low states to glucose or other biometrics in the current product.** Axersa does not have a validated, user-specific clinical interpretation layer or user-configured target ranges. A color on a glucose value would imply a medical judgment that this product cannot support. Charts therefore use a neutral signal line; color must not stand in for a clinical rule.

## Design tokens

The source of truth is `web/ui/src/styles.css`.

| Token | Current direction | Role |
|---|---|---|
| Background | `#FAFAFA` | Main canvas |
| Card | `#FFFFFF` | Record and task surface |
| Foreground | `#141414` | Primary text |
| Primary | `#1A1A1A` | Main action and selected navigation |
| Secondary / muted | Warm neutral gray | Quiet supporting surfaces |
| Border | Approx. `rgba(0,0,0,0.08)` | Hairline separation |
| Signal chart | Neutral charcoal | Recorded observations without clinical classification |
| Connected status | Desaturated sage | Provider connection state only |
| Attention status | Muted amber | Application attention state only |

## Data provenance and precision

- Every displayed biometric value must keep its source, unit and available timestamp close to the value.
- Use the source name returned by the provider; never infer a device model from a broad provider label.
- Show relative freshness and the exact recorded timestamp when the observation timestamp is available.
- Clearly distinguish an observation timestamp from a subject snapshot's last-updated timestamp.
- Use tabular numerals for all readings, percentages, counts and time values.
- Missing values stay missing. Do not create example data, interpolated points or fabricated timestamps in the consumer dashboard.
- Synthetic demo data must remain visibly identified as synthetic wherever it appears.

## Axi integration

Axi is an ambient information companion, not a floating chat bubble or medical decision engine.

- Put deterministic record explanations, source details and data gaps in context near the observations they describe.
- Identify when a displayed explanation comes from deterministic rules versus a connected language model.
- Show the actual local runtime/model state. Muse Glimmer 1.5 is a documented local inference target, not a claim that the model is installed or running.
- Keep conversation session-only unless a separately reviewed persistence design is introduced.
- No hosted-model fallback. The local companion endpoint remains loopback-only.
- Axi may explain what the record contains. It must not diagnose, classify a measurement as safe/unsafe, recommend food, exercise, medication, insulin or treatment, or perform emergency triage.

## Architecture and components

- Keep the current React + TypeScript + Vite + Tailwind v4 + locally owned shadcn-style component architecture.
- Reuse `web/ui/src/components/ui/`; do not add a second component library for visual novelty.
- Keep source metadata in existing API contracts; do not fake provider connections or last-sync state in the frontend.
- The Overview leads with a single primary glucose signal, followed by supporting wearable observations, contextual notes and Axi's explicitly labeled rule explanation.
- Signal history is presented in a linear sequence, not a dense dashboard grid.
- Connections must distinguish Connected, Configured, Not configured, iOS app required and Partner access required.

## Accessibility and motion

- Target WCAG 2.2 AA for contrast, keyboard operation, focus visibility, labels and error identification.
- Preserve narrow-screen layouts from 320px.
- Charts must retain readable axis labels and accessible summaries.
- Avoid motion for data displays. Respect `prefers-reduced-motion`.
- Do not animate live data values or chart traces in a way that changes perceived magnitude or urgency.

## Trust boundary

A polished interface is not evidence of clinical validity, HIPAA compliance, a security certification, production readiness or live provider connectivity. Keep the prototype boundary visible and do not imply the app provides medical care.
