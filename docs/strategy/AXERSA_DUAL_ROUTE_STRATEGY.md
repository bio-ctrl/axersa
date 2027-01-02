# Axersa: dual-route product and market strategy

**Status:** Strategy and discovery plan. No customers, partners, contracts, clinical outcomes, or revenue are implied.

## The company thesis

**Axersa is building personal health intelligence infrastructure, starting with diabetes.**

The company should pursue the consumer experience (Option A) and the platform opportunity (Option B) as one architecture—not split itself into two unrelated products.

- **A — Consumer product:** a person connects authorized sources and sees glucose observations, wearable signals, and personally selected context in one source-attributed record. Axi helps explore what is recorded, where it came from, and what is missing.
- **B — Platform core:** reusable connectors, normalization, timestamp and unit handling, provenance, context, explainable descriptive outputs, and audit capabilities. The eventual partner interface may include scoped APIs, webhooks, and SDKs.
- **Distribution:** first earn consumer/product proof; then validate one or two integration partners; only then sell an enterprise platform with proper organization identity, tenant isolation, credential scopes, consent, reliability, and security review.

The defensible opportunity is not “we connect every device” or “we have AI.” It is a trusted, reusable way to make fragmented health observations coherent and explainable, with user control built into the data layer.

## Beachhead and customer definitions

### First users: adults managing diabetes

Start narrowly with adults who already use a continuous glucose monitor and at least one other data source, such as a wearable or personal journal. The discovery question is not whether they like a polished dashboard. It is whether combining source-attributed observations and chosen context solves a recurring problem they cannot solve easily with their existing tools.

Interview topics:
- Which apps and devices do they currently use?
- Where do they switch between apps or manually reconcile records?
- What do they need to explain or review with their care team?
- Which data do they refuse to share, and with whom?
- What would make them return weekly?
- What would make the product worth paying for?

Do not collect medical records or real sensor exports during early interviews. Use synthetic demo records for usability tasks. If a later test needs real provider data, it must use an authorized adult participant, a live approved provider flow, explicit informed permission, and reviewed privacy/security handling. Do not describe this as a clinical study.

### Second customers: connected-health product teams

The first B2B buyer is more likely to be a digital-health product team that already has users and needs dependable health-data integration than a giant hospital system.

Look for:
- Product leaders responsible for CGM, wearable, or chronic-condition apps.
- CTOs and engineering leads who maintain multiple device integrations.
- Data/platform leaders who need normalized, source-attributed events.
- Research technology teams that need governed longitudinal data ingestion.

Discovery topics:
- Which integrations are most expensive to maintain?
- How do they handle timestamps, units, duplicate events, missing data, and vendor changes?
- What is the operational cost of one new data source?
- What consent and user-authorization model do they require?
- What would need to be true before they would run a paid integration pilot?

A public multi-tenant API must stay disabled until identity, organization and subject ownership, authorization scopes, consent, tenant isolation, and adversarial cross-tenant tests exist. A `subject_id` is not an access-control boundary.

## Where to find the first people

### Consumer discovery

1. **T1D Exchange:** ask for the appropriate research, community, or patient-engagement route; request feedback recruitment guidance rather than access to member records. https://t1dexchange.org/
2. **Breakthrough T1D:** approach local/community engagement channels or events and ask permission before sharing a voluntary product-feedback invitation. https://www.breakthrought1d.org/
3. **Local diabetes educators and adult support groups:** ask an adult organizer or qualified educator whether they know adults who voluntarily participate in non-clinical product usability research. Do not ask a clinic to hand over patient lists.
4. **Existing diabetes-device communities:** seek moderator approval before posting. Be transparent that Axersa is an early prototype, do not imply endorsement, and never ask people to post glucose screenshots or medical records publicly.
5. **DFW health innovation ecosystem:** use Health Wildcatters' public programs and events to meet founders, operators, and health-tech advisors; treat this as relationship-building, not a guaranteed customer channel. https://healthwildcatters.com/

### Platform discovery

- Start with the existing partner map in `docs/partnerships/ECOSYSTEM_AND_PARTNER_MAP.md`.
- Use Tidepool's public data-platform and partner-integration materials to understand the interoperability landscape; do not claim a partnership. https://www.tidepool.org/data-platform
- Approach smaller connected-health teams with a one-page integration problem brief and ask for a 20-minute technical discovery conversation.
- Ask each conversation for one concrete next step: a sandbox payload, a documented integration problem, or an introduction to the person who owns integrations. Do not ask for patient data.

### People to recruit before building a large team

The first useful network is small:
- A few adult diabetes users who give recurring product feedback.
- One diabetes-domain advisor who can challenge assumptions and safety language.
- One experienced health-data/platform engineer who can review integration architecture.
- One privacy/security advisor before any real multi-user or enterprise data flow.
- A potential design partner's product or engineering owner.

Prefer scoped advisor or reviewer relationships before full-time hiring. Never represent an advisor, reviewer, or organization as committed until they explicitly agree.

## A practical first discovery cycle

These are proposed targets, not existing results:

| Activity | Initial target | Evidence to record |
|---|---:|---|
| Adult user interviews | 10–15 | Repeated pain points, current alternatives, privacy expectations |
| Prototype usability sessions | 5–8 | Task completion, confusion, time-to-understand, trust concerns |
| B2B integration interviews | 8–12 | Integration cost, buyer, urgency, technical requirements |
| Design-partner candidates | 2–3 | Named owner, defined workflow, written next step |
| Live provider proof | 1 authorized pathway | Successful account authorization, import, provenance, refresh, disconnect, error recovery |

Synthetic data is suitable for demo and interface usability. It is not customer proof. Mocked tests are not live provider proof. A conversation is not a partnership. A pilot is not a commercial contract unless the actual agreement says so.

## Business-model hypotheses

- **Consumer:** optional subscription for useful personal organization, integrations, exports, and premium experience.
- **Platform:** integration licensing, scoped API usage, or annual platform agreements for connected-health companies.
- **Enterprise:** larger agreements only when a specific institutional workflow is validated and implementation/security costs are understood.

Do not forecast valuation from a notional subscriber count. First verify repeat usage, retention, willingness to pay, integration economics, margins, and a credible buyer.

## Mental-health opportunity: separate thesis, not an Axersa pivot

Workplace mental health is a large and active category, but it is already served by established platforms such as Spring Health, Lyra Health, Modern Health, and employee-assistance providers. Spring Health describes an employer offering that spans prevention, care, coaching, crisis response, manager resources, and aggregated employer reporting. The 2027 Shortlister benefits report describes movement toward consolidation around EAP providers, including a 23% rise in EAP RFP activity during 2026 and slower RFP activity for standalone access/treatment networks.

A generic “AI mental health app for stressed employees” would enter a crowded category with difficult distribution, clinical-quality, trust, and enterprise procurement questions. A wellness app cannot fix understaffing, unrealistic deadlines, or poor management by itself.

If this concept is explored later, the more differentiated hypothesis is **workload and work-design intelligence**, not employee mental-state surveillance:
- Analyze transparent, non-clinical organizational conditions such as meeting load, after-hours work patterns, workload concentration, and repeated capacity mismatches.
- Give teams and leaders recommendations about work design, staffing, scope, and scheduling—not individual diagnoses or stress scores.
- Never inspect private employee messages to infer mental health.
- Never expose identifiable health data, individual stress predictions, or wellness participation to employers.
- Use voluntary participation, clear notice, data minimization, access separation, aggregation thresholds, and independent review.

The American Psychological Association's 2026 workplace-AI guidance specifically cautions against inferring employee mental health, emotion, personality, or engagement without a specific reason and reliable evidence. This is a serious design constraint, not a footnote.

**Decision:** keep Axersa focused on personal health intelligence and diabetes-first consumer proof plus the reusable platform core. Do not fold employee mental health into Axersa. If the workplace problem continues to look compelling after customer discovery, evaluate it as a separate company with its own buyer, product, privacy model, and evidence plan.

## Evidence references

- Spring Health, employer mental-health platform FAQ: https://www.springhealth.com/faq
- Shortlister, *The 2027 Wellness & Employee Benefits Report*: https://www.myshortlister.com/insights/2027-wellness-employee-benefits-report
- American Psychological Association, *Deploying AI Into Workplaces: What Leaders Need to Know* (2026): https://www.apa.org/pubs/reports/ai-workforce-full-report.pdf
- Lyra Health, *2026 Workforce Mental Health Forecast* (November 11, 2025): https://www.lyrahealth.com/announcement/lyra-healths-2026-workforce-mental-health-forecast-reveals-sharp-rise-in-mental-health-leaves/
