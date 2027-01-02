# Axersa UI/UX Tooling and Supply-Chain Policy

**Decision:** Use a small set of complementary tools. Do not install every UI library or agent skill into the application.

## Adopted workflow

| Tool / project | Role in Axersa | Decision |
|---|---|---|
| [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | Design-system reasoning, platform patterns, UX/accessibility guidance and searchable style references | Use as the primary design-reasoning reference. Review its current version before installing; it is a coding-agent skill, not a runtime dependency. |
| [Impeccable](https://github.com/pbakaus/impeccable) | Critique, audit, polish, harden and document existing interfaces | Use as the primary iterative UI audit. Its README currently documents 24 commands and 63 deterministic anti-pattern/quality rules; these checks do not replace human or assistive-technology review. |
| [DESIGN.md gallery](https://github.com/VoltAgent/awesome-design-md) and [Google Stitch design skills](https://github.com/google-labs-code/stitch-skills) | Reference examples and a portable plain-text design specification | Use the Axersa-owned root `DESIGN.md` as the source of truth. Borrow patterns selectively; do not copy another product's brand wholesale. |
| [Taste Skill](https://github.com/Leonxlnx/taste-skill) | Art direction and local-browser visual review | Optional second-pass visual reviewer after the page works. Inspect its scripts/hooks before installation; disable optional skills-CLI telemetry with `DISABLE_TELEMETRY=1`. Run against synthetic local fixtures only. |
| [React Bits](https://github.com/DavidHDev/react-bits) | Select animated React components and small interaction details | Use selectively by copying only the component that solves a real need. Current README describes 220+ components. Its MIT + Commons Clause license permits use inside an app but restricts selling, sublicensing or redistributing the components themselves; retain required notices. |
| [Skills for Designers and Engineers](https://github.com/emilkowalski/skills) | Animation design and performance guidance | Optional when a specific motion problem exists; no reason to install animation skills just to add movement. |
| [Magic UI](https://github.com/magicuidesign/magicui) | Alternative component source | MIT-licensed alternative. Do not add it alongside React Bits by default; the app already has local shadcn-style components. |
| [Hallmark](https://github.com/nutlope/hallmark) | Alternative design anti-pattern audit and theme exploration | Optional later review. It overlaps with Impeccable; do not run two large redesign systems simultaneously. |
| [GSAP Skills](https://github.com/greensock/gsap-skills) | Guidance for timeline/scroll animations | Defer. CSS transitions are enough for the present dashboard. Revisit only for a specific marketing or storytelling experience. |
| [Canvas UI](https://github.com/DavidHDev/canvas-ui) | WebGL/WebGPU canvas effects layered over interfaces | Defer; too much complexity for the health-data workspace. |
| [Scroll World](https://github.com/oso95/scroll-world) | AI-generated cinematic, scroll-scrubbed landing pages | Not for the application dashboard. Revisit only for a separate marketing experiment after evaluating its paid generation dependencies. |
| [Dimensional Drawing](https://github.com/enesozturk/dimensional-drawing) | Component anatomy/dimension review | Optional for documenting complex components, not a runtime library. |
| [OpenDesign](https://github.com/nexu-io/open-design) | Cloud-based collaborative design workspace | Optional concept exploration only. Use synthetic content; do not send health data, credentials, database files or production screenshots. |

## Guardrails before installation

1. Treat agent skills as executable supply-chain inputs. Inspect `SKILL.md`, scripts, package lifecycle hooks, browser automation, network calls and permissions before running an installer.
2. Pin a reviewed release or commit for repeatable project setup. Avoid floating `@latest` installs in a release workflow.
3. Do not add a UI library to the app just because its demo looks impressive. Copy or adapt one component at a time, record its source/license, and remove unused dependencies.
4. Use local, clearly synthetic records for browser screenshots, generated mockups, audits and cloud design services. Never provide personal health records, provider OAuth credentials, access tokens, cookies, database snapshots or deployment secrets.
5. Disable optional telemetry when supported. Do not give a design agent access to Codespaces secrets or production environment variables.
6. Review every generated diff, run the production build and tests, inspect dependency changes, and perform keyboard, responsive and reduced-motion checks before accepting the work.

## Recommended sequence

1. Read `DESIGN.md` and use UI UX Pro Max to plan one targeted screen.
2. Make the smallest implementation change using the existing local components.
3. Run Impeccable's critique/audit/harden passes on that screen.
4. Use Taste Skill for an isolated local browser visual pass if it adds value.
5. Pull a selected React Bits component only if the interface has a specific, measurable interaction gap.
6. Verify build, tests, accessibility behavior, mobile layout and security boundaries.

**No skill or component pack is installed by this documentation change.** Installation and source adoption must be reviewed as a separate dependency/supply-chain decision.
