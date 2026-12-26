# Implemented schema
business(id=1, name, currency, source)
transactions(id, day, product, quantity, revenue, cost, expense)
decisions(id, created_at, label, result)
SQLite WAL, integer cents and atomic replacement. Decisions are stored as serialized result objects containing assumptions and outcome metrics. Dataset replacement clears history by explicit confirmation in UI. No customer personal data required. PostgreSQL migrations and multi-tenant isolation deferred.
