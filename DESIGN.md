# Axersa Design System

**Purpose:** A calm, precise interface for organizing user-authorized observations from glucose sensors, wearables and user-entered context. The interface should feel trustworthy and human without pretending to be a clinical instrument.

## Product design principles

1. **Clarity before decoration.** A person should understand what a screen contains, where a value came from, when it was recorded and what is missing.
2. **Provenance is part of the interface.** Show source, timestamp, unit and sync freshness close to imported data. Never imply a live connection when a source is merely configured.
3. **No medical color coding.** Color communicates interface state (success, warning, error), not whether a person's health or glucose value is good, bad, safe or unsafe.
4. **Make consent and control visible.** Connecting, syncing, saving notes, granting microphone access and disconnecting are explicit user actions.
5. **Quiet confidence.** Use purposeful hierarchy, strong typography, restrained accent color and generous spacing. Avoid nested card stacks, generic gradients, decorative charts and unnecessary motion.
6. **Accessible by default.** Preserve keyboard operation, visible focus, semantic headings, descriptive control names, readable contrast, zoom/reflow and reduced-motion behavior.

## Existing implementation tokens

The values below map to the CSS custom properties in `web/ui/src/styles.css`. Change the source tokens first; do not invent near-duplicate colors in individual pages.

| Token | Current value | Role |
|---|---|---|
| Background | `hsl(0 0% 100%)` | Primary canvas |
| Foreground | `hsl(222 47% 11%)` | Primary text |
| Primary | `hsl(217 91% 52%)` | Main action and focus accent |
| Primary foreground | `hsl(0 0% 100%)` | Text on primary |
| Secondary | `hsl(210 40% 96%)` | Quiet control surfaces |
| Muted | `hsl(210 40% 98%)` | Subtle background |
| Muted foreground | `hsl(215 16% 47%)` | Secondary text |
| Accent | `hsl(214 95% 96%)` | Selected/hover treatment |
| Destructive | `hsl(0 72% 51%)` | Errors and destructive actions only |
| Border | `hsl(214 24% 91%)` | Dividers and component outlines |
| Input | `hsl(214 24% 86%)` | Input border |
| Ring | `hsl(217 91% 62%)` | Keyboard focus ring |
| Radius | `0.75rem` | Base component radius |

### Typography

- Interface/body: Inter with system sans-serif fallbacks.
- Display headings: Georgia/Times New Roman serif stack.
- Use tabular numerals for measurements, counts, timestamps and duration.
- Reserve uppercase, letter-spaced labels for small section eyebrows and metadata—not paragraph copy.

### Layout and components

- Keep the current React + TypeScript + Vite + Tailwind v4 + local shadcn-style component architecture.
- Reuse components in `web/ui/src/components/ui/`; extend existing variants before introducing a second component library.
- Use a consistent spacing scale and responsive grid. Avoid fixed-width layouts that break at 320px.
- Use cards only when they group a meaningful task or data relationship. Do not wrap every paragraph in a card.
- Put the main action in a predictable location; destructive actions require clear labels and confirmation.
- On provider cards, distinguish **Connected**, **Configured**, **Not configured**, **iOS app required** and **Partner access required**. These states are not interchangeable.

## Data presentation rules

- Preserve source units and source timestamps; clearly label normalized units.
- Show gaps as gaps. Do not interpolate missing records or silently fabricate sample values.
- Distinguish “sync requested”, “records accepted”, “records skipped”, “last successful sync” and “provider connected”.
- Any projection or descriptive rule must be explicitly named as a software calculation, not a physiological prediction.
- Do not use green/red thresholds, celebratory confetti or positive/negative labels to characterize glucose or other biological measurements.
- Keep synthetic/demo data visibly marked as synthetic wherever it appears.

## Motion

- Prefer short, subtle transitions for navigation, menus and feedback.
- Do not animate live data values in a way that changes perceived magnitude or urgency.
- Keep motion off charts used to inspect observations.
- Respect `prefers-reduced-motion` and keep every interaction usable without animation.
- Do not add GSAP, Canvas/WebGL or heavy scroll effects to the core dashboard without a measured user benefit.

## Accessibility and quality bar

- Target WCAG 2.2 AA for text contrast, focus visibility, keyboard use, form labels and error identification.
- Use semantic buttons/links, labelled inputs, logical heading order and accessible chart summaries.
- Test keyboard-only navigation, screen-reader labels, high zoom, narrow mobile widths and reduced-motion settings.
- This document is a product design specification; compliance with accessibility standards has not been independently audited.
