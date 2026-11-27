"""Config validation: the 'account setup' checks a CS team runs before go-live."""

import copy

from shelfreach.config import categorise, load_setup, validate_setup


def test_fixture_config_is_valid(setup_dict):
    report = validate_setup(setup_dict)
    assert report.ok, report.summary()


def test_committed_config_is_valid():
    report = validate_setup(load_setup())
    assert report.ok, report.summary()


def test_outlet_without_beat_is_an_error(setup_dict):
    s = copy.deepcopy(setup_dict)
    s["beats"][0]["outlets"].remove("O3")
    report = validate_setup(s)
    assert any("O3 is not on any beat" in e for e in report.errors)


def test_beat_without_valid_rep_is_an_error(setup_dict):
    s = copy.deepcopy(setup_dict)
    s["beats"][0]["rep_id"] = "R99"
    report = validate_setup(s)
    assert any("no valid rep" in e for e in report.errors)


def test_orphan_sku_is_an_error(setup_dict):
    s = copy.deepcopy(setup_dict)
    s["skus"].append({"sku_id": "C3", "name": "THING", "category": "Nonexistent", "list_price": 1.0})
    report = validate_setup(s)
    assert any("SKU C3 has unknown category" in e for e in report.errors)


def test_outlet_in_two_beats_and_cross_distributor(setup_dict):
    s = copy.deepcopy(setup_dict)
    s["distributors"].append(
        {"distributor_id": "D2", "name": "Other", "territory_id": "T1", "depot_lat": 51.0, "depot_lon": 0.0}
    )
    s["reps"].append({"rep_id": "R2", "name": "Rep Two", "distributor_id": "D2"})
    s["beats"].append({"beat_id": "R2-TUE", "rep_id": "R2", "weekday": 1, "outlets": ["O1"]})
    report = validate_setup(s)
    assert any("O1 is on 2 beats" in e for e in report.errors)
    assert any("belongs to D1, but rep R2 works for D2" in e for e in report.errors)


def test_duplicate_ids_and_unknown_territory(setup_dict):
    s = copy.deepcopy(setup_dict)
    s["outlets"].append(dict(s["outlets"][0]))
    s["distributors"][0]["territory_id"] = "T9"
    report = validate_setup(s)
    assert any("duplicate outlet id 'O1'" in e for e in report.errors)
    assert any("unknown territory T9" in e for e in report.errors)


def test_categorise_first_matching_rule_wins():
    rules = [{"category": "Seasonal", "keywords": ["CHRISTMAS"]}, {"category": "Kitchen", "keywords": ["MUG"]}]
    assert categorise("christmas mug", rules, "Other") == "Seasonal"
    assert categorise("Tea mug", rules, "Other") == "Kitchen"
    assert categorise("doorstop", rules, "Other") == "Other"
