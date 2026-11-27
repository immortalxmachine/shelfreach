# Data sources: what is real and what is synthetic

ShelfReach keeps the two kinds of data apart. Every synthetic file says **SYNTHETIC** in its header or file name, and the Streamlit sidebar says it on every page.

## REAL: secondary sales lines

| Item | Detail |
|---|---|
| Dataset | **Online Retail II**, UCI Machine Learning Repository (dataset id 502) |
| Creator | Daqing Chen (London South Bank University) |
| Licence | **Creative Commons Attribution 4.0 International (CC BY 4.0)**. You may share and adapt the data if you give attribution. |
| Citation | Chen, D. (2019). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D |
| What it is | Every invoice line (2009-12 to 2011-12) of a UK-based wholesaler of giftware and homeware. Many of its customers are retailers, so it is real **distributor → outlet** (secondary) sales. |
| Download | `python -m shelfreach.data_download` fetches the 45 MB zip into `data/raw/` (gitignored) |
| Committed | `data/sample/sales_sample.csv.gz`: 87,523 rows. It holds UK lines from 2011-03-01 to 2011-11-30 for 480 randomly sampled customers (seed 42) with at least 4 invoices, plus a 1% slice of lines that have no customer ID, which the DQ step needs. Built by `shelfreach/sample.py`. |
| Changes made | Columns renamed, Country column dropped. Nothing else: cancellations, duplicates and bad rows are left in on purpose so the data-quality step has real problems to quarantine. |

**SKU master (`config/skus.yaml`)** is *derived* from the real sample. Its stock codes, names and median prices are real. Each **category** comes from the keyword rules in `config/account.yaml`, because the source data has no category column.

### Why not Favorita?

The brief asked for Kaggle's *Corporación Favorita Grocery Sales Forecasting* first. On 2026-11-27 the Kaggle API listed the competition files but returned `403 Forbidden` on download. That happens when the account has not accepted the competition rules, and only the account owner can accept them. Other options were checked:

| Tried | Result |
|---|---|
| `kaggle competitions download -c favorita-grocery-sales-forecasting` | 403 (rules not accepted) |
| Kaggle mirrors of Favorita (e.g. `siliconx/favoritagrocerysalesforecastingextracted`) | Not used. These are re-uploads of competition data, and their licence to redistribute is unclear. |
| Kaggle "Big Mart Sales", "Grocery Store Sales 2025", "Retail Store Sales: Dirty" | Not used. They are small or synthetic, or they lack outlet × item × date detail. |
| **UCI Online Retail II** | **Used.** It is real data with an outlet × item × date grain, CC BY 4.0, and no login needed. |

If the Favorita rules are accepted at kaggle.com, a Favorita loader could replace `sample.py`. Favorita has stores (outlets), items with families (categories) and dates. The rest of the pipeline only needs `invoice_no, stock_code, description, quantity, invoice_ts, unit_price, customer_id`.

## SYNTHETIC: the distribution layer

No public dataset publishes an FMCG brand's distribution set-up, so `shelfreach/synth.py` generates one with a fixed seed (7):

| File | Contents | Notes |
|---|---|---|
| `config/territories.yaml` | 4 territories (London North/South, Birmingham, Manchester) and 8 distributors with depot GPS | Only the city-centre coordinates are real. Depots are offsets from them. |
| `config/outlets.yaml` | 600 outlets: 480 linked to real customer IDs plus 120 prospects that never bill | Outlet names, GPS points (normal scatter around the depot) and channels are all invented. |
| `config/reps_beats.yaml` | 10 reps and 60 beats (Mon–Sat per rep) | Each beat is a geographic slice made by an angular sweep around the depot. The listed order is alphabetical by outlet name. |
| `data/sample/visit_log.csv` | 23,602 planned visits: each outlet once a week on its beat day | `visited` = 1 whenever the **real** data shows the outlet billed that week. Otherwise it is drawn with a rep-specific probability between 0.70 and 0.92. |
| `data/sample/primary_shipments.csv` | Distributor stock receipts per SKU-month | Shipped units = real secondary units × random factor 1.02–1.40. Used only for sell-through. |

### What this means for the KPIs

- **Coverage, sales per outlet, lines per call, numeric/weighted distribution and velocity** come from the real sales lines. Which territory or distributor an outlet belongs to is synthetic.
- **Strike rate** joins synthetic visits to real billing weeks. Its level (13%) mostly shows how often these wholesale customers order (about every 3–4 weeks), not how good the reps are.
- **Beat compliance** comes almost entirely from the synthetic visit probabilities. It shows how the report works, not real rep behaviour.
- **Sell-through** depends on synthetic primary shipments. It shows the calculation, not a real result.
- **Route savings** use synthetic GPS points and straight-line distances, and the baseline is an alphabetical order. The percentage shows how much an unplanned visit order can cost. It is not a promise for real roads.
