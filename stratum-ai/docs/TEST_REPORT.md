# v6.0 verification
56 Python tests and five JavaScript tests passed; one optional PostgreSQL integration test skipped. New checks cover password hashing, session revocation, unauthenticated API refusal, account data isolation, invalid password/cross-origin rejection, INR and KWD detection and precision, Excel symbol detection, mixed-currency rejection and legacy monetary migration. Browser registration, welcome, unpopulated business setup, currency list and logout verified. No actual business records entered. Production email and reset/MFA and public deployment are not implemented or verified.

# v5.1 real-data verification
50 Python tests passed (one optional PostgreSQL integration test skipped), five JavaScript tests passed. Verified empty initialization even with the old STRATUM_DEMO setting, removal of the demo route, no populated sample CSV, missing operational inputs rejected, legacy demo and decision archival, preservation of user-owned documents and real-record import. Test fixtures are in tests only. Existing actual business data is preserved.

Live browser verified the blank onboarding and setup page, with no monetary input values prefilled. The operating-profit question returned no business transactions and asked for data before calculating financial performance. Preview left at onboarding, with no records added.

# v5 verification
48 Python tests passed; one optional PostgreSQL test skipped. Five JavaScript tests passed, including exact model records and pins, tool allowlist, valid/invalid citations, number rejection and bounded context. Runtime bundle built successfully. Both pinned configuration, model WASM and tokenizer files downloaded and hashed.

Live browser: empty operating-profit question correctly reported missing transactions. Fictional November–December profit bridge returned USD -6,388.44, reconciled by three accounting effects. Demand forecast returned 419.05 units (range 316.40–521.69, mean historical absolute error 45.72 units). Browser AI activation reported no compatible WebGPU adapter and fallback remained usable. Actual model loading and generated responses, Windows-specific execution, hosted deployment and PostgreSQL integration are unverified.

# v4.0 verification
All 40 automated tests passed (34 prior tests plus six new workspace regressions). Tests covered empty initialization, profile and append, duplicate batch and mixed currency rejection, explicit demo isolation, independent workspace transactions/documents/history, fail-closed hosted authentication and seeded queue simulation. JavaScript syntax passed.

Live browser: started an empty isolated test workspace; entered a fictional cafe transaction (INR 1,000 revenue, 300 cost, 200 expense, 10 units). Dashboard showed INR 500 profit and 50% operating margin. Operations simulation with 20 customers/hour, five-minute mean service and two stations over eight hours returned 143 arrivals, 135 completions, eight backlog and 5.49 minutes average waiting. Verified user-entered inputs and displayed calculations. No real business records entered.

PostgreSQL driver/server not installed here. PostgreSQL adapter and deployment configuration are prepared, not live-tested. Render memory limits, fresh Windows install, public hosting, security hardening and local generative model runtime remain unverified.

# v3.1.0 Aurum verification
All 34 unit and API tests passed with installed dependencies. Added checks cover local dashboard assets and navigation, consistency between scenario and comparison endpoints, no automatic saves, one-month INR data with insufficient history, and zero-revenue margin handling. Both JavaScript files passed syntax checks.

In the live browser, the demo showed $359,021 operating profit. Hovering the profit chart showed $24,048 in June. December’s $6,388 decrease reconciled to −$8,944 in revenue, +$2,838 from direct costs and −$282 from expenses. The brief showed the ridge forecast and average historical error. A 5% price increase and 10% unit cost decrease gave a $38,177 median and $32,079 to $44,447 P10–P90 range in both the drawer and Decision Lab. Checked AI Studio navigation and paused and resumed the animation.

Tests used synthetic data. No real Ollama inference, Windows batch execution, mobile-device test, separate Playwright script run, clean dependency install or production validation was performed for this release.

# v3.0.0 verification
30 automated unit/API tests passed with preinstalled dependencies. All 20 prior tests preserved plus 10 intelligence tests, including ML repeatability/nonconsecutive-month rejection, chronological anomaly scan, explicit scenario parsing, constrained strategy candidate validation, document persistence/deletion/relevance, source-reference fallback, separate five role calls + synthesis with mocks, and token access checks. JS syntax validated.
Live browser: natural-language prompt produced price +5% / cost -10% and loaded actual simulator result; bounded no-price-change strategy search evaluated eight candidates; ML forecast returned ridge autoregression and MAE 45.72 versus baseline 47.6 on synthetic data; anomaly scan found three signals; stored fictional supplier policy and retrieved relevant passage; Ollama status offline and council fallback confirmed. Preview includes a clearly fictional sample knowledge note; the release archive excludes all database files.
Local AI response paths tested with mocks, not actual model inference. Windows launcher not run on Windows; clean dependency installation, real-world accuracy, calibration, mobile screen sizes and public deployment unverified.
