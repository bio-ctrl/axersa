# Axersa Design System

**Product direction:** A focused diabetes signal workspace. Axersa organizes authorized glucose observations, wearable signals, and user-selected context. Axi helps people explore the record, provenance, timestamps, and data gaps. The product is an information layer, not a medical decision surface.

## Visual direction — Meuze-inspired Editorial Signal Workspace

The visual reference is Meuze's live product website: a compact horizontal header, oversized direct headlines, spacious editorial composition, factual proof points, clean white data panels, and a clear narrative showing how a product works. Adapt those principles to Axersa's interactive signal workspace. Do not copy Meuze's code, assets, exact copy, or restaurant-specific workflows.

- **Canvas:** warm off-white (#F7F7F3) with crisp white panels.
- **Surfaces:** large rounded panels, subtle shadows, clear spacing, and very few decorative borders. Remove the persistent left sidebar and redundant stacked status bars.
- **Navigation:** one compact horizontal header with Workspace, Sources, Context, Vision, a concise Axi action, and truthful runtime/connection status.
- **Typography:** use the native system UI font stack (`-apple-system`, `Segoe UI Variable`, `Segoe UI`, `system-ui`) so the product does not depend on a missing external font. Display headlines use balanced line breaks, deliberate weight, open leading, and restrained tracking—not ultra-heavy weights or compressed letter spacing. The hero description sits slightly farther below the headline, with a dedicated readable type treatment. Body copy and workflow descriptions stay comfortably readable; metadata remains secondary without dropping below a legible size.
- **Composition:** a compact horizontal header; an editorial hero with original animated signal artwork; proof points derived only from the selected record and actual runtime; a source-status strip; an interactive four-step walkthrough; the dominant glucose record and time-series; supporting wearable signals; recent context; a full-width Axi companion panel; and a closing source-connection action.
- **Signal colors:** deep teal identifies glucose, purple identifies HRV, coral identifies heart rate, and indigo identifies sleep. These colors represent signal categories only; they must never imply a physiological status or treatment threshold.
- **Charts:** keep Recharts and the existing continuous time axis. Use restrained area fills, legible ticks, clear units, and source/timestamp tooltips. Glucose and HRV remain on separate charts and scales.
- **Product story:** explain the sequence from connecting authorized sources, to organizing observations, adding user-chosen context, and exploring the resulting record. Do not add unsupported product capabilities or fabricated metrics.
- **Motion:** use scroll-triggered fade/translate reveals, a cinematic signal-path draw-on, softly orbiting nodes, a restrained pulse on the real runtime indicator, and an animated transition when the four-step walkthrough changes. These motions clarify structure rather than simulate physiological events. Respect prefers-reduced-motion by disabling transforms, pulses, orbiting, and line-draw animations. No autoplaying medical signals or fabricated live data.
- **Copy:** concise, confident, and specific. The ambition belongs in Vision; the daily workspace should help people understand their own record.

### Product and commercial narrative

Axersa starts with diabetes and aims to grow into a trusted signal-infrastructure layer for connected health products. The business thesis has three potential paths: a useful personal product, platform/API licensing, and future enterprise agreements. These are strategic directions to validate—not current revenue, signed contracts, customer commitments, market validation, or production capability. Enterprise contracts must be earned through demonstrated customer value, reliability, privacy safeguards, security controls, and independent review.

## Primary workspace

The default screen has a simple visual order:

1. **Editorial hero:** “Your health data. Finally in context.” Supporting copy: “Bring glucose, wearable signals, and the context you choose into one connected record. Every observation keeps its source and timestamp.” Show original animated signal artwork with no invented values.
2. **Primary record:** latest glucose observation, unit, source, freshness, exact recorded timestamp, and a time-scaled history chart.
3. **Supporting signals:** compact HRV, heart-rate, and sleep observations, each with source and freshness.
4. **Personal context:** a short preview of recent user-entered notes.
5. **Axi panel:** a full-width conversational companion below the main record, with actual local-model status, session-only transcript, relevant prompts, and a composer.
6. **Source strip:** list actual provider names and their actual connection/configuration states only. The strip must never imply an unconnected provider is live.
7. **Four-step product story:** Connect, Organize, Add context, Explore. The active panel uses the real provider list, observation counts, timestamps, ambient notes, and local Axi runtime state; no synthetic patient readings are added.
8. **Closing action:** invite the user to connect an authorized source, while retaining the explicit engineering-prototype and clinical/security boundaries.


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
- Show a model name only when `/api/companion/status` reports a connected local runtime. Do not show an attention-grabbing “AXI OFFLINE” status badge in the global header; retain runtime availability details inside the Axi experience where they help explain why chat is or is not available.
- Muse Glimmer 1.5 remains a documented target unless the actual runtime reports it. No hosted-model fallback is represented.
- Local runtime availability is not evidence of clinical validity or model quality.

## Navigation and responsive behavior

- Desktop: compact horizontal navigation, a focused full-width content canvas, and the Axi companion below the primary record.
- Tablet: the Axi panel remains below the record and uses a single-column layout.
- Mobile: brand and three compact navigation links, followed by a single-column workspace.
- History remains reachable through the History action.
- Sources and Context remain accessible without adding separate top-level pages for every technical detail.
- Switching workspace sections resets the viewport to the top of the newly selected section after the tab content renders. All primary CTAs use this shared navigation behavior so they never inherit the previous page's scroll offset.
- In-page anchors, including “See how it works,” reserve space for the sticky header at desktop and mobile breakpoints.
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
