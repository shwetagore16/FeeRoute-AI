# Running and deploying FeeRoute AI

## Local operations

For Gmail delivery from the native Windows launcher, run ` .\.venv\Scripts\pythonw.exe -m scripts.configure_gmail ` from the project directory. Enter the Google sender address and its app password in the desktop window. FeeRoute checks the login over TLS and stores the credential in Windows Credential Manager under the current Windows user. Run the app under that same user. Use **Resend verification email** for an existing unverified account. To request one immediately after setup, add `--resend-for your-registration-address`. Google requires two-step verification for app passwords. [Google app password setup](https://support.google.com/accounts/answer/185833)

Compose exposes the app on loopback port 8047 and the Mailpit inbox on 8025. The first startup generates the PostgreSQL password inside a named volume. The app applies Alembic migrations before listening. PostgreSQL stores document bytes along with cases, so a database backup covers both. Preserve the password volume with the data volume when moving a local installation.

For the prepared Windows database, the following commands use the same database as the running application. Run the role command after the user has registered and verified their email. The local operator must independently verify a university’s instructions before registering its beneficiary and allowed providers in the administrator dashboard.

```powershell
.\.venv\Scripts\python.exe -m scripts.run_local --standalone-postgres --grant-role verified-user@example.com admin
.\.venv\Scripts\python.exe -m scripts.run_local --standalone-postgres
```

For native PostgreSQL on another machine, create a database owned by the application migration role and inject `DATABASE_URL` using a secret manager or service environment. Use the SQLAlchemy dialect `postgresql+pg8000`. Run `python -m scripts.run_local` from an activated environment. Use a separate terminal for the Vite development server. Set the backend’s `PUBLIC_ORIGIN` to the exact browser origin when using Vite’s proxy. In production, serve the built frontend and API from one origin.

## Cloud container deployment

1. Build the application image from this directory using `docker build -t feeroute-ai .`. Serve the same image for the release job and web service so the schema and application versions match.
2. Create a private managed PostgreSQL database. Configure restricted network access, encrypted storage, backups and a tested restore. Allow TLS to the database according to your database provider’s certificate settings. Store connection details in the deployment secret store.
3. Set `DATABASE_URL` or the `DB_HOST`, `DB_PORT`, `DB_NAME` and mounted `DB_PASSWORD_FILE` combination. File-based configuration uses database user `feeroute`. Set `PUBLIC_ORIGIN` to the externally reachable HTTPS origin. Set `MAIL_FROM`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_TLS=true`, `SMTP_USER` and `SMTP_PASSWORD` for your verified mail sender. Local development mail capture is for loopback only.
4. Run a single release task with `python -m alembic upgrade head`. Start the application container on port 8047 with `python -m uvicorn server.main:app --host 0.0.0.0 --port 8047 --no-access-log`. Route HTTPS traffic from your platform’s ingress to that port. Allow uploads up to 5 MiB. Give OCR sufficient CPU and memory and allow requests to finish within its processing timeout.
5. Verify the health endpoint, sign up a test user, use a verification link, save a case and reopen it after replacing the web instance. Restore a backup to a second database and check the same record. Assign the first administrator through a one-off operator job with `python -m server.manage EMAIL admin`.
6. Permit outbound HTTPS to the reference FX provider and, when enabled, only the required partner and RPC services. Keep email links, raw documents, signed checkout links, passwords and headers out of request logs and analytics.

The public `/api/health` route checks the HTTP service. `/api/ready` queries the database and verifies the migration revision. Use it as the web service’s readiness probe. The CI application job uses a separate PostgreSQL service, the contracts job uses Hardhat and the Compose job checks a saved session and case after restarting both containers. Run these jobs in your repository before promoting an image. No cloud service or CI run is provisioned by this checkout.

## Flywire sandbox setup

1. Ask your Flywire integration contact for access to education Pay by Link JSON, an assigned sandbox recipient portal, its billing currency, the shared digest secret, and a sandbox Payments API authentication key with retrieve and cancellation permissions. Have the partner confirm the callback version, a read-only billing amount and the required recipient fields for that portal. [Flywire sandbox testing](https://developers.flywire.com/education/Content/testing-sandbox-api-env.htm)
2. Have your administrator verify the corresponding university record independently. Copy its directory ID from the admin screen. Set server-only `FLYWIRE_DIRECTORY_ID`, `FLYWIRE_PORTAL`, `FLYWIRE_CURRENCY`, `FLYWIRE_SHARED_SECRET` and `FLYWIRE_API_KEY`. Restart the service. The status changes to “configured, sandbox verification required.” Credentials are never sent to the browser.
3. Provide the partner with your HTTPS staging origin and `/api/v1/integrations/flywire/webhook`. Confirm which secure callback fields your partner account returns and which student or invoice fields its portal requires. For a student or invoice reference field, set `FLYWIRE_REFERENCE_FIELD` to the portal-assigned field ID. FeeRoute sends the reviewed case reference in that field. A portal needing additional fields must be mapped and tested with the partner before use. [Flywire JSON checkout links](https://developers.flywire.com/education/Content/pay-by-link-json-links.htm)
4. Enter a **synthetic** eligible Flywire quotation for that university. Obtain a family approval. Create a sandbox session in Handoff. The server reserves an attempt, signs the JSON link request, and accepts the sandbox checkout host. The provider link has a one-day expiry. FeeRoute offers an existing link for ten minutes after creation. Confirm final fees on the hosted checkout. Reference FX and manually entered offers do not guarantee the partner’s checkout price.
5. Exercise a test payment using the partner’s sandbox tools. In Payments, reconcile the partner’s tracking reference. FeeRoute checks the signed notification and fetches the provider record independently. The reference, portal, currency and amount must match the reserved request. A redirect, an unknown outcome or a notification by itself cannot mark a payment delivered. Confirm delivered, failed and cancelled cases against the sandbox dashboard and retain redacted evidence before marking this integration verified. [Payments API](https://developers.flywire.com/education/Content/resource_payments.htm) · [Payment status notifications](https://developers.flywire.com/education/Content/notifications-payment-status.htm)

A definite cancellation or failure permits a new attempt with fresh approval. An interrupted link creation needs reconciliation before another attempt. If no provider reference exists, use the partner support channel to resolve the attempt. This adapter has no live settlement mode. Executable quotations from additional providers require their authorised APIs and commercial agreements.

## Reference FX and private rounds

The rate service requests publicly available daily observations for the selected currency against INR and caches them in PostgreSQL. The chart shows its source, data dates and last update. If the service is unavailable, the API labels an existing cache or returns an availability error. [Frankfurter](https://frankfurter.dev/)

Follow the [private round guide](../private/README.md) for supported chain, public eligibility inputs, local tests, deployment and wallet verification.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Docker reports HTTP 500 or lacks a Linux engine | Check `wsl --status` on Windows. This workstation reported that virtualization is disabled. The prepared standalone PostgreSQL launcher works locally. Use a virtualization-enabled machine or CI runner for the Compose restart check. |
| Workspace forms fail after changing hosts | Match `PUBLIC_ORIGIN` to the address in the browser, including scheme, hostname and port. Re-run the migration in the service’s database and sign in again. |
| Verification mail did not arrive | Compose captures development email at port 8025. The native local launcher prints the email directory. On a deployed host, check sender verification, TLS and SMTP configuration. |
| An invoice reads incorrectly | Inspect the source lines, select the right instalment and correct fields before comparison. Supply legible English images or an unencrypted 1–8 page PDF. Set `TESSERACT_CMD` to an installed Tesseract executable if needed. |
| All quotes are rejected | Check exact beneficiary, independently reviewed university, currency and net credit, all four charge entries, expiry and expected arrival. A previous ongoing or delivered request can also prevent a duplicate. |
| The checkout button is disabled | Check the current recommendation, approval, mapped institution/currency and integration connection status. See Payments for an existing attempt. |
| Private page says deployment required | Check the server’s Sepolia RPC and deployed contract address. Use the correct chain and a registered signer for the round. |
| Hardhat native runner cannot load on managed Windows | The normal contract lockfile targets the current Hardhat 2 runtime. Run the suite on Linux/CI, or use the local JavaScript EVM test procedure in the private guide. |
| Playwright cannot launch a browser | Run `npx playwright install chromium` or set `FEEROUTE_BROWSER` to an installed Chrome executable. Port 8051 must be available to the disposable test server. |
