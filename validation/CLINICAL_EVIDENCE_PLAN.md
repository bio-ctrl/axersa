# Clinical and intended-use evidence plan

**Status: NOT STARTED — no clinical validation has been performed.**

Axersa currently provides software for user-controlled import, organization, and display of biometric/context observations. Its daily 0–100 value is a **data-coverage index**. Its signal labels and straight-line trajectory are software descriptions, not validated clinical predictions. Do not use them to diagnose, treat, dose medication, triage emergencies, assess fitness for duty, or guide a health decision.

## 1. Freeze the intended use before any clinical claim

For each planned function, record:

- the exact user and operator population;
- the intended decision, if any;
- whether the function is informational, wellness-oriented, clinical decision support, or a medical-device function;
- the measurements and populations it was designed for;
- foreseeable errors, missingness, device/source differences, and user misunderstandings;
- the claims that are expressly prohibited.

A change from “organize observations” to “predict, diagnose, recommend, or guide treatment” is a material intended-use change. Pause product claims and obtain an appropriate regulatory assessment before implementing or marketing that function.

## 2. Separate engineering verification from clinical validation

### Engineering verification (software-only)

Can be conducted without participants or health recommendations:

- schema validation, units, timezone handling, source attribution, duplicate handling;
- provider API mapping using vendor-approved sandbox or synthetic responses;
- encryption/decryption, key-loss, backup/restore, and audit-chain tests;
- voice permission, stop/start, transcription review, and transcript-storage consent paths;
- data completeness, missing fields, and malformed-input handling;
- cross-browser, mobile, accessibility, and performance testing;
- reproducible builds and versioned test fixtures.

Record each test with the commit SHA, environment, command, outcome, artifact, reviewer, and evidence class (SYNTHETIC, SANDBOX, or LIVE AUTHORIZED SOURCE).

### Clinical/real-world validation (not performed)

Any future study involving people, clinical outcomes, or medical claims requires a separate protocol authored and overseen by qualified adult clinical/research professionals. That process may require institutional ethics review/IRB determination, informed consent, privacy and data-use approvals, a defensible comparator/reference method, pre-specified endpoints, statistical analysis, adverse-event handling, and independent review. The required design and regulatory obligations depend on the intended use and jurisdiction; they cannot be replaced by synthetic data, model outputs, a hackathon demo, or a successful CI run.

No one should use Axersa to alter treatment, medication, insulin, eating, exercise, or urgent-care decisions during any software test. A clinical study must use its approved protocol and the participants' usual care arrangements.

## 3. Potential future evidence sequence

1. **Requirements and risk analysis:** freeze user needs, outputs, source/device assumptions, hazards, and claims.
2. **Analytical/software performance:** validate units, timestamps, source mapping, completeness, missingness, repeatability, and failure behavior against controlled reference datasets.
3. **Usability and comprehension:** independently assess whether users understand the difference between data coverage, observations, and medical conclusions.
4. **Prospective study design (if clinically intended):** qualified researchers determine study design, population, comparator, endpoints, sample size, power, analysis plan, oversight, and approvals before enrollment.
5. **Independent review and regulatory assessment:** evaluate evidence against the proposed intended use and claims before any clinical marketing or deployment.

## 4. Regulatory and evidence references

- [FDA — Clinical Decision Support Software Guidance (January 2026)](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/clinical-decision-support-software)
- [FDA — Digital Health Policy Navigator](https://www.fda.gov/medical-devices/digital-health-center-excellence/digital-health-policy-navigator)
- [FDA — Digital Health Technologies for Remote Data Acquisition in Clinical Investigations](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/digital-health-technologies-remote-data-acquisition-clinical-investigations)
- [HHS — Security Rule risk analysis and risk management](https://www.hhs.gov/hipaa/for-professionals/faq/what-is-the-difference-between-risk-analysis-and-risk-management-in-the-security-rule/index.html)

These references are signposts, not a determination of Axersa's legal classification or compliance.
