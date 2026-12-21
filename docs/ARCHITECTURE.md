# Architecture and API

## Request flow

```mermaid
flowchart LR
    Student[Student browser] --> API[FastAPI and session guard]
    Parent[Parent browser] --> API
    Staff[Admin browser] --> API
    API --> DB[(PostgreSQL)]
    API --> Extract[PDF text / English OCR]
    Extract --> ML[TF-IDF and Linear SVM / financial rules]
    ML --> Review[Extracted fields and evidence lines]
    Review --> DB
    API --> FX[Frankfurter public rates]
    API --> Mail[SMTP / local verification inbox]
    API --> Partner[Flywire sandbox]
    Partner -->|Signed callback followed by API lookup| API
    Wallet[Provider or viewer wallet] -->|CoFHE SDK and signed transactions| Chain[Sepolia comparison contract]
    API -->|Check receipt by hash| Chain
    Guest[Guest browser] --> Demo[Stateless fictional exercise]
```

The browser uses React Router, TanStack Query, Tailwind, Framer Motion, Lucide and Recharts. FastAPI serves the built bundle from the same origin. PostgreSQL stores original document bytes, extracted text and human corrections under case ownership. The guest endpoints do not write authenticated case records.

The classifier scores financial lines using word and character TF-IDF features. Local rules identify currencies, amounts, quoted charges, deadline candidates and source lines. Missing or conflicting terms require review. The current instalment is an explicit reviewed amount. The deposit and the annual tuition remain separate evidence. Native PDF text takes priority, with local image rasterisation and OCR for scans.

The recommendation service uses integer minor units, the university directory, quoted destination credit, expiry, arrival, fees and the case deadline. The lowest complete INR debit wins among eligible offers. Savings use the next eligible offer. Each family decision binds to the recommendation and case revision. The handoff service checks them again before reserving a partner request.

## Database relationships

```mermaid
erDiagram
    USERS ||--o| STUDENT_PROFILES : has
    USERS ||--o| PARENT_PROFILES : has
    USERS ||--o{ SESSIONS : opens
    USERS ||--o{ ACCOUNT_TOKENS : requests
    USERS ||--o{ TUITION_CASES : owns
    UNIVERSITIES o|--o{ TUITION_CASES : verifies
    TUITION_CASES ||--o| PAYMENT_DEADLINES : sets
    TUITION_CASES ||--o{ DOCUMENTS : contains
    DOCUMENTS ||--o{ DOCUMENT_FIELDS : supports
    TUITION_CASES ||--o{ BANK_OFFERS : compares
    BANK_OFFERS ||--o{ FEE_BREAKDOWNS : itemises
    TUITION_CASES ||--o{ RECOMMENDATIONS : versions
    BANK_OFFERS o|--o{ RECOMMENDATIONS : wins
    TUITION_CASES ||--o{ CASE_SHARES : grants
    USERS o|--o{ CASE_SHARES : accepts
    CASE_SHARES ||--o{ FAMILY_APPROVALS : permits
    RECOMMENDATIONS ||--o{ FAMILY_APPROVALS : receives
    RECOMMENDATIONS ||--o{ PAYMENT_REQUESTS : supports
    TUITION_CASES ||--o{ PAYMENT_REQUESTS : initiates
    PAYMENT_REQUESTS ||--o| PAYMENT_REQUEST_TERMS : freezes
    PAYMENT_REQUESTS ||--o{ PROVIDER_EVENTS : records
    USERS ||--o{ BLOCKCHAIN_ROUNDS : bookmarks
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ AUDIT_LOGS : generates
```

Exchange rates use a unique currency pair, observation date and source. Rate-limit buckets use a hashed client key. Raw session and invitation tokens are delivered to the intended client and only their digests are stored in the database. The authorised parent can read the shared summary and PDF. Access to raw uploaded documents stays with the student. The chain history records publicly verifiable transactions that the signed-in user saved. It does not attest ownership of a wallet.

## API reference

The complete schemas, methods and validation constraints are available at [Swagger UI](http://127.0.0.1:8047/api/docs) and [OpenAPI JSON](http://127.0.0.1:8047/openapi.json). Prefix the following routes with `/api/v1`. The frontend sends its HTTP-only session cookie and `X-FeeRoute: workspace` for mutations. Browser origins must match `PUBLIC_ORIGIN`. Webhooks authenticate the exact raw body using the partner signature.

| Workflow | Routes |
| --- | --- |
| Session and identity | `POST /auth/register`, `/auth/verify`, `/auth/login`, `/auth/logout`, `/auth/forgot`, `/auth/reset`. Read, edit or delete `/me`. |
| Security | `GET /me/security` and `DELETE /me/sessions/{sid}`. |
| Case and review | `GET/POST /cases`, `GET /cases/{id}`, `PUT /cases/{id}/facts`. Mutations to reviewed terms require the current revision. |
| Evidence | `POST /cases/{id}/documents?revision=N&consent=true` accepts raw PDF/image/text bytes and the corresponding Content-Type. Read or delete a document under that case. Patch a source-backed field with `PATCH /cases/{id}/documents/{doc}/field`. |
| Comparison | `GET /universities`, `POST /cases/{id}/offers`, `DELETE /cases/{id}/offers/{offer}`, `POST /cases/{id}/recommend`, `GET /fx/{base}`. Offer inputs use major units, stored values and comparison totals use minor units. |
| Family | `POST /cases/{id}/shares`, `POST /shares/accept`, `DELETE /cases/{id}/shares/{share}`, `POST /cases/{id}/approvals`, `GET /cases/{id}/report.pdf`. |
| Partner | `GET /integrations`, `POST /cases/{id}/handoff`, `GET /payments`, `POST /payments/{id}/reconcile`, `/cancel`, `/retry`, `POST /integrations/flywire/webhook`. |
| Private comparison | `GET/POST /blockchain/history`. The backend checks chain, receipt success and destination against the configured deployment. Encrypted submissions and viewer authorisation use the wallet SDK directly. |
| Operations | `GET /notifications`, `POST /notifications/read`, `GET /admin`, `POST /admin/universities`. |

A stale revision or mismatched provider record returns 409. An inaccessible case returns 404. A missing session returns 401. Missing integration configuration returns 503. No API response substitutes a payment receipt for an unverified provider state.
