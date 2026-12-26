# STRATUM AI V6

## Prism and Business Pulse

The Emerald Skyline login illustrates product profit and animates once on page load. The welcome screen illustrates how revenue and costs determine profit. After you import records, Business Pulse uses your selected period. Choose a metric to explore its monthly trend, product contributions and source rows.

After sign-in, select **Upload CSV** and review detected columns and currency before saving. Use the account menu → **Business details** for optional business information. No sample dataset is included. Uploaded files confirmed by a signed-in user are saved as business records.

Business Pulse filters apply to its three metrics, source rows, bridge and cost simulation. Other tools, including the latest AI brief, use the full saved workspace. Cost changes apply proportionally to direct costs and operating expenses at fixed revenue. Reset or reload to clear the assumption. Prism adapts to desktop and phone layouts and respects the reduced-motion preference.

## Intelligence Workspace

After importing records, select **Open Intelligence Workspace** from Business Pulse (or Intelligence → Intelligence Workspace). Explore the six interactive business components and exact monthly trend values. Select **Record cutoff** to analyze only data through a recorded month. Each component and specialist has an Ask Copilot action that fills a relevant question. Submit the question to view evidence and calculation-backed charts. Forecast estimates require sufficient consecutive recorded months; incomplete months may distort trends.

Five specialist perspectives cover financial analysis, risks, growth, forecasting and decision investigation. Calculated evidence is always available. For optional generative commentary, enable a browser model in the Copilot, then select **Run local AI reviews**. Reviews use sequential role-prompted calls to the same on-device model, and can be stopped using the model controls. Citation validation checks format and source identifiers, not factual entailment. The optional Ollama answer mode uses the same cutoff-scoped evidence and returns separately labeled unverified prose. These tools do not autonomously execute business actions or write to saved records. No paid inference API is needed; the browser model needs a compatible WebGPU device and its initial model download. Saved document retrieval is not date-scoped.

**Simulate. Predict. Decide.** A local-first, independent business intelligence and decision simulation platform (v6.0.0 · Prism).

## Quick start (Windows)
**Easy launch** Extract the entire ZIP, then double-click `START_STRATUM.bat` in the extracted folder. It creates an isolated Python environment, installs missing packages, starts the app on a free loopback port and opens the browser after the app responds. Keep the command window open. Python 3.11+ (3.12 recommended) must already be installed. First-time dependency installation requires internet.

**Manual setup** Install Python 3.12 and open PowerShell in the extracted `stratum-ai` directory.
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open **http://127.0.0.1:8000**. Run SETUP_LOGIN.bat to configure verification before creating an account on Windows. Use START_STRATUM.bat to load the saved Windows configuration. Manual launches require Redis and SMTP environment variables for registration. Stop with Ctrl+C. First install requires internet; subsequent core usage works offline. Account registry and separate SQLite workspace files are stored in `backend/data/`.

Linux/macOS: `python -m venv .venv; .venv/bin/pip install -r backend/requirements.txt; cd backend; ../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.

## Upgrading from v5 or earlier
Extract to a separate folder and keep the original as a backup. To carry over your saved records, decisions and notes, stop both servers, then copy the previous version’s `backend/data` folder into the new `backend` folder before first launch. Keep a separate backup and avoid replacing a database with newer work. If you use a custom STRATUM_DB location, back it up and use the same setting. A fresh account starts empty. Existing local records stay in the prior database, never exposed to a new account automatically. To migrate them, stop the app, create your account first, back up the data folder, then run `.\.venv\Scripts\python.exe scripts\migrate_local_account.py` (or the equivalent virtual-environment Python on Linux/macOS) from the project root with the app stopped.

## Real business workspaces
Password accounts use scrypt hashes and revocable HttpOnly sessions. Configure [one-time email verification](docs/SIGN_IN.md) before registration. Use email and password for later sign-ins. Password recovery and production security/load review remain future work. Do not use sensitive business data in a public pilot before completing them.
New workspaces start with no financial records. Previous datasets marked synthetic are archived out of active views on first access; user-imported records are kept. The legacy archive stays in the database for operator recovery and is excluded from reports and AI retrieval. Use a database backup before upgrading. Automated tests use isolated workspaces.

Use **Upload CSV** for a first batch or **Data Workspace** for additional CSV/XLSX files and manual transactions. Revenue, profit, forecast and risk views remain empty until records are supplied. Open Digital Twin to simulate customer arrivals, staff capacity and waiting times. These are hypothetical operations parameters, separate from the recorded accounting data.

The local SQLite database remains the default. A hosted pilot can use PostgreSQL via `STRATUM_DATABASE_URL` with verified sign-in (or explicit legacy access-key mode). See [deployment instructions](docs/DEPLOYMENT.md) for Render + Neon, the free tier limits and the security/testing requirements.

## Try Prism
1. Select **AI brief** to see profit and the next demand estimate. Four consecutive months enable statistical estimates. Ten or more enable ML comparison.
2. Choose **Run scenario** to adjust price, demand and unit costs. **Open in Decision Lab** carries your assumptions forward. Save explicitly to keep the result.
3. Inspect the chart with your pointer or the arrow keys. **Explain the change** breaks down the latest profit movement.
4. Open **Intelligence** for AI Studio, Digital Twin, data import, knowledge, risk, history, council and Copilot. The workspace initials open theme, motion, search and export controls.

## Features
- Separate password-protected business workspaces and real CSV/XLSX validation preview.
- Revenue, direct costs, operating expenses, operating profit, margin and product analytics.
- Interactive business digital twin and historical time machine (rolling three-recorded-month baseline).
- Revenue, expense and demand forecasts with sequential backtests against naïve baseline.
- Decision laboratory: seeded Monte Carlo simulation with empirical profit histograms, editable assumptions, market shocks, and side-by-side strategy comparison (P10, median, P90 and loss probability).
- Executive Council: five evidence-grounded roles and optional separate role-prompted local LLM calls plus synthesis.
- AI Studio: natural-language scenario interpretation, explicit review before simulation, bounded strategy search and optional local AI-proposed candidates.
- ML demand prediction: scikit-learn ridge autoregression with train-on-past rolling validation against the last-observation baseline.
- Knowledge Base: locally stored notes / TXT / Markdown, sparse TF-IDF retrieval and optional source-cited LLM answers.
- Anomaly detection: robust trailing-six-month deviations from recorded units, revenue, costs, expenses and profit.
- Evidence-linked rule-based risk flags and scenario recommendations.
- Deterministic copilot with an optional local Ollama summarizer.
- Persistent saved scenario history and JSON executive-data export.
- Prism with animated glass columns, dark/light modes, searchable navigation (Ctrl+K), Canvas charts and entity inspection.
- FastAPI OpenAPI documentation at /docs.

## Data format
Download the blank `backend/app/static/import-template.csv` from Data Workspace. Required headers: date (ISO), product, quantity, revenue, cost, expense. Revenue/cost/expense are row totals, not per-unit amounts. An optional currency column accepts ISO 4217 codes; clear symbols in amount strings or Excel number formats can also identify the currency. Unlabeled numerical values require a selection. Each workspace has one currency, with appropriate precision and localized formatting; mixed currencies and conflicting choices are rejected. No exchange conversion. Expenses must not be double-counted. Invalid rows are rejected; valid rows are previewed and imported only after explicit replacement confirmation. Identical rows are not automatically deduplicated because they may be legitimate records. Choose append to grow records, or replace to reset the dataset and scenario history. Back up the database first. Revenue and expense are not cash receipts/payments; cash-flow accounting is not implemented.

## Browser generative AI (no inference API fees)
Open **Intelligence → Business Copilot**. Choose a lightweight or enhanced Qwen2.5 model and enable Browser AI. A bundled WebLLM worker uses the visitor's WebGPU device and downloads model artifacts only when requested. Source cards always display figures computed by the backend. Model-generated qualitative commentary is optional and structurally checked for valid citations and unsupported numeric assertions. Calculated evidence remains available on devices without a compatible GPU. See [browser AI instructions](docs/BROWSER_AI.md) for requirements, privacy and verification limits.

## Optional free local AI
Install Ollama (separately) and download a compatible model such as `qwen2.5:3b`. Keep Ollama running; `OLLAMA_MODEL` and `OLLAMA_URL` configure it. In AI Studio click Check local model; start Ollama and run `ollama pull qwen2.5:3b` first. Select Ollama mode in the Copilot or enable local AI in the natural-language scenario interpreter, strategy generator, knowledge base or council. The council may take several minutes on a CPU because it performs five separate model calls and one synthesis. No internet API calls are required. The core app works without Ollama; a deterministic fallback is returned when unavailable. Model narratives are not verified and should be checked against displayed computed evidence.

## Security and deployment
Local-first pilot. Default bind address is loopback. Hosted mode requires secrets and PostgreSQL, with optional isolated access-key workspaces. Optional `STRATUM_TOKEN` enables bearer-token access; enter it in dashboard when prompted. Generate a strong unique token if configuring access. Only expose a test instance after configuring secrets and TLS, and verify security before uploading confidential data. Self-service authentication, rate limiting, audit trails, backups and hardening require further work. Do not commit real data or .env. Docker configuration is provided but not executed in the build environment. `docker compose up --build` uses a persistent SQLite volume; copy .env.example if needed.

## Verification
Run `python -m unittest discover -s tests -v` inside backend. 50 Python tests and 5 JavaScript tests passed; one optional PostgreSQL integration test was skipped. Actual WebGPU generative inference still needs testing on a compatible device. See docs/TEST_REPORT.md for browser checks and limits. The optional scripts/browser_smoke.py requires Playwright and Chromium, and writes a scenario to the configured test instance. The browser smoke script is optional and uses explicit fixtures on a disposable test instance. Never run it on a business workspace.
