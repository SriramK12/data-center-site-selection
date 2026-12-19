# Data Center Site Selection & Visit Routing

Score candidate locations, measure ranking sensitivity to preferences, and find a low-cost six-site visit tour from the top ten. Travel costs are evaluated under independent Monte Carlo scenarios after optimization.

![Synthetic candidate ranking and route](examples/seed42/overview.svg)

## Run it

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m site_selection --seed 42 --simulations 1000 --output results
python -m unittest discover -s tests -v
```

The `site-select` command is also installed. For the checked-in numerical environment, use Python 3.11+ and `pip install -r requirements-reproduce.txt` before installing the package. Windows: activate with `.venv\Scripts\activate`.

## Method

1. Normalize electricity price, fiber distance, and cooling degree days to `[0,1]`. Lower is better for every criterion. A constant criterion has equal utility for all candidates.
2. Rank by weighted utility, with default weights `0.5 / 0.3 / 0.2`.
3. Draw 1,000 weight vectors from `Dirichlet(30 * weights)`, then report each site's 5th–95th percentile rank and probability of reaching the top ten. These describe **preference sensitivity**, not statistical confidence or a bootstrap of public observations.
4. Among the top ten, enumerate six-site subsets whose mean score is within 0.03 of the top-six mean, then enumerate every visit ordering. Choose the minimum expected round-trip generalized cost from Austin. The search is exact for this small supplied cost matrix.
5. Evaluate the chosen route under a fresh, independent scenario sample. Compare against visiting **the same six sites** in ranking order, so the routing comparison isolates ordering.

Distance uses a spherical haversine calculation. Trips below 350 km are modeled as drives; longer trips as flights. The cost function includes transport and time valued at $40/hour. Synthetic lognormal fare/cost multipliers and exponential flight delays generate scenario variation. There is no live flight pricing, road routing API, or airline timetable.

## Seed 42 demonstration

| Result | Value |
| --- | ---: |
| Synthetic candidates | 150 |
| Ranking weight draws | 1,000 |
| Evaluation travel scenarios | 1,000 |
| Expected optimized generalized trip cost | $2,813.05 |
| Same sites in score order | $3,419.13 |
| Mean scenario saving | 17.44% |
| 90% scenario interval for saving | 6.30%–27.33% |

The last interval describes variation across travel scenarios; it is not a confidence interval for the estimated mean. Exact values are in [summary.json](examples/seed42/summary.json). [rankings.csv](examples/seed42/rankings.csv) contains all candidates and rank ranges.

## Bring your own candidates

```bash
python -m site_selection --sites candidates.csv --output results
```

| CSV column | Units / meaning |
| --- | --- |
| `site_id` | Unique site or county identifier, treated as text |
| `latitude`, `longitude` | Decimal WGS84 coordinates |
| `electricity_cents_kwh` | Industrial electricity price, cents/kWh |
| `fiber_distance_km` | Distance to a relevant fiber route, km |
| `cooling_degree_days` | Annual cooling degree days using one consistent base temperature |

Supply at least six rows. Missing values, invalid coordinates, negative cost criteria, and duplicate IDs are rejected. Keep source URLs, vintage, geographic aggregation, and transformation notes alongside your input. State-level electricity estimates should be described as state proxies when applied to county candidates. Candidate normalization is relative to the provided set.

The CLI writes input candidates, full rankings, travel scenarios, and a JSON report. To plot a new run, install `matplotlib>=3.9` and run `python scripts/plot.py --results results`.

## Scope

The bundled `DEMO-xxx` locations are fictional coordinates and criteria, **not real county assessments**. The code supports externally prepared public-data CSVs, but no public dataset is bundled or claimed as validated. This prototype does not evaluate a 50 MW project's actual grid connection, water, zoning, taxes, land availability, or fiber capacity. Route savings are conditional on the synthetic cost model. It does not reproduce historical resume claims.

Tests check criterion dominance, constant columns, weight scaling, known geographic distance, exact route optimality against a separate brute-force check, site-quality constraints, and reproducibility.
