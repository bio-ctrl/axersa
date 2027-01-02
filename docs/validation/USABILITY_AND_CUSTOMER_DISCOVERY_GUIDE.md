# Axersa — Usability and Customer Discovery Guide

**Use:** early product discovery and non-clinical usability review.  
**Data rule:** use synthetic records; do not ask participants to upload health records.

## 1. Research objective

Understand whether people can use Axersa to bring together source-attributed glucose observations, wearable signals, and self-selected context—and whether the experience is understandable and worth returning to.

This is product discovery, not clinical research, diagnosis, treatment evaluation, or a study of health outcomes.

## 2. Who to speak with

For the initial discovery cycle, prioritize adults with relevant lived experience, caregivers who voluntarily support adults, diabetes educators, and health-technology product professionals.

Do not recruit minors into this project's data collection. Do not request names of clinicians, medical-record identifiers, screenshots of health apps, glucose exports, medication lists, or any other personal health records.

A parent/guardian and qualified privacy/legal adviser should review any plan that later involves real participant information, minors, formal research, compensation, or institutional review.

## 3. Opening script

“Thank you for reviewing an early software prototype. Axersa is intended to organize information from sources a person chooses to connect and make the source, timestamp, unit, and missing information easier to inspect. This is not a medical tool and we are not evaluating anyone's health. Today we will use synthetic example records. Please do not share personal health information. You can skip any question or stop at any time. We are testing the product, not you.”

## 4. Discovery questions

Ask about workflows and friction, not diagnosis or treatment:

1. Which apps or devices do you currently have to move between to review information?
2. What makes it difficult to understand where a measurement came from?
3. When you review a timeline, what source, timestamp, unit, or freshness details do you need?
4. What information do you usually have to remember or write down separately?
5. Which parts of a combined record would save time, and which would create noise?
6. What would make you distrust a data summary?
7. What would make you comfortable—or uncomfortable—connecting a source?
8. What should always remain under the user's control?
9. What would make you come back to a product like this?
10. What existing product or workflow already solves this well?

Do not steer participants toward validating the idea. Invite criticism and ask for examples without collecting private medical details.

## 5. Moderated tasks

Use a fictional, clearly labeled dataset with no real identifiers or clinical interpretation.

| Task | Success condition |
|---|---|
| Find the source for an observation | Participant identifies the displayed source |
| Find when it was recorded | Participant reads the exact timestamp and timezone |
| Find the measurement unit | Participant distinguishes the unit from the value |
| Identify a missing field | Participant understands that missing means not recorded |
| Check a provider status | Participant distinguishes connected, configured, and unavailable |
| Add context | Participant understands consent for local storage |
| Review external processing | Participant can explain the separate opt-in |
| Ask Axi about provenance | Axi answers from the record or says information is absent |
| Disconnect a source | Participant understands local token removal versus vendor-side authorization |

Do not ask participants whether a glucose reading is safe, whether a treatment should change, or whether a product output improved their health.

## 6. What to record

Capture only:
- Session code (random, non-identifying).
- Date and moderator.
- Product build/commit.
- Task completion: yes/no/assisted.
- Approximate task duration.
- Confusion points and participant wording, paraphrased without identifiers.
- Usability issue severity and reproducibility.
- Whether the participant would choose to return and their stated reason.

Do not record names, email addresses, health records, glucose values, medication information, audio, video, or screenshots of real health apps.

Ask permission before taking notes. Do not record a session by default.

## 7. Analysis

For each issue, record:
- Task affected.
- What the user expected.
- What happened.
- Evidence from the session.
- Frequency across sessions.
- Impact on task completion or trust.
- Proposed fix.
- Verification test.

Separate observations from interpretation. A single quote is not a market trend; five usability sessions are not product-market fit.

## 8. Session close

“Thank you. We are testing whether the product is understandable and useful, not making claims about health outcomes. Please don't send personal health records after the session. We will use your feedback to improve the workflow.”

## 9. Go/no-go questions

- Can people explain what Axersa does in their own words?
- Can they identify source, timestamp, unit, and missingness without coaching?
- Do they understand the source connection and consent states?
- Does Axi help them inspect the record without making unsupported claims?
- Is there a repeated task that creates enough value to motivate voluntary return use?
- What must be fixed before any supervised design pilot?

Do not move to real health-data testing until the identity, access, privacy, security, retention, deletion, and legal review gates are met.
