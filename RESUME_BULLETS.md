# Resume bullets: ShelfReach

All numbers come from `metrics.json`, produced by `python -m shelfreach.pipeline`.

- Built config-driven FMCG account setup (4 territories, 8 distributors, 600 outlets, 60 beats) with validation catching orphan outlets, beats and SKUs before load.
- Loaded 87,523 real retail sales lines into a Postgres/SQLite star schema, quarantining 8,941 bad rows (10.2%) with reasons: cancellations, duplicates, unconfigured SKUs.
- Wrote 10 portable SQL reports (coverage 80%, strike rate 13%, beat compliance 82%, RANK/LAG scorecards) served via Streamlit dashboards; CI-tested on Postgres.
- Optimised 60 rep-day beat routes with Google OR-Tools, cutting weekly straight-line travel 43.9% (2,352 → 1,319 km) versus the as-listed visit order.
