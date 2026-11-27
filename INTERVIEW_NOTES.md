# Interview notes: ShelfReach

Twenty questions you are likely to be asked, each tied to the file or function that answers it. Numbers come from `metrics.json`.

---

**1. What is the difference between primary and secondary sales?**
Primary sales are what the brand sells to its distributor: stock moving from the factory or warehouse to the distributor's godown. Secondary sales are what the distributor sells to retail outlets. Tertiary sales are what the outlet sells to shoppers. In ShelfReach, `fact_sales` holds **secondary** sales (real UCI lines) and `fact_primary` holds **SYNTHETIC** primary shipments (`synth.build_primary_shipments`). Brands watch secondary sales closely, because primary sales can look healthy while stock piles up at the distributor.

**2. Explain the distributor–outlet hierarchy you configured.**
`territory → distributor → outlet`, with `rep → beat → outlet` on top. Each outlet belongs to exactly one distributor, each distributor to one territory, each rep works for one distributor, and each beat (one rep on one weekday) lists outlets of that rep's distributor. The files are `config/territories.yaml`, `config/outlets.yaml` and `config/reps_beats.yaml`. `config.validate_setup` checks every link.

**3. What is a beat plan?**
A fixed weekly route: rep R02 visits these 11 outlets every Friday, for example. Beats give outlets a predictable visit day so they can plan their orders, and give managers something to measure compliance against. They are generated in `synth.build_distribution`: outlets are sorted by angle around the depot (a "sweep"), so each beat is a pie slice of the map, then split Mon–Sat.

**4. How do you define strike rate, and why is yours only 13%?**
Strike rate = productive visits ÷ planned visits. A visit is productive if it happened *and* the outlet billed that week (`sql/kpis/08_rep_productivity.sql`, the CASE on `visited = 1 AND ow.outlet_id IS NOT NULL`). Ours is 13.0% because the real customers order about every 3–4 weeks while the beats run weekly. That points to a **beat-frequency** problem rather than a rep problem, and a CS team would suggest moving those outlets to fortnightly beats.

**5. What does lines per call tell a brand manager?**
It is the average number of distinct SKUs on each productive call (`lines_per_call`). A high number means reps sell the range, not just one hero SKU. Ours is 24.3, which is high because B2B wholesale orders are large. A typical FMCG kirana might be 3–6.

**6. Numeric vs weighted distribution?**
Numeric distribution is the share of outlets that stock the SKU (`outlets_selling / universe`). Weighted distribution is the share of *total sales* made by outlets that stock it, so being present in big outlets counts for more. Both are in `sql/kpis/04_sku_performance.sql`. When weighted is well above numeric, the SKU is in the right (large) stores. When it is well below, the SKU is mostly in small stores.

**7. What is outlet coverage and why do you show two versions?**
Outlet coverage = outlets billed ÷ outlets in the universe. Across the whole period it is 80.0%, because 480 of 600 outlets ordered at least once (the 120 are prospects). In an average month it is only 41.7% (`03_coverage_monthly.sql`). The monthly figure is the one that shows whether the sales force keeps outlets active.

**8. What is beat compliance and where does it come from?**
Beat compliance = visited calls ÷ planned calls (82.2%), per rep and per beat in `09_beat_compliance.sql`. The beats with the lowest compliance are the ones a CS manager escalates to the distributor. Be honest that the `visited` flag is SYNTHETIC: it is 1 whenever the real data shows an order that week, and otherwise drawn with a rep-specific probability of 0.70–0.92.

**9. How does the config validation work?**
`config.validate_setup` returns a `ValidationReport` with `errors` (which block the load) and `warnings`. It checks: duplicate IDs; distributor → territory exists; outlet → distributor exists; valid GPS; rep → distributor exists; beat → rep exists; beat day is a working day; every outlet is on **exactly one** beat; beat outlets belong to the rep's distributor; every SKU has a known category and a positive price. Tests for these are in `tests/test_config_validation.py`.

**10. Walk me through the data-quality step.**
`load.apply_dq` builds one boolean mask per rule. The rules run in a fixed order (`DQ_RULES`), and each bad row is tagged with the **first** rule it fails. Quarantined rows go to `dq_quarantine` with the source row number, so they can be traced back. On the real sample, 8,941 of 87,523 rows (10.2%) were quarantined. The largest reasons were SKU not in master (5,067), cancellations (2,137), no customer ID (897) and duplicates (773).

**11. Why a star schema?**
Facts (`fact_sales`, `fact_visits`, `fact_primary`) store events and numbers. Dimensions (`dim_outlet`, `dim_sku`, `dim_rep`, `dim_date`...) describe them. KPI queries become "join the fact to the dimensions and group by", and Power BI models this layout natively. It is built in `load.build_dimensions` and `load.build_fact_sales`.

**12. How did you keep the SQL portable between SQLite and Postgres?**
Three rules: (a) dates are stored as ISO `YYYY-MM-DD` text, and `week_key` and `year_month` are computed in Python, so no engine-specific date functions are needed; (b) `1.0 * x / NULLIF(y, 0)` gives decimal division without divide-by-zero errors; (c) only standard window functions (`RANK`, `LAG`) are used, and SQLite supports them from 3.25. `db.read_sql` converts Postgres `Decimal` values to float. CI runs the same tests on both engines (`.github/workflows/ci.yml`).

**13. Show me RANK() and LAG().**
`06_distributor_scorecard.sql` uses `RANK() OVER (ORDER BY revenue DESC)` for the overall rank and `RANK() OVER (PARTITION BY territory_id ...)` for the rank within each territory. `07_distributor_mom_growth.sql` uses `LAG(revenue) OVER (PARTITION BY distributor_id ORDER BY year_month)` to get the previous month, then growth = (revenue − previous) ÷ previous.

**14. Why does route optimisation matter for a distribution business?**
Reps' time is the scarcest resource. Every kilometre saved is either more calls per day (more coverage) or lower travel cost. Planned routes also make compliance realistic, because a rep given an impossible zig-zag skips the far outlets. Our run cut weekly straight-line distance from 2,352 to 1,319 km (−43.9%).

**15. What is the TSP and how does OR-Tools solve it?**
The Travelling Salesman Problem asks for the shortest loop that visits every point once and returns to the start. Here the start is the distributor depot. It is NP-hard, so `routing.solve_tsp` uses OR-Tools' `RoutingModel` with 1 vehicle: `PATH_CHEAPEST_ARC` builds a greedy first route, then `GUIDED_LOCAL_SEARCH` improves it within a time limit (1 s per beat). Distances are haversine metres held as integers (`distance_matrix_m`).

**16. TSP vs VRP?**
A VRP (Vehicle Routing Problem) has several vehicles and usually constraints: capacity, time windows, maximum route length. ShelfReach fixes the outlet-to-beat assignment and solves one TSP per beat. A VRP would *also* decide which rep visits which outlet on which day. In OR-Tools that means raising `num_vehicles` and adding dimensions, for example a time dimension capped at 8 hours.

**17. How do you know the optimiser never makes things worse?**
`routing.optimise_beat` compares the solver's tour with the baseline and keeps the baseline if the solver's tour is longer. `tests/test_routing.py` checks `optimised <= baseline` on random beats, checks that a deliberate zig-zag is strictly improved, and checks that every outlet appears exactly once.

**18. How would a CS team configure this for a new FMCG brand?**
1) Agree the territory and distributor hierarchy with the brand's sales ops. 2) Collect the outlet master from distributors (ID, name, channel, GPS) and de-duplicate it. 3) Load the SKU master with categories and prices. 4) Create reps and draw beats, balancing outlet count and geography. 5) Run validation (`python -m shelfreach.pipeline` stops on errors) and send the error list back to the brand. 6) Load the first secondary-sales file and review the quarantine with the distributor. 7) Switch on the standard reports and agree KPI definitions in writing. 8) Monitor adoption: compliance and strike rate per rep, and escalate the bottom beats.

**19. How would you monitor adoption and decide what to escalate?**
Use the beat compliance report (lowest-compliance beats first), monthly compliance and strike-rate trends (`10_visits_monthly.sql`), and the distributor scorecard, where a falling `rank_in_territory` or negative MoM growth is a flag. For example, rep R08 has the lowest compliance in the run (73.5%), and his three weakest beats sit at 70.7–72.9%. That is a conversation with distributor D07.

**20. What are the limitations of the synthetic parts?**
Outlet GPS, territories, reps, beats, visit flags and primary shipments are invented, so beat compliance, sell-through and the route saving show **how the method works, not real performance**. Distances are straight-line, not road distances. The baseline order is alphabetical, which inflates the saving compared with a rep who plans his own route. The real data is a UK giftware wholesaler, not a grocery FMCG brand, so lines per call and order frequency differ from FMCG norms. All of this is spelled out in `docs/data_sources.md`.
