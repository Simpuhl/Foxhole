"""Starting point for stats from the game files: compares the fields that are already understood with the saved wiki stats.
Changes nothing.    python miner/probe_stats.py [--game FOLDER] [--dump CODENAME]"""
import argparse
import sys
from pathlib import Path
from pprint import pprint

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from assets import Assets
from common import DATA, load_json, load_roster
from pak import Pak, find_game
from vehicles import Blueprints

# wiki field: (value from the BPVehicleDynamicData row, tolerance)
FIELDS = {
    "vehicle_hp": (lambda d: d["MaxHealth"], .01),
    "disable": (lambda d: 100 - 100 * d["MinorDamagePercent"], .51),
    "repair": (lambda d: d["RepairCost"], .01),
    "armour_hp": (lambda d: d["TankArmour"], .01),
    "min_pen_chance": (lambda d: 100 * d["TankArmourMinPenetrationChance"], .51),
    "max_pen_chance": (lambda d: 100 - 100 * d["MinTankArmourPercent"], .51),
    "fuelcap": (lambda d: d["FuelCapacity"], .01),
    "fuelrate": (lambda d: 60 * d["FuelConsumptionPerSecond"], .06),
    "fuelrate_water": (lambda d: 60 * d["FuelConsumptionPerSecond"] * d["SwimmingFuelConsumptionModifier"], .06),
    "slots": (lambda d: d["ItemHolderCapacity"], .01),                       # not solved: see docs/stats-from-game.md
}


def mounts(blueprints, code):
    """Code names of the weapon and seat mounts on a vehicle."""
    parts = blueprints.components(blueprints.ref(code)).values()
    return [c["p"]["MountCodeName"] for c in parts if c["p"].get("MountCodeName") not in (None, "None")]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--game")
    ap.add_argument("--dump", metavar="CODENAME", help="print everything known about one vehicle, for example MediumTankC")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    assets = Assets(Pak(find_game(a.game)).open_index())
    blueprints = Blueprints(assets)
    rows = {k.lower(): v for k, v in assets.table("BPVehicleDynamicData").items()}
    mount_rows = {k.lower(): v for k, v in assets.table("BPMountDynamicData").items()}
    if a.dump:
        pprint(rows.get(a.dump.lower()), sort_dicts=False)
        for m in mounts(blueprints, a.dump):
            print("\nMount", m)
            pprint(mount_rows.get(m.lower()), sort_dicts=False)
        return
    wiki = load_json(DATA / "stats.json")["items"]
    for field, (value, tolerance) in FIELDS.items():
        right, wrong = 0, []
        for item in load_roster():
            row, w = rows.get(item.get("code", "").lower()), wiki[item["name"]].get(field)
            if not row or w is None:
                continue
            try:
                w = float(w)
            except ValueError:
                continue
            g = value(row)
            if abs(g - w) <= tolerance:
                right += 1
            else:
                wrong.append(f"{item['name']}: game {g:g}, wiki {w:g}")
        print(f"{field:15} {right} of {right + len(wrong)} match" + ("   " + "; ".join(wrong[:4]) if wrong else ""))


if __name__ == "__main__":
    main()
