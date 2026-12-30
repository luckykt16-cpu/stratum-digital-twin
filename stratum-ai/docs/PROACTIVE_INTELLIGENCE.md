# STRATUM AI V6 — Proactive intelligence

The **Business signals** panel updates from the authenticated overview response whenever saved records are loaded or imported. It does not require an LLM, a paid API, a scheduled worker or a schema change. The existing Intelligence Workspace and historical anomaly scan remain available.

## Reading the signals

- The reporting month is the latest calendar-ended month (UTC) with rows. The current and future calendar months are excluded. Reporting completeness is unknown; check comparable coverage.
- Month-on-month comparisons require records in the immediately preceding month. Missing months are not assumed to be zero. Changes in percentages are omitted when the previous amount is zero.
- Warnings include recorded operating losses, revenue declines of at least 15%, cost/expense increases of at least 20%, and operating-margin declines of at least 5 percentage points. Stronger thresholds promote signals to High. These fixed rules are illustrative, not industry-specific benchmarks.
- Historical anomalies require six preceding consecutive recorded months. The reference is their median. Robust spread is the greater of 1.4826 × median absolute deviation, 5% of the absolute median, and one currency minor unit. A deviation of at least three times this spread produces a flag. The same metric's existing warning receives anomaly evidence instead of a duplicate flag.
- The 0–100 health indicator requires two consecutive months with positive revenue. It sums three bounded components: operating margin (40 points, reaches 40 at 20% margin), revenue retention (30 points, reaches zero at a 25% decline), and margin stability (30 points, reaches zero at a 10-point margin decline). It is an illustrative indicator, not a credit or solvency assessment.
- The profit bridge reconciles exact stored monetary units: prior profit + revenue change − direct-cost change − expense change = current profit. Product contributions are accounting differences rather than evidence of causality. The six largest absolute changes are shown, with remaining contributions grouped into a net total.
- Next actions are deterministic rules tied to recorded amounts. Signals never change or simulate saved records, and they remain independent of the Business Pulse date filter. Each workspace retains its own source currency.

## Manual verification

1. Start a fresh test account. Verify the workspace remains empty before importing data.
2. Upload and confirm a CSV with at least seven consecutive elapsed months in one currency.
3. Open Business signals and confirm the latest month, prior month, health components, alert evidence and profit bridge match the records.
4. Append another elapsed month. Verify the panel refreshes after save.
5. Test missing-month data, current-month data, zero baseline and a second account. Confirm unavailable comparisons, excluded rows and account isolation.
6. Run `python -m unittest discover -s tests -v` from `backend` and `node --test tests/*.test.mjs`. Set the existing disposable PostgreSQL and Redis test environment variables to exercise hosted integration tests.

No live configuration or existing records are changed by this feature.
