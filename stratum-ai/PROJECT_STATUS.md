# STRATUM AI V6 — Prism

- Prism login with a one-time animated reveal, registration, sign-out and session persistence. Passwords are salted scrypt hashes; opaque sessions are hashed server-side and revocable.
- Each account gets an independent empty workspace. Onboarding starts with CSV/XLSX upload or manual entry. Business details are optional in Settings. No sample records are bundled or loaded.
- Currency catalog, explicit selection or detection via ISO column/recognized currency symbols/Excel formatting; rejects mixed or conflicting labels. Monetary records preserve up to four decimal places, and dashboard/AI output uses workspace currency.
- Existing v5 records remain in the legacy database; documented local migration into an explicitly chosen account with password verification. No automatic data claim.
- Business Pulse displays interactive Revenue, Costs and Profit columns, drill-downs and a read-only simulation alongside the profit bridge. The design comparison controls have been removed.
- No public deployment, push, or email verification/reset/MFA; hosted security and load tests and live WebGPU generation remain unverified.
- Intelligence Workspace connects a clickable isometric business map, recorded monthly trends, five specialist evidence reviews and the existing Copilot. A shared month cutoff applies to financial records; saved document retrieval remains independent.
- Optional browser specialist commentary uses separate, bounded calls to the same on-device model. It is requested by the user, read-only, and structurally checked for source identifiers. It is not a background agent or autonomous business action.
- Copilot charts reflect backend-calculated financial totals, profit changes, forecast estimates and scenarios. Record cutoffs, missing data, account isolation and read-only behavior are covered by automated tests.
