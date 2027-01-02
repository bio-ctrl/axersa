# Axersa evidence matrix

**Last reconciled:** 2027-01-01  
**Rule:** Do not promote a roadmap item or synthetic test into a live integration, clinical result, or production-security claim.

| Function / claim | Evidence currently available | Evidence class | Status | What is still needed |
|---|---|---|---|---|
| FastAPI app starts | GitHub Actions boot-smoke job | CI software test | VERIFIED on named CI commits only | Repeat on latest PR head and target deployment |
| Existing unit/API suite | GitHub Actions pytest job | CI software test | Latest exact run recorded in STATUS.md | Continue on each change |
| Local voice capture | Browser SpeechRecognition start/stop + editable transcript | Source code + browser runtime | IMPLEMENTED; browser-dependent | Cross-browser/manual tests on supported secure origins; validate privacy disclosure |
| Raw audio not stored by Axersa | UI sends transcript text to ambient endpoint; no audio upload route | Code inspection | IMPLEMENTED BY DESIGN | Verify via network inspection in browser |
| Voice transcription runs fully on-device | Browser SpeechRecognition may use a browser/vendor service | No evidence | NOT CLAIMED | A separately selected, packaged on-device speech model would require implementation and platform testing |
| Dexcom OAuth/API | OAuth v3 client, refresh-token rotation, deterministic event IDs, unit normalization and mocked HTTP tests | Synthetic/mock software test | IMPLEMENTED; LIVE ACCESS NOT VERIFIED | Registered app, approval, credentials, sandbox and user-authorized live verification |
| Oura OAuth/API | OAuth v2/PKCE client, refresh-token rotation, pagination and mocked HTTP tests | Synthetic/mock software test | IMPLEMENTED; LIVE ACCESS NOT VERIFIED | Registered app, consent, live account test and rate-limit behavior in provider sandbox/live access |
| Abbott Libre access | Signed normalized partner ingress | Code/interface only | DIRECT VENDOR CONNECTOR NOT IMPLEMENTED | Abbott-authorized client, whitelist, contract and end-to-end partner relay |
| Garmin Health access | Signed normalized partner ingress | Code/interface only | DIRECT VENDOR CONNECTOR NOT IMPLEMENTED | Garmin Enterprise access and end-to-end authorized relay |
| Apple HealthKit | Swift bridge source and Info.plist fragment; Python API accepts Apple HealthKit source values | Source + API tests | XCODE BUILD NOT VERIFIED | Native iOS target, entitlement, signing, permission UX, device test, authenticated upload transport |
| Encryption at rest | Fernet for new sensitive rows, OAuth tokens and new audit payloads; tests inspect stored database values | CI software test | IMPLEMENTED FOR NEW ROWS WHEN KEYS ARE CONFIGURED | Key rotation, KMS, full-disk/backup/log protection, legacy-data migration review |
| Network-bound startup guard | Requires single-admin auth, encryption, Secure cookies, signed ingress secret and rejects legacy plaintext database | CI/API test | IMPLEMENTED | Trusted reverse proxy/TLS/rate-limit and penetration testing |
| Daily 0–100 value | Deterministic data-coverage formula and tests | Synthetic software test | IMPLEMENTED; NOT A HEALTH SCORE | Usability/comprehension research if retained |
| State explanations | Deterministic rule and extrapolation provenance | Synthetic software test | IMPLEMENTED; NOT A MEDICAL PREDICTION | Do not imply clinical validity |
| Clinical validation | No prospective clinical study or clinical endpoint evidence | None | NOT STARTED | Intended-use/regulatory assessment and qualified independent research protocol |
| HIPAA/security compliance | No full Security Rule risk analysis, BAA review, or independent audit in repository | None | NOT ASSESSED / NOT CLAIMED | Formal organizational review and applicable safeguards |
| Production reliability | No independent load, backup-restore, disaster-recovery, or uptime evidence | None | NOT VERIFIED | Operational test plan, monitoring, incident response, restore exercises |

## Evidence labels

- **SYNTHETIC:** fabricated, deterministic test data; never patient or field evidence.
- **SANDBOX:** source-provider sandbox data and approved test credentials.
- **LIVE AUTHORIZED SOURCE:** live records from an account and integration the provider/user authorized.
- **CI SOFTWARE TEST:** automated code-path verification; not proof of real-world accuracy or provider availability.
- **CLINICAL STUDY:** separately approved human-subject research with pre-specified protocol and independent oversight.
