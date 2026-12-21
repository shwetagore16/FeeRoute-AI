# Implementation checklist and initial inventory

The 17-section full application brief governs this work. The former synthetic workflow remains a separate guest exercise.

| Area | Existing implementation | Implementation and acceptance check |
| --- | --- | --- |
| Client | Letter, ReviewPanel, Results, Scenario and RouteArt with a four-step in-memory journey | Preserve guest route. Connect account, case, family, quote, tracking, report and administration routes to persisted records. |
| Server | Three stateless POST handlers and a health check | Add session authentication, roles, scoped case access, rate limits, database transactions and migrations. |
| ML | Startup TF-IDF plus LinearSVC over synthetic English sentences. Selectable-text PDFs only | Add OCR and source-indexed extraction for other currencies, institutions, documents and instalments. Require reviewed facts. |
| Quotes | Four fictional offers, fixed exercise date, hardcoded directory and match scenario | Isolate fixtures. Compare user quotes on the current date with exact net credit, eligibility and independent beneficiary evidence. |
| Storage | None | Implement PostgreSQL relations and migrations. Verify ownership and persistence. |
| Family and payments | Printable guest summary and explanatory bank handoff | Add expiring invitations, revision-bound approvals, authenticated reports, provider status and verified events. |
| Private comparison | Compiled two-provider Solidity contract, SDK helper and test source. Browser shows availability only | Add cancellation, events, testnet deployment and wallet interaction. Verify only on configured networks. |
| Operations | Dockerfile, Python and npm locks, backend tests, 10 desktop/phone browser tests | Add Compose, mail capture, CI, deployment instructions and observed validation evidence. |

The synthetic confirmation and beneficiary scenario are client-selectable in the guest API. They must never authorise a saved case, beneficiary or financial action. The existing family handoff, private availability screen and simulation controls were intentional demo endpoints. There were no authenticated pages, external connections or database migrations.

