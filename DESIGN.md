# Axersa Design System

**Product direction:** A high-trust, diabetes-first signal workspace. Axersa organizes authorized observations from fragmented sources. Axi helps people navigate what was recorded, where it came from, and what context is absent. The UI is an information product, not a medical decision surface.

## Visual direction — Night Signal

- **Canvas:** deep midnight navy with restrained radial lighting.
- **Surfaces:** layered, translucent slate panels with subtle blur, glass highlights, and thin cool borders.
- **Typography:** high-contrast, quiet hierarchy; tabular numerals for readings, timestamps, counts, and units.
- **Accent:** muted sea-glass teal for primary product actions and model/runtime connectivity. Indigo-blue and violet distinguish separate software/data streams only.
- **Density:** a primary signal canvas with compact secondary streams, a provenance-aware history view, and a docked Axi rail.
- **Motion:** small transitions only. The local-runtime indicator may use a quiet pulse when a local model is actually detected. Respect `prefers-reduced-motion`.
- **Tone:** confident and precise. Avoid medical urgency, decorative health scores, generic clinic widgets, or hype copy.

The glass treatment is a presentation layer, not a statement about security, encryption, or clinical quality.

## Clinical and data semantics

**Color must never imply that a glucose or wearable measurement is safe, unsafe, high, low, in range, or out of range.** Axersa does not currently have an independently validated, person-specific interpretation layer. Teal, blue, and violet are used for product actions or to visually distinguish data streams—not to classify physiology.

Do not add target-range bands, traffic-light glucose states, treatment recommendations, insulin/medication suggestions, diagnostic claims, or emergency triage. Keep the charts informational and source-attributed.

## Time-series and provenance

- Treat each observation as a timestamped source record. Preserve the original timestamp and the source value returned by Axersa.
- Use a continuous time axis for timestamped line charts. Do not turn timestamps into equally spaced categories when elapsed time matters.
- Keep source and exact timestamp available in the chart tooltip. Keep a latest-observation timestamp and relative freshness near the primary reading.
- Each stream retains its own unit and Y-axis. Do not overlay glucose, HRV, heart rate, sleep duration, or other differently scaled observations on one numerical axis.
- Missing samples remain missing. Do not interpolate through a data gap, manufacture timestamps, infer device models, or represent a synthetic demo point as a real observation.
- The current UI charts glucose and HRV as separate streams. The current API also exposes selected wearable snapshot fields and user-entered context notes. It does **not** yet expose a normalized meal, activity/workout, or insulin timeline; those lanes require source contracts, authorized ingestion, and tests before they can appear.
- Synthetic demo data must remain visibly identified as synthetic wherever displayed.

## Axi: canvas + companion

The Overview is a split workspace: the record canvas remains the primary information surface, while Axi is docked in a contextual right rail. On compact screens the rail moves below the record rather than covering it.

- Keep the selected subject and available source labels visible to the companion.
- Show source and timestamp provenance in chart tooltips so a user can inspect an observation without leaving the chart.
- Suggested prompts are about sources, timestamps, units, data coverage, and deterministic descriptive labels.
- Conversation is session-only and is not written to the audit ledger.
- Distinguish deterministic rule explanations from model-generated language.
- Do not fabricate structured citations to chart points. A future click-to-highlight flow needs timestamp-linked references in the companion response contract; free-text model output is not enough to safely identify a chart interval.

## Local inference truth

- The header and Axi rail read the actual `/api/companion/status` response.
- Display a model name only when the local runtime reports it. Otherwise display **Local model offline**.
- The documented Muse Glimmer 1.5 target is not assumed to be installed or active.
- The companion endpoint is loopback-only. There is no hosted-model fallback. Do not display cloud routing as an available state.
- A connected local runtime is a technical availability signal, not evidence of clinical validity or model quality.

## Component and repository choices

Keep the current React 19, TypeScript, Vite, Tailwind v4, locally owned shadcn-style components, and Recharts stack. Do not add a second design system just for visual novelty.

Reference patterns reviewed:

| Reference | Useful design/engineering pattern | Use in Axersa |
|---|---|---|
| [Tremor](https://github.com/tremorlabs/tremor) | React analytics primitives, area charts, readable chart controls | Reference only; Apache-2.0 repository. Existing Recharts components are retained rather than introducing a parallel chart package. |
| [Tidepool Tideline](https://github.com/tidepool-org/tideline) and [Tidepool Viz](https://github.com/tidepool-org/viz) | Diabetes-specific event timelines, source-aware observations, device-oriented time axes | Architecture reference only; BSD-2-Clause repositories. Tideline's package targets an older React 16/D3 v3 stack, so it is not imported into this React 19 app. |
| [Nightscout Nocturne](https://github.com/nightscout/nocturne) | Modern diabetes data platform and connector/realtime concepts | Product/architecture reference only. No source code is copied; a repository license declaration was not confirmed in the review. |
| [shadcn-dashboard](https://github.com/shadcndashboard/shadcndashboard) | Clean React/Vite/shadcn application structure | Layout reference only; MIT. Axersa keeps its own local components and data flows. |
| [Medorb](https://github.com/alberthammerich/medorb) | Explicit runtime/workflow status indicators | Interaction reference only; MIT. Axersa uses a small local status indicator instead of adding an animation dependency. |
| [Medical Dashboard](https://github.com/adityamhaske/Medical-Dashboard) | Dark dashboard hierarchy and translucent surfaces | Visual reference only; no application code imported. |
| [House of Dermatology](https://github.com/KASHIF-SHOUKAT-SE/House-of-Dermatology-Healthcare) | Patient-facing React styling direction | README/setup files were accessible during review, but the UI component source was not available for direct inspection. No code imported. |
| [EPAM MRI Viewer](https://github.com/epam/mriviewer) and [DenCT](https://github.com/ZoliQua/Dental-CBCT-Viewer) | Specialist workspace layout, persistent tool context, split viewports | Interaction/layout references only. Medical imaging renderer code is outside Axersa's current scope and is not imported. |

No third-party UI source was copied in this refactor. No extra chart, animation, or dashboard dependency was added.

## Responsive and accessible behavior

- Desktop: persistent left navigation, signal canvas, docked Axi panel.
- Tablet: Axi rail stacks below the record canvas.
- Mobile: compact horizontal navigation and vertically stacked record/Axi panels.
- Preserve readable chart axes, keyboard focus, visible disabled states, and text labels.
- Keep the layout usable down to 320px.
- Reduce or remove transitions when `prefers-reduced-motion` is enabled.

## Trust boundary

A polished glass interface is not evidence of clinical validity, HIPAA compliance, a security certification, production readiness, or live provider connectivity. Keep the prototype boundary visible. Do not represent a connected local inference process as medical validation or a clinical decision-maker.
