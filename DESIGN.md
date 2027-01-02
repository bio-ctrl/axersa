# Axersa Design System

**Product direction:** A focused diabetes signal workspace. Axersa organizes authorized glucose observations, wearable signals, and user-selected context. Axi helps people explore the record, provenance, timestamps, and data gaps. The product is an information layer, not a medical decision surface.

## Visual direction — Apple-inspired Light Signal Workspace

The product should feel like a polished, native-quality health workspace: calm, bright, direct, and confident. Use familiar Apple Health-inspired design principles without copying Apple's proprietary screens or treating visual resemblance as product capability.

- **Canvas:** soft iOS-style light gray (#F4F4F7) with crisp white working surfaces.
- **Surfaces:** large rounded cards (roughly 20–26px radii), subtle elevation, generous whitespace, and fewer visible borders. No glass blur, dark gradients, or decorative glow effects.
- **Typography:** native system/SF-style sans-serif stack, strong bold headlines, high-contrast labels, large tabular readings, and readable supporting text. Metadata can be quieter, but essential information must never be tiny.
- **Signal colors:** glucose uses deep teal, HRV uses purple, heart rate uses coral, and sleep uses indigo. These colors identify signal categories only; they must never indicate that a physiological value is good, bad, safe, unsafe, high, or low.
- **Charts:** keep Recharts and the existing continuous time axis. Use restrained area fills, legible ticks, clear units, and source/timestamp tooltips. Glucose and HRV remain on separate charts and scales.
- **Navigation:** four concise destinations—Workspace, Sources, Context, and Vision. Signal History remains a drill-down from the workspace.
- **Axi:** stays docked beside the record, with a clean white surface, readable transcript, clear local-runtime state, and a small number of relevant prompts.
- **Motion:** subtle state changes only. Respect prefers-reduced-motion.
- **Copy:** bold, specific, and user-first. Lead with the product value: one connected, source-attributed view of glucose, wearable observations, and personal context. Keep the larger company ambition in Vision rather than turning the daily workspace into an investor pitch.

### Product and commercial narrative

Axersa starts with diabetes and aims to grow into a trusted signal-infrastructure layer for connected health products. The business thesis has three potential paths: a useful personal product, platform/API licensing, and future enterprise agreements. These are strategic directions to validate—not current revenue, signed contracts, customer commitments, market validation, or production capability. Enterprise contracts must be earned through demonstrated customer value, reliability, privacy safeguards, security controls, and independent review.

## Primary workspace

The default screen has a simple visual order:

1. **Workspace heading:** “Every signal. One connected picture.” One supporting sentence and a single History action.
2. **Primary record:** latest glucose observation, unit, source, freshness, exact recorded timestamp, and a time-scaled history chart.
3. **Supporting signals:** compact HRV, heart-rate, and sleep observations, each with source and freshness.
4. **Personal context:** a short preview of recent user-entered notes.
5. **Axi rail:** a compact conversational companion with actual local-model status, session-only transcript, two relevant prompts, and a composer.

Keep the record visually dominant. Remove duplicated “current record” boxes, decorative KPI cards, repeated runtime panels, separate explanations that repeat Axi, and multiple copies of the same safety statement.

## Clinical and data semantics

**Color must never imply that a glucose or wearable measurement is safe, unsafe, high, low, in range, or out of range.** Axersa does not have an independently validated, person-specific interpretation layer.

Do not add target-range bands, traffic-light glucose states, Time-in-Range claims unless calculated from a verified and clearly specified source window, treatment recommendations, insulin/medication suggestions, diagnosis, or emergency triage.

Synthetic demo observations must remain clearly labeled as synthetic. Missing values remain missing; do not invent readings, timestamps, device models, or event lanes.

## Time-series and provenance

- Preserve each observation's timestamp, unit, and source.
- Use continuous time coordinates where elapsed time matters.
- Keep source and exact timestamp available in chart tooltips.
- Keep glucose and HRV on separate charts and value axes.
- Do not interpolate over missing observations or fabricate meal, workout, or insulin events when the API does not provide them.
- The current API exposes glucose and HRV history, selected wearable snapshot fields, and user-entered context. It does not yet provide normalized meal, activity/workout, or insulin event lanes.

## Axi and local inference truth

- Axi remains docked beside the record canvas. On narrow screens it moves below the chart.
- Conversation is session-only and is not written to the audit ledger.
- Suggested prompts focus on sources, timestamps, units, descriptive labels, and missing fields.
- Show a model name only when `/api/companion/status` reports a connected local runtime.
- Muse Glimmer 1.5 remains a documented target unless the actual runtime reports it. No hosted-model fallback is represented.
- Local runtime availability is not evidence of clinical validity or model quality.

## Navigation and responsive behavior

- Desktop: compact left navigation, focused content canvas, docked Axi panel.
- Tablet: Axi stacks below the record.
- Mobile: brand and three compact navigation links, followed by a single-column workspace.
- History remains reachable through the History action.
- Sources and Context remain accessible without adding separate top-level pages for every technical detail.
- Preserve visible focus states, keyboard usability, chart labels, and reduced-motion support.

## Component and repository choices

Keep React 19, TypeScript, Vite, Tailwind v4, the existing local shadcn-style components, and Recharts. Do not add a second design system or an animation package for appearance alone.

Reference projects are design/architecture inspiration only; no third-party application source is copied:
- [Tiera workspace](https://tiera-fr5arohme-ceres17.vercel.app/) — compact workspace hierarchy.
- [Ceres](https://ceres-eight-pi.vercel.app/) — restrained dark surfaces and typography.
- [Tremor](https://github.com/tremorlabs/tremor) — analytics primitives.
- [Tidepool Tideline](https://github.com/tidepool-org/tideline) and [Viz](https://github.com/tidepool-org/viz) — diabetes timeline architecture.
- [Nightscout Nocturne](https://github.com/nightscout/nocturne) — source and real-time data concepts.
- [Medical Dashboard](https://github.com/adityamhaske/Medical-Dashboard) and [House of Dermatology](https://github.com/KASHIF-SHOUKAT-SE/House-of-Dermatology-Healthcare) — healthcare visual references.
- [EPAM MRI Viewer](https://github.com/epam/mriviewer) and [Dental CBCT Viewer](https://github.com/ZoliQua/Dental-CBCT-Viewer) — specialist workspace references.

## Trust boundary

A polished dashboard is not evidence of clinical validity, HIPAA compliance, security certification, production readiness, or live provider connectivity. Keep the prototype boundary visible without repeating it in every panel.
