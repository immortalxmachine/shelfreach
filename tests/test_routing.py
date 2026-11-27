"""Route solver: the optimised tour is never longer than the as-listed tour."""

import random

import pytest

from shelfreach.routing import distance_matrix_m, haversine_km, optimise_all_beats, optimise_beat, tour_length_m


def test_haversine_known_distance():
    # London (51.5074, -0.1278) to Birmingham (52.4862, -1.8904) is ~163 km.
    assert haversine_km(51.5074, -0.1278, 52.4862, -1.8904) == pytest.approx(163, abs=3)


def test_tour_length_closed_loop():
    m = distance_matrix_m([(0.0, 0.0), (0.0, 0.01), (0.01, 0.01)])
    assert tour_length_m(m, [0, 1, 2]) == m[0][1] + m[1][2] + m[2][0]


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_optimised_not_worse_than_baseline(seed):
    rnd = random.Random(seed)
    depot = (51.5, -0.1)
    stops = [(51.5 + rnd.uniform(-0.05, 0.05), -0.1 + rnd.uniform(-0.08, 0.08)) for _ in range(12)]
    res = optimise_beat(depot, stops, time_limit_s=0.5)
    assert res["optimised_m"] <= res["baseline_m"]
    assert sorted(res["optimised_order"]) == list(range(13))  # every outlet exactly once


def test_zigzag_route_is_improved():
    # Listed order zig-zags across the depot; an optimiser must find a shorter loop.
    depot = (51.5, -0.1)
    stops = [(51.55, -0.1), (51.45, -0.1), (51.56, -0.1), (51.44, -0.1), (51.57, -0.1), (51.43, -0.1)]
    res = optimise_beat(depot, stops, time_limit_s=0.5)
    assert res["optimised_m"] < res["baseline_m"]


def test_optimise_all_beats_on_fixture(setup_dict):
    summary, stops = optimise_all_beats(setup_dict, time_limit_s=0.2)
    assert (summary["optimised_km"] <= summary["baseline_km"] + 1e-9).all()
    # each version is depot -> 3 outlets -> depot = 5 rows
    assert len(stops[stops["version"] == "optimised"]) == 5
