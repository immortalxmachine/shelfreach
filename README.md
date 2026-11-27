# ShelfReach: how consumer goods reach the shelf

![ShelfReach demo](docs/screenshots/demo.gif)

[![CI](https://github.com/immortalxmachine/shelfreach/actions/workflows/ci.yml/badge.svg)](https://github.com/immortalxmachine/shelfreach/actions/workflows/ci.yml)

ShelfReach is a small, working model of what a retail **sales-force automation / distributor management (SFA/DMS)** platform sets up for an FMCG brand:

- **Account setup:** territories → distributors → outlets, the SKU master, sales reps and their weekly **beat plans**, all written as YAML and **validated** before anything is loaded.
- **Data load:** real secondary-sales lines go through **data-quality checks** (bad rows are quarantined with a reason) into a **star schema** on PostgreSQL, with SQLite as a fallback.
- **Standard reports:** distribution KPIs in portable SQL: outlet coverage, numeric and weighted distribution, SKU velocity and sell-through, sales per outlet, lines per call, strike rate, beat compliance, distributor ranking (`RANK()`) and month-over-month growth (`LAG()`).
- **Beat-route optimisation:** Google **OR-Tools** solves the visit order for every rep-day, and the result is compared with the as-listed order.
- **Manager dashboards:** Streamlit, plus a Power BI model specification.

> **Real vs SYNTHETIC.** The sales lines are **real**: UCI *Online Retail II*, CC BY 4.0, a UK wholesaler selling to retailers. The **territories, distributors, outlet locations, reps, beats, visit logs and primary shipments are SYNTHETIC**, made by a seeded generator, because no public source has them. Full details are in [docs/data_sources.md](docs/data_sources.md).

## Results from the last run

All numbers below come from [`metrics.json`](metrics.json), which `python -m shelfreach.pipeline` writes. None are typed in by hand.

| Area | Metric | Value |
|---|---|---|
| Setup | Territories / distributors / outlets / SKUs / reps / beats | 4 / 8 / 600 / 1,823 / 10 / 60 |
| Setup | Config validation | 0 errors, 0 warnings |
| Data quality | Sales rows in → loaded → quarantined | 87,523 → 78,582 → **8,941 (10.2%)** |
| Data quality | Top quarantine reasons | SKU not in master 5,067 · cancellations 2,137 · no customer ID 897 · duplicates 773 |
| Sales | Secondary sales (Mar–Nov 2011) | £1,658,164 across 3,772 invoices |
| Coverage | Outlet coverage (period / average month) | **80.0%** / 41.7% |
| Productivity | Strike rate (productive ÷ planned visits) | **13.0%** (best rep 14.8%, worst 11.4%) |
| Productivity | Beat compliance (visited ÷ planned) | **82.2%** |
| Productivity | Lines per productive call | 24.3 |
| SKU | Median sell-through (synthetic primary) | 78.7% |
| Routing | Weekly km, as-listed → OR-Tools | 2,352.0 → 1,318.9 km (**−43.9%**, 60/60 beats improved) |
| Routing | Saving over the 9-month period | 40,615 km (straight-line) |

How to read these numbers: the strike rate is low because these wholesale customers order about every 3–4 weeks while beats are weekly. Lines per call is high because B2B wholesale orders are large. The route baseline is an *alphabetical* visit order on synthetic GPS points, so the 43.9% is the cost of an unplanned order, not a forecast for real roads.

## Pipeline

```mermaid
flowchart LR
    A[config/*.yaml<br/>territories, distributors,<br/>outlets, SKUs, reps, beats] --> B{Validate<br/>config.py}
    B -- errors --> X[Stop and list<br/>every problem]
    B -- ok --> C[DQ checks + quarantine<br/>load.py]
    R[(Real sales sample<br/>UCI Online Retail II)] --> C
    S[(SYNTHETIC visit log<br/>+ primary shipments)] --> C
    C --> D[(Star schema<br/>Postgres / SQLite)]
    D --> E[KPI SQL<br/>sql/kpis/*.sql]
    D --> F[Route optimiser<br/>OR-Tools TSP]
    E --> G[metrics.json + charts]
    F --> G
    E --> H[Streamlit reports]
    F --> H
    D --> P[Power BI model<br/>pending build]
```

## Screenshots

All of these are real captures of the running app or of real command output.

| | |
|---|---|
| ![Territory overview](docs/screenshots/01-territory.png) | ![Distributor scorecard](docs/screenshots/02-distributors.png) |
| **Territory overview:** headline KPIs, coverage by territory, monthly coverage, category mix | **Distributor scorecard:** `RANK()` overall and within territory, MoM revenue (`LAG()`) |
| ![Beat compliance](docs/screenshots/03-beat-compliance.png) | ![Route map](docs/screenshots/04-route-map.png) |
| **Beat compliance:** rep productivity, monthly trend, the beats to escalate | **Route map:** the same beat in as-listed vs OR-Tools order |
| ![SKU performance](docs/screenshots/05-sku-performance.png) | ![Pipeline run](docs/screenshots/06-pipeline-run.png) |
| **SKU performance:** numeric vs weighted distribution, velocity, sell-through | **Pipeline run:** terminal output of validate → load → KPIs → optimiser |
| ![CI passing](docs/screenshots/07-ci-passing.png) | **Power BI: screenshot pending.** The `.pbix` must be built by hand in Power BI Desktop ([powerbi/BUILD_STEPS.md](powerbi/BUILD_STEPS.md)). |
| **CI:** lint and tests on SQLite and PostgreSQL | |

KPI charts saved by the pipeline (`shelfreach/charts.py`):

![Compliance vs strike rate](docs/charts/kpi_visits_monthly.png)
![Distributor revenue](docs/charts/kpi_distributor_revenue.png)
![Route saving per rep](docs/charts/kpi_route_saving.png)

## How to run

Requires Python 3.11.

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements-dev.txt

python -m shelfreach.pipeline     # validate -> load -> KPIs -> optimiser -> metrics.json  (~70 s)
streamlit run app/streamlit_app.py --server.port 8570
pytest -q && ruff check .
```

- **SQLite** is the default (`data/shelfreach.db`). To use **PostgreSQL**, copy `.env.example` to `.env` and set `DATABASE_URL`.
- **Docker:** `docker compose up --build` starts Postgres on `localhost:5470` and Streamlit on <http://localhost:8570>.
- **Rebuild from raw data:** `python -m shelfreach.pipeline --rebuild-sample` downloads UCI Online Retail II (45 MB, no login needed) into `data/raw/` and re-cuts the sample. `--regenerate` rebuilds only the synthetic layer.
- **Screenshots:** with Streamlit running, `python scripts/capture_screenshots.py`. Then convert the video to a GIF with `ffmpeg -ss 1.5 -t 19 -i docs/screenshots/_video/<file>.webm -vf "fps=8,scale=900:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse" docs/screenshots/demo.gif`.

## Project layout

```
config/            account.yaml (hand-written) + generated territories/outlets/skus/reps_beats YAML
shelfreach/        config.py (validate) · load.py (DQ + star schema) · kpis.py · routing.py · pipeline.py
                   data_download.py · sample.py (real data) · synth.py (SYNTHETIC layer) · charts.py · db.py
sql/kpis/          10 portable KPI queries (SQLite >= 3.25 and PostgreSQL)
app/               Streamlit manager reports
powerbi/           DAX_measures.md, BUILD_STEPS.md (the .pbix is pending)
tests/             config validation, KPI SQL on a hand-checked fixture, route solver vs baseline
data/sample/       committed real sample (gz) + SYNTHETIC visit log and primary shipments
docs/              data_sources.md, screenshots/, charts/
```

## Pending

- [ ] **Power BI `.pbix` and screenshot.** These must be built by hand in Power BI Desktop by following [powerbi/BUILD_STEPS.md](powerbi/BUILD_STEPS.md). They are not faked here.
- [ ] Optional: switch the real-data source to Kaggle Favorita once its competition rules are accepted on kaggle.com.

## Licence and attribution

Code: MIT. Sales data: Chen, D. (2019), *Online Retail II*, UCI Machine Learning Repository, CC BY 4.0, <https://doi.org/10.24432/C5CG6D>. The synthetic files were generated for this project.
