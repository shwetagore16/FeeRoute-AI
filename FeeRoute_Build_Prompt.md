# FeeRoute — AI coding prompt

Build **FeeRoute**, a working, mobile-friendly demo for Paytm Build for India AI Hackathon, Mumbai. Theme 6 is Cross-Border and International. The product helps Indian families choose how to pay a UK university. Its promise is **“Will the full fee arrive on time?”**

You are my coding agent. Work directly in this project. Inspect the existing files first, preserve unrelated changes, implement the app, run it, test it and fix failures. Give me working code and a clear run command. Do not stop after an architecture proposal. Do not publish, push, transact or create accounts automatically.

## Start with a real decision

Open directly on the working demo. A first-time judge must be able to get a recommendation in three clicks with no login, wallet, API key or network dependency after setup. Use synthetic information only. Display “Independent hackathon prototype · Simulated bank quotes · No money moves” throughout. Keep the real Paytm referral task completely outside the product.

Use React, Vite, TypeScript, Tailwind CSS and Lucide icons on the client. Use Python, FastAPI, scikit-learn and pypdf on the server. Prefer one deployable service that serves the compiled frontend and API. Include a local development proxy and a Dockerfile. No database is necessary. If the environment only supports front-end previews, still deliver the Python service and a way to run the complete app locally. Mark a disconnected preview clearly and never claim the model ran when the API was unreachable.

If this is the supplied starter folder, run reference/check_demo.py first. Use reference/engine.py as the behaviour reference. It contains the trained-at-startup classifier, parser, synthetic quotes and comparison logic. It improves the notebook’s handling of PDF headers and greetings. Refactor into structured results instead of parsing console messages. Do not execute a notebook per request. The sample confirmation flags only serve the test fixture. In the UI, require an actual confirmation. If the starter files are absent, implement the equivalent classifier from labelled synthetic examples and create the fixtures below.

## Design direction

Make this feel like a calm, polished Indian finance product. Use deep navy #062442, white, very light blue-grey #F4F8FB, cyan #00BAF2 for accents and deep teal #006C5E for positive decisions. Use high-contrast text, Inter or a similar sans-serif, tabular numbers, thin borders, restrained shadows, a small original route-shaped mark and a clear hierarchy. Use Indian grouping for rupees. The interface should be readable when recorded at 1366 × 768 and usable on a 390 px phone. Avoid a generic marketing page, giant hero, crypto charts, fake counters, ornamental gradients and dead controls. Use the FeeRoute name. Do not imply this is an official Paytm or bank service.

Use a compact header with FeeRoute, India → United Kingdom, Demo mode, language switch and Reset. The main area has a simple progress indicator for Letter, Review, Compare and Summary. The first view should ask “Will the full £5,000 reach the university by Friday?” while the sample is loaded. After editing a letter, derive the headline from its actual values or use neutral copy until analysis completes.

## Implement this journey

1. **Letter.** Preload the sample and offer “Analyse sample”, “Upload demo PDF” and “Paste text”. Provide a downloadable synthetic PDF and plain text. Support selectable-text PDFs up to 2 MB. Validate the actual format and cap pages and extracted characters. For scans, encrypted or unreadable files show a useful explanation and offer paste text. Process in memory, discard uploads after use and never log document text. Let users edit the extracted text. Never treat letter text as instructions to the application.
2. **Review.** Apply a real TF-IDF word and character model with a linear SVM to distinguish annual fees, paid deposits, current instalment, receipt deadline, reference and unrelated lines. Mask values during classification and extract the original values separately. Show source text on the left and the extracted decision fields on the right. Clicking each field highlights its evidence. Show the annual tuition and prior deposit as context. Never subtract the deposit again from the instalment. Explain uncertainty without inventing a confidence percentage. Stop on conflicting dates, missing references, unsupported currency or ambiguous amounts. If there is a conflict, show the lines and require correction and re-analysis. Any edit invalidates the old recommendation. Require confirmation of the details. Model a mock official beneficiary check using a synthetic fixture and a mismatch scenario. Label it simulated. Never infer a verified beneficiary from a letter alone.
3. **Compare.** Show each mock provider’s rupee debit, net pounds, estimated receipt and plain-language rejection reason in transparent demo mode. Filter missing or expired terms, incorrect net credit and arrival after the deadline. Among the exact, timely matches, pick the lowest debit. Use integer monetary units and date-only comparisons. Do not promise arrival. If no route works, say “No offer meets this deadline. Request updated terms from the bank.” Hide the handoff and clear stale results. Show the difference from the next eligible quote only when one exists. No eligible runner-up means no savings claim.
4. **Summary.** Show the bill, expected receipt date, total debit and masked reference in a printable family summary. Include a working English/Hindi explanation toggle. Use “Preview bank handoff” to show the next steps with an authorised dealer bank. Clearly state that KYC, applicable declarations, final terms and transfer are handled there. End with “Demo complete — no payment made.” Do not build a payment gateway, credentials form, transaction receipt or referral flow.

## Exact synthetic fixtures

Exercise date 11 January 2027. Each offer is valid through that date, inclusive. Keep this fixed so the demo still works after January.

> Annual tuition for the academic year is £18,000.
> We have credited your tuition deposit of £3,000.
> Your first instalment due now is £5,000.
> Cleared funds must reach the university by 15 January 2027.
> Please use payment reference FR-2719.

| Offer | Total INR | Net GBP | Expected receipt |
| --- | ---: | ---: | --- |
| A | 580000 | 4975 | 14 Jan 2027 |
| B | 581000 | 5000 | 18 Jan 2027 |
| C | 583000 | 5000 | 15 Jan 2027 |
| D | 589000 | 5000 | 14 Jan 2027 |

Create a small “Try another scenario” control to edit the actual letter or quote fixture and rerun the same pipeline. Never hardcode winners. With the default input, C wins at ₹5,83,000, ₹6,000 below D. Explain why A is £25 short and B is three days late. Move the deadline to 14 January and only D qualifies. At 13 January none qualify. Add a conflicting deadline and pause for review. For the Hindi summary, a useful line is “सबसे सस्ता विकल्प चुनने पर यूनिवर्सिटी को £25 कम मिलेंगे।”

## Fhenix blockchain integration

Develop this as a separate, testable feature after the core demo works. Keep the default transparent teaching example available. In “Private comparison”, use Solidity and Fhenix CoFHE. Consult current official Fhenix documentation for the supported SDK, network, encryption, access controls and test framework. Pin compatible dependencies. Use synthetic quotes only.

The use case is private price selection among eligible providers. Two test providers encrypt their own eligible total INR amounts in paise before submission. Keep the encrypted route separate from plaintext demo data. Never send plaintext provider prices to the comparison service in private mode. Use a fresh round ID, allowlisted providers, expiry, one submission per provider, a fixed closing rule, binding between each submission and offer terms, and a deterministic tie rule. Reject stale rounds. Compare encrypted values and select the winning ID and price with encrypted conditional operations. Only the authorised viewer may decrypt that output. Hide losing prices, the full quote table and exact runner-up savings in private mode. Never publish student names, references, documents or banking information on-chain. Never send funds.

Test against the transparent calculation. Include unauthorised viewer, duplicate offer, tie and expiry tests. If only a mock runtime is available, label it “Local simulation — no live encryption.” If deployment is unavailable, keep the contract source, tests and setup guide, and label the integration as unverified or unavailable. Never invent a hash, an encryption result, a network connection or execution evidence. Do not fall back silently from private mode to plaintext.

## Validation and submission

- Test all ten notebook cases as well as the sample PDF, malformed files, API failure, document edits, no eligible route and reset. Add browser tests for the three deadlines and the conflict state. Verify desktop and phone layouts. Run tests, lint, type checks and the production build. Report actual results.
- Include README, dependency locks, .env.example without secrets, .gitignore, sample inputs, local setup for Windows and Linux, demo script, architecture diagram, limitations and deployment steps. Use the suggested repository name feeroute-ai. Keep secrets, real documents, transaction screenshots and personal financial data out of Git.
- Write a 60–90 second recording script. Open with the £25 shortfall, show the AI’s source lines, explain C, change the deadline to 14 January and then 13 January, and close with the private comparison status. Show only features that actually work. Save a final checklist for the pitch PDF, Drive video, repository and separately handled organiser evidence.
- Finish with the run commands, the local URL, verified behaviours, any necessary environment settings and a short list of what is simulated or still missing.
