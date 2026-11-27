"""Load and validate the YAML "account setup".

A Customer Success team onboarding an FMCG brand configures, in order:
    territories -> distributors -> outlets -> SKU master -> reps -> beats
If any link in that chain is broken (an outlet no rep ever visits, a beat with
no rep, a SKU with no category) the brand's reports will be silently wrong,
so we validate BEFORE loading anything and print every problem clearly.
"""

from collections import Counter
from dataclasses import dataclass, field

import yaml

from shelfreach.paths import CONFIG_DIR

SETUP_FILES = ["account.yaml", "territories.yaml", "outlets.yaml", "skus.yaml", "reps_beats.yaml"]


def load_yaml(name: str, config_dir=CONFIG_DIR) -> dict:
    """Read one YAML file from the config folder."""
    with open(config_dir / name, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_setup(config_dir=CONFIG_DIR) -> dict:
    """Merge all config files into one dict: {'account':..., 'territories':[...], ...}."""
    setup: dict = {}
    for name in SETUP_FILES:
        setup.update(load_yaml(name, config_dir))
    return setup


def categorise(description: str, rules: list[dict], default: str) -> str:
    """Return the first category whose keyword appears in the description."""
    text = str(description).upper()
    for rule in rules:
        if any(word in text for word in rule["keywords"]):
            return rule["category"]
    return default


@dataclass
class ValidationReport:
    errors: list[str] = field(default_factory=list)  # block the load
    warnings: list[str] = field(default_factory=list)  # worth a look, not fatal

    @property
    def ok(self) -> bool:
        return not self.errors

    def summary(self) -> str:
        lines = [f"Config validation: {len(self.errors)} error(s), {len(self.warnings)} warning(s)"]
        lines += [f"  ERROR   {e}" for e in self.errors]
        lines += [f"  WARNING {w}" for w in self.warnings]
        return "\n".join(lines)


def _duplicates(items: list[dict], key: str) -> list[str]:
    """IDs that appear more than once."""
    counts = Counter(item[key] for item in items)
    return [k for k, n in counts.items() if n > 1]


def validate_setup(setup: dict) -> ValidationReport:
    """Check every link of the territory -> distributor -> outlet -> beat -> rep chain."""
    rep = ValidationReport()
    territories = setup.get("territories", [])
    distributors = setup.get("distributors", [])
    outlets = setup.get("outlets", [])
    skus = setup.get("skus", [])
    categories = set(setup.get("categories", []))
    reps = setup.get("reps", [])
    beats = setup.get("beats", [])
    working_days = set(setup.get("working_days", range(7)))

    # 1. Unique IDs in every entity.
    for items, key, label in [
        (territories, "territory_id", "territory"),
        (distributors, "distributor_id", "distributor"),
        (outlets, "outlet_id", "outlet"),
        (skus, "sku_id", "SKU"),
        (reps, "rep_id", "rep"),
        (beats, "beat_id", "beat"),
    ]:
        for dup in _duplicates(items, key):
            rep.errors.append(f"duplicate {label} id '{dup}'")

    territory_ids = {t["territory_id"] for t in territories}
    distributor_of = {d["distributor_id"]: d for d in distributors}
    outlet_of = {o["outlet_id"]: o for o in outlets}
    rep_of = {r["rep_id"]: r for r in reps}

    # 2. Distributor -> territory.
    for d in distributors:
        if d["territory_id"] not in territory_ids:
            rep.errors.append(f"distributor {d['distributor_id']} points to unknown territory {d['territory_id']}")

    # 3. Outlet -> distributor, and sane coordinates.
    for o in outlets:
        if o["distributor_id"] not in distributor_of:
            rep.errors.append(f"outlet {o['outlet_id']} points to unknown distributor {o['distributor_id']}")
        if not (-90 <= o["lat"] <= 90 and -180 <= o["lon"] <= 180):
            rep.errors.append(f"outlet {o['outlet_id']} has invalid coordinates ({o['lat']}, {o['lon']})")

    # 4. Rep -> distributor.
    for r in reps:
        if r["distributor_id"] not in distributor_of:
            rep.errors.append(f"rep {r['rep_id']} points to unknown distributor {r['distributor_id']}")

    # 5. Beat -> rep, beat day, beat outlets belong to the rep's distributor.
    beats_per_outlet: Counter = Counter()
    reps_with_beats = set()
    for b in beats:
        r = rep_of.get(b.get("rep_id"))
        if r is None:
            rep.errors.append(f"beat {b['beat_id']} has no valid rep (rep_id={b.get('rep_id')})")
        else:
            reps_with_beats.add(r["rep_id"])
        if b.get("weekday") not in working_days:
            rep.errors.append(f"beat {b['beat_id']} is scheduled on a non-working day ({b.get('weekday')})")
        if not b.get("outlets"):
            rep.warnings.append(f"beat {b['beat_id']} has no outlets")
        for oid in b.get("outlets", []):
            beats_per_outlet[oid] += 1
            o = outlet_of.get(oid)
            if o is None:
                rep.errors.append(f"beat {b['beat_id']} lists unknown outlet {oid}")
            elif r is not None and o["distributor_id"] != r["distributor_id"]:
                rep.errors.append(
                    f"beat {b['beat_id']}: outlet {oid} belongs to {o['distributor_id']}, "
                    f"but rep {r['rep_id']} works for {r['distributor_id']}"
                )

    # 6. Every outlet is on exactly one beat (otherwise nobody visits it, or two reps do).
    for o in outlets:
        n = beats_per_outlet[o["outlet_id"]]
        if n == 0:
            rep.errors.append(f"outlet {o['outlet_id']} is not on any beat")
        elif n > 1:
            rep.errors.append(f"outlet {o['outlet_id']} is on {n} beats (expected exactly 1)")

    for r in reps:
        if r["rep_id"] not in reps_with_beats:
            rep.warnings.append(f"rep {r['rep_id']} has no beats assigned")

    # 7. SKU master: no orphan SKUs (every SKU has a known category).
    for s in skus:
        if s.get("category") not in categories:
            rep.errors.append(f"SKU {s['sku_id']} has unknown category '{s.get('category')}'")
        if s.get("list_price", 0) <= 0:
            rep.errors.append(f"SKU {s['sku_id']} has non-positive list price")
    used = {s.get("category") for s in skus}
    for c in sorted(categories - used):
        rep.warnings.append(f"category '{c}' has no SKUs")

    return rep
