# FeeRoute AI

**Will the full tuition instalment reach the university by Friday, and how many rupees will it cost the family?** FeeRoute reads the fee letter, lets a student check each figure against its source, and compares bank quotes against the university’s receipt deadline. A parent or sponsor can review the same figures before approving a route.

Built for the **Paytm Build for India AI Hackathon, Mumbai · Cross-Border and International**. The guest exercise uses fictional offers. Live transfers are disabled.

[Run locally](#run-locally) · [Try the guest case](#try-the-guest-case) · [Architecture](docs/ARCHITECTURE.md) · [Validation report](docs/VALIDATION.md) · [CI runs](https://github.com/shwetagore16/FeeRoute-AI/actions/workflows/ci.yml)

![FeeRoute comparing four fictional bank quotes. Offer A leaves the university £25 short, B arrives three days late, and C is the lowest eligible offer at ₹5,83,000.](docs/guest-comparison.png)

## Try the guest case

The sample letter mentions **£18,000** in annual tuition, a **£3,000** deposit already credited, and **£5,000** due now. Paying the wrong figure is one way to get this decision wrong. Picking the lowest headline price is another.

1. Start FeeRoute using the commands below, then open the [guest exercise](http://127.0.0.1:8047/#/guest). It works without an account, wallet or API key.
2. Select **Analyse sample**. Click the instalment or deadline to see the sentence it came from. Confirm the details, then select **Compare offers**.
3. Select **Try another scenario** and move the deadline. Reanalyse and compare the same offers. Open **Family summary** to read the Friday decision in English or Hindi.

| When must £5,000 arrive? | What the same four quotes produce |
| --- | --- |
| Friday, 15 January 2027 | C delivers the full fee for **₹5,83,000**, ₹6,000 below the other eligible offer. |
| Thursday, 14 January 2027 | Only D qualifies, at **₹5,89,000**. There is no second eligible quote against which to claim savings. |
| Wednesday, 13 January 2027 | No offer qualifies. FeeRoute asks the family to request updated terms. |

The exercise uses a fixed quote date so the result is reproducible. You can also upload the [sample fee letter](samples/Fee_Letter.pdf) or try the [conflicting deadlines](samples/Conflicting_deadlines.txt) to see where the review stops for a correction.

## Run locally

### Docker Compose

Start a Linux container engine, then run these commands with Git and Docker Compose installed.

```sh
git clone https://github.com/shwetagore16/FeeRoute-AI.git
cd FeeRoute-AI
docker compose up --build
```

| Open on this machine | Purpose |
| --- | --- |
| [FeeRoute](http://127.0.0.1:8047) | Start the guest exercise or create a student or sponsor account. |
| [Mailpit inbox](http://127.0.0.1:8025) | Open local verification and recovery messages for accounts you create in Compose. |
| [API documentation](http://127.0.0.1:8047/api/docs) | Explore the FastAPI endpoints and request schemas. |

Compose starts the app, PostgreSQL and Mailpit, and applies the database migrations. Stop with `docker compose down`. The database stays in its named volume for the next start.

### Windows with Python and Node.js

For a single-user trial with SQLite, use **Python 3.11** and **Node.js 22**. Run these commands from the cloned project directory in PowerShell.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
npm.cmd ci
npm.cmd run build
.\.venv\Scripts\python.exe -m scripts.run_local --sqlite
```

Open [FeeRoute on port 8047](http://127.0.0.1:8047). The native launcher saves development email in `.local-state/mail/`. Open the newest message for your address and follow its link. Once verified, go straight to **Sign in**. For inbox delivery, configure an SMTP sender or use the optional Windows Gmail setup. [Email and deployment settings](docs/OPERATIONS.md)

## Inside a tuition case

| Step | What the student or sponsor can check |
| --- | --- |
| **Read the bill** | Upload a PDF, image or text file. Local English OCR handles scans. The classifier and extraction rules identify candidate amounts and dates, and each field keeps its source line for human review. |
| **Check the beneficiary** | Match the payment instructions against a university record reviewed by an administrator. An unresolved match prevents a recommendation. |
| **Compare written quotes** | Enter or upload provider terms. FeeRoute checks the amount reaching the university, expected receipt, quote validity and charges, then ranks qualifying offers by total INR debit. A missing charge stays unknown. |
| **Decide together** | Invite a verified sponsor to approve, reject or request corrections. Download a PDF summary. Editing reviewed terms invalidates the earlier approval. |

Students and sponsors can register themselves. An operator grants administrator and provider roles after account verification. The [90-second walkthrough](docs/PRESENTATION.md) covers the signed-in journey.

## How it works

React and TypeScript provide the review interface. FastAPI serves the built frontend and handles document processing and case access. PostgreSQL stores cases, source documents, revisions and decisions. The guest exercise runs separately from signed-in cases. [Architecture, data model and API](docs/ARCHITECTURE.md)

The document model uses word and character TF-IDF features and a linear SVM trained on a small, versioned synthetic corpus. Rules interpret the financial fields, and the student confirms them. Quote ranking uses explicit checks and integer minor units. You can inspect the [model and training examples](reference/engine.py), [document pipeline](server/intelligence.py) and [workspace comparison logic](server/workspace.py).

| Integration | What you can reproduce |
| --- | --- |
| **Exchange rates** | The workspace displays dated reference rates from Frankfurter, with a cache for previously retrieved observations. Bank quotes supply the terms used for the decision. |
| **Flywire** | Local tests exercise the handoff and reconciliation logic. A hosted checkout needs partner sandbox credentials, a configured portal and a reachable callback. [Operations guide](docs/OPERATIONS.md) |
| **Private quote comparison** | A separate Solidity project compares two encrypted provider quotes with CoFHE. The local suite uses mock contracts. A public Sepolia run requires a deployment and participating wallets. [Contract setup and tests](private/README.md) |

## Reproduce the checks

From the project root, using the Python environment and npm dependencies installed above:

```powershell
.\.venv\Scripts\python.exe reference/check_demo.py
.\.venv\Scripts\python.exe -m pytest -q tests
npm.cmd run lint
npm.cmd run test:components
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd run test:browser
```

The reference check runs the fixed guest decisions. The API suite exercises account, document, quote and approval flows. Playwright runs desktop and phone journeys against a disposable server on port 8051. For PostgreSQL, container restart and contract checks, see the [CI workflow](.github/workflows/ci.yml) and the [validation report](docs/VALIDATION.md).
