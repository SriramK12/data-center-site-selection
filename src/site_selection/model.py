"""Transparent multi-criteria scoring and exact small-tour optimization."""
from itertools import combinations, permutations
import numpy as np
import pandas as pd

FEATURES = ["electricity_cents_kwh", "fiber_distance_km", "cooling_degree_days"]
REQUIRED = ["site_id", "latitude", "longitude", *FEATURES]


def validate(frame):
    if not set(REQUIRED) <= set(frame.columns):
        raise ValueError(f"CSV must include {REQUIRED}")
    if len(frame) < 6 or frame.site_id.isna().any() or frame.site_id.duplicated().any():
        raise ValueError("at least six sites with unique nonempty IDs required")
    numeric = frame[["latitude", "longitude", *FEATURES]].to_numpy(dtype=float)
    if not np.isfinite(numeric).all() or (frame[FEATURES] < 0).any().any():
        raise ValueError("finite coordinates and nonnegative criteria required")
    if (frame.latitude.abs() > 90).any() or (frame.longitude.abs() > 180).any():
        raise ValueError("invalid latitude/longitude")


def rank_sites(frame, weights=(0.5, 0.3, 0.2), resamples=1000, seed=42):
    validate(frame)
    weights = np.asarray(weights, dtype=float)
    if weights.shape != (3,) or not np.isfinite(weights).all() or (weights <= 0).any():
        raise ValueError("three finite positive weights required")
    if resamples < 1:
        raise ValueError("resamples must be positive")
    weights /= weights.sum()
    values = frame[FEATURES].to_numpy(dtype=float)
    span = np.ptp(values, axis=0)
    utility = np.divide(values - values.min(axis=0), span, out=np.zeros_like(values), where=span != 0)
    utility = 1 - utility  # all three are costs; lower is preferred
    score = utility @ weights
    # Preference sensitivity, NOT a frequentist confidence interval.
    draws = np.random.default_rng(seed).dirichlet(30 * weights, size=resamples)
    scores = draws @ utility.T
    order = np.argsort(-scores, axis=1, kind="stable")
    ranks = np.empty_like(order)
    np.put_along_axis(ranks, order, np.arange(1, len(frame) + 1)[None, :], axis=1)
    result = frame.copy()
    result["score"] = score
    result["rank_p05"] = np.quantile(ranks, .05, axis=0)
    result["rank_p95"] = np.quantile(ranks, .95, axis=0)
    result["probability_top10"] = (ranks <= 10).mean(axis=0)
    return result.sort_values("score", ascending=False, kind="stable").reset_index(drop=True)


def haversine(coords):
    rad = np.radians(np.asarray(coords, dtype=float))
    lat, lon = rad[:, 0], rad[:, 1]
    a = (np.sin((lat[:, None] - lat) / 2) ** 2 +
         np.cos(lat[:, None]) * np.cos(lat) * np.sin((lon[:, None] - lon) / 2) ** 2)
    return 6371 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def cost_scenarios(sites, count=1000, seed=42, origin=(30.2672, -97.7431)):
    if count < 1:
        raise ValueError("positive scenario count required")
    coords = np.vstack([origin, sites[["latitude", "longitude"]].to_numpy()])
    distance = haversine(coords)
    # Illustrative all-in transport + monetized time, in USD. Not live fares.
    drive = distance * 1.25  # road stretch approximation
    drive_cost = drive * 0.45 + drive / 80 * 40
    flight_cost = 95 + distance * 0.13 + (3 + distance / 700) * 40
    use_flight = distance > 350
    base = np.where(use_flight, flight_cost, drive_cost)
    np.fill_diagonal(base, 0)
    rng = np.random.default_rng(seed)
    sigma = 0.20
    multiplier = rng.lognormal(-sigma ** 2 / 2, sigma, (count, *base.shape))
    delay = rng.exponential(.4, multiplier.shape) * 40 * use_flight
    costs = base[None] * multiplier + delay
    costs[:, np.arange(len(coords)), np.arange(len(coords))] = 0
    return costs


def tour_cost(route, matrix):
    nodes = [0, *route, 0]
    return sum(matrix[a, b] for a, b in zip(nodes, nodes[1:]))


def optimize_route(sites, expected_cost, visits=6, score_tolerance=.03):
    """Enumerate subsets and permutations, constrained by mean site quality.

    Indices 1..n represent sites; 0 represents the origin. Returned tour closes
    at the origin. Exact for the supplied matrix and constraint, n <= 10.
    """
    n = len(sites)
    if not 1 <= visits <= n <= 10 or score_tolerance < 0:
        raise ValueError("1 <= visits <= sites <= 10; nonnegative tolerance required")
    if expected_cost.shape != (n + 1, n + 1) or not np.isfinite(expected_cost).all() or (expected_cost < 0).any():
        raise ValueError("invalid cost matrix")
    quality = sites.score.to_numpy()
    threshold = np.sort(quality)[-visits:].mean() - score_tolerance
    best, best_cost = None, float("inf")
    for subset in combinations(range(1, n + 1), visits):
        if quality[np.array(subset) - 1].mean() + 1e-12 < threshold:
            continue
        for route in permutations(subset):
            cost = tour_cost(route, expected_cost)
            if cost < best_cost:
                best, best_cost = route, float(cost)
    return list(best), best_cost


def analyze(frame, seed=42, simulations=1000, visits=6):
    ranked = rank_sites(frame, seed=seed)
    top = ranked.head(10)
    # Optimize on one scenario sample and evaluate on an independent sample.
    train = cost_scenarios(top, simulations, seed)
    route, _ = optimize_route(top, train.mean(axis=0), visits)
    test = cost_scenarios(top, simulations, seed + 1)
    selected = sorted(route)  # same sites, in score order, isolates ordering benefit
    original = [tour_cost(selected, s) for s in test]
    optimized = [tour_cost(route, s) for s in test]
    savings = 1 - np.asarray(optimized) / np.asarray(original)
    ids = top.site_id.to_numpy()
    report = {"seed": seed, "candidates": len(frame), "simulations": simulations,
              "cost_source": "synthetic distance-based travel costs; USD including time at $40/hour",
              "optimized_route": ["Austin origin", *ids[np.array(route) - 1].tolist(), "Austin origin"],
              "baseline_same_sites_score_order": ids[np.array(selected) - 1].tolist(),
              "expected_optimized_cost_usd": float(np.mean(optimized)),
              "expected_baseline_cost_usd": float(np.mean(original)),
              "mean_scenario_savings_fraction": float(savings.mean()),
              "savings_90pct_scenario_interval": np.quantile(savings, [.05, .95]).tolist(),
              "rank_interval_type": "Dirichlet weight sensitivity; not a confidence interval"}
    return ranked, pd.DataFrame({"baseline_cost_usd": original, "optimized_cost_usd": optimized,
                                 "savings_fraction": savings}), report


def demo_sites(seed=42, count=150):
    """Fictional candidates in the contiguous-US bounding box, not real counties."""
    rng = np.random.default_rng(seed)
    return pd.DataFrame({"site_id": [f"DEMO-{i:03d}" for i in range(count)],
                         "latitude": rng.uniform(27, 48, count),
                         "longitude": rng.uniform(-122, -70, count),
                         "electricity_cents_kwh": rng.uniform(5, 17, count),
                         "fiber_distance_km": rng.exponential(15, count),
                         "cooling_degree_days": rng.uniform(200, 3500, count)})
