"""Beat-route optimisation with Google OR-Tools.

A beat is one rep's list of outlets for one weekday (a "rep-day"). The rep
leaves the distributor depot, visits every outlet once and returns: that is the
Travelling Salesman Problem (TSP). We compare:
    baseline  = the order the outlets are listed in the beat plan (alphabetical)
    optimised = the order OR-Tools finds
and report the kilometres saved. Distances are straight-line (haversine) km,
so they understate real road distance - the RELATIVE saving is what matters.
"""

import math

import pandas as pd
from ortools.constraint_solver import pywrapcp, routing_enums_pb2

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two GPS points in kilometres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def distance_matrix_m(points: list[tuple[float, float]]) -> list[list[int]]:
    """Square matrix of distances in whole metres (OR-Tools wants integers)."""
    return [[round(haversine_km(a[0], a[1], b[0], b[1]) * 1000) for b in points] for a in points]


def tour_length_m(matrix: list[list[int]], order: list[int]) -> int:
    """Length of a closed tour: depot(0) -> order... -> back to depot."""
    stops = [0] + [i for i in order if i != 0] + [0]
    return sum(matrix[a][b] for a, b in zip(stops, stops[1:]))


def solve_tsp(matrix: list[list[int]], time_limit_s: float = 1.0) -> list[int]:
    """Return the visiting order (node indices, depot 0 first) found by OR-Tools."""
    n = len(matrix)
    if n <= 3:  # depot + 2 outlets: every order has the same length
        return list(range(n))
    manager = pywrapcp.RoutingIndexManager(n, 1, 0)  # n nodes, 1 vehicle (the rep), depot = node 0
    routing = pywrapcp.RoutingModel(manager)

    def cost(from_index: int, to_index: int) -> int:
        return matrix[manager.IndexToNode(from_index)][manager.IndexToNode(to_index)]

    transit = routing.RegisterTransitCallback(cost)
    routing.SetArcCostEvaluatorOfAllVehicles(transit)

    params = pywrapcp.DefaultRoutingSearchParameters()
    # Build a first route greedily, then improve it with guided local search.
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.FromMilliseconds(int(time_limit_s * 1000))

    solution = routing.SolveWithParameters(params)
    if solution is None:
        return list(range(n))
    order, index = [], routing.Start(0)
    while not routing.IsEnd(index):
        order.append(manager.IndexToNode(index))
        index = solution.Value(routing.NextVar(index))
    return order


def optimise_beat(depot: tuple[float, float], stops: list[tuple[float, float]], time_limit_s: float = 1.0) -> dict:
    """Optimise one beat. Never returns a route worse than the baseline."""
    points = [depot] + stops
    matrix = distance_matrix_m(points)
    baseline_order = list(range(len(points)))  # as listed
    baseline_m = tour_length_m(matrix, baseline_order)
    opt_order = solve_tsp(matrix, time_limit_s)
    opt_m = tour_length_m(matrix, opt_order)
    if opt_m > baseline_m:  # safety net: keep the plan if the solver could not beat it
        opt_order, opt_m = baseline_order, baseline_m
    return {
        "baseline_order": baseline_order,
        "optimised_order": opt_order,
        "baseline_m": baseline_m,
        "optimised_m": opt_m,
    }


def optimise_all_beats(setup: dict, time_limit_s: float = 1.0) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Optimise every beat. Returns (summary per beat, stop-by-stop route table for maps)."""
    outlets = {o["outlet_id"]: o for o in setup["outlets"]}
    reps = {r["rep_id"]: r for r in setup["reps"]}
    dists = {d["distributor_id"]: d for d in setup["distributors"]}
    summary, stops_rows = [], []
    for beat in setup["beats"]:
        d = dists[reps[beat["rep_id"]]["distributor_id"]]
        depot = (d["depot_lat"], d["depot_lon"])
        ids = beat["outlets"]
        res = optimise_beat(depot, [(outlets[i]["lat"], outlets[i]["lon"]) for i in ids], time_limit_s)
        summary.append(
            {
                "beat_id": beat["beat_id"],
                "rep_id": beat["rep_id"],
                "distributor_id": d["distributor_id"],
                "weekday": beat["weekday"],
                "n_outlets": len(ids),
                "baseline_km": res["baseline_m"] / 1000,
                "optimised_km": res["optimised_m"] / 1000,
            }
        )
        node_to_id = ["DEPOT"] + ids
        for version, order in (("baseline", res["baseline_order"]), ("optimised", res["optimised_order"])):
            tour = order + [0]  # close the loop back at the depot
            for seq, node in enumerate(tour):
                oid = node_to_id[node]
                lat, lon = depot if oid == "DEPOT" else (outlets[oid]["lat"], outlets[oid]["lon"])
                stops_rows.append(
                    {
                        "beat_id": beat["beat_id"],
                        "version": version,
                        "seq": seq,
                        "outlet_id": oid,
                        "lat": lat,
                        "lon": lon,
                    }
                )
    s = pd.DataFrame(summary)
    s["saving_km"] = s["baseline_km"] - s["optimised_km"]
    s["saving_pct"] = s["saving_km"] / s["baseline_km"].where(s["baseline_km"] > 0)
    return s, pd.DataFrame(stops_rows)
