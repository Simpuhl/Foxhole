"""Read the stats of every roster item from the installed game and write data/game-stats.json.

  python miner/stats.py                      write data/game-stats.json
  python miner/stats.py --show falchion      print what was found for one item (part of a name is enough)

It never looks at the wiki. Only values with a proven source are written: docs/stats-from-game.md says how each one was proven.
Anything else is left out, and the guides then keep the wiki's value. tools/merge_stats.py does the comparing and choosing.
"""
import argparse
import json
import math
import re
import sys
from datetime import date
from pathlib import Path
from pprint import pprint

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from assets import Assets
from common import CACHE, DATA, load_json, load_roster, save_json
from pak import Pak, find_game
from vehicles import Blueprints

TABLES = "/Game/Blueprints/Data/"
STATIONS = {1: "Small Assembly Station", 2: "Large Assembly Station", 3: "Dry Dock"}
NO_ROAD = {"ships", "planes"}                               # they do not drive on the movement profiles
TRACK = re.compile("Locomotive|Car$|Caboose|Crane$")        # trains run on rails, with their own speeds and fuel unit
# Bullets and RPGs fly on to MaxReachability and are accurate to MaxDistance. Everything else stops at MaxDistance.
DIRECT = {"MGAmmo", "AssaultRifleAmmo", "ATRifleAmmo", "AircraftAmmo", "RPGAmmo"}
# The tables' range for these is not the one in the game, and where the real one comes from is not known.
RANGE_UNKNOWN = {"HELaunchedGrenade", "MiniDepthChargeAmmo", "SurfaceWaterMine"}


def text(n, digits=2):
    """12.50 -> '12.5', the way the wiki writes its numbers."""
    return f"{round(n + 1e-6, digits):.{digits}f}".rstrip("0").rstrip(".") if digits else str(round(n))


def overlay(base, child):
    """A child blueprint only stores what differs, also inside structs."""
    out = dict(base)
    for k, v in child.items():
        out[k] = overlay(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


class Stats:
    def __init__(self, assets):
        self.a, self.bp = assets, Blueprints(assets)
        table = lambda name: {k.lower(): v for k, v in assets.table(name).items()}
        self.vehicles, self.structures = table("BPVehicleDynamicData"), table("BPStructureDynamicData")
        self.air, self.ships, self.mounts = table("BPAirDynamicData"), table("BPShipDynamicData"), table("BPMountDynamicData")
        k = assets.pkg(TABLES + "BPVehicleMovementProfileList")
        rows = k.export(next(e for e in k.exports if e["name"].startswith("Default__")))[0]["VehicleMovementProfileMap"]
        self.movement = {a.split("::")[-1]: b for a, b in rows}
        self.names, self.recipes = self.item_names(), self.factory_recipes()

    def defaults(self, ref):
        out = {}
        for b in self.bp.chain(ref):
            out = overlay(out, b["defaults"])
        return out

    def item_names(self):
        """Code name of every item, material and part -> the name players see."""
        out = {}
        for low in self.a.pak.refs:
            base = low.split("/")[-1]
            if base.startswith("bp") and ("pickup" in base or "/blueprints/resources/" in low or "/structures/ships/bpshippart" in low):
                d = self.defaults(low)
                if d.get("CodeName") and d.get("DisplayName"):
                    out[d["CodeName"].lower()] = d["DisplayName"]
        return out

    def factory_recipes(self):
        """Vehicle -> where a facility builds it, from what, how long and with how much power."""
        out = {}
        for n, station in STATIONS.items():
            d = self.defaults(f"/Game/Blueprints/Structures/Facilities/BPFacilityVehicleFactory{n}")
            for part in [d] + [m for _, m in d.get("Modifications") or []]:       # the station itself, then its upgrades
                for i in part["AssemblyItems"]:
                    out.setdefault(i["CodeName"].lower(), []).append({
                        "Source": station, "InputPower": text(-d["PowerGridInfo"]["PowerDelta"] / 1000),
                        "ProductionTime": text(i["Duration"]), "from": "" if i["RequiredCodeName"] == "None" else i["RequiredCodeName"]})
        return out

    def components(self, ref):
        """Component name -> (class, properties)."""
        kinds = {}
        for b in self.bp.chain(ref):
            for group in ("native", "tmpl"):
                for name, (kind, _) in b[group].items():
                    kinds[name.replace("_GEN_VARIABLE", "")] = kind
        return {n: (kinds.get(n, ""), c["p"]) for n, c in self.bp.components(ref).items()}

    def cost(self, amounts, times=1):
        rows = [amounts["Resource"], *amounts["OtherResources"]] if amounts else []
        return [(self.names[r["CodeName"].lower()], r["Quantity"] * times) for r in rows if r["CodeName"] != "None"]

    def top_speed(self, movement, force):
        """The speed where the engine only just beats the drag: force = air * v^2 + rolling * v."""
        m = self.movement[movement]
        air, roll = m["AirResistance"], m["RollingResistance"]
        return (math.sqrt(roll * roll + 4 * air * force) - roll) / (2 * air)

    def weapon(self, row, ammo, loader=None, every=None):
        """Wiki field names -> values. loader: the reload on the seat of a battle tank's loader. every: seconds between a plane's shots."""
        out, rounds = {"ammo": [self.names.get(a.lower(), a) for a in ammo]}, row["MaxAmmo"]
        reload, firing = loader or row["ReloadDuration"], row["FiringDuration"]
        if reload > 0:                                      # 0: the length of an animation decides
            out["ReloadTime"] = text(reload)
        if rounds > 1:
            out["MagazineSize"] = str(rounds)
        if every:
            out["FireRate"] = text(60 / every, 1)
        elif rounds == 1 and firing > 0 and reload > 0:     # with a loader, both things happen at the same time
            out["FireRate"] = text(60 / (max(firing, reload) if loader else firing + reload), 1)
        near, far, reach = (row[k] / 100 for k in ("MinDistance", "MaxDistance", "MaxReachability"))
        if far > 0 and not RANGE_UNKNOWN & set(ammo):
            if DIRECT & set(ammo):
                out["RangeMax"] = text(max(far, reach), 1)
                if reach > far and "RPGAmmo" not in ammo:   # the wiki never gives one for RPGs, so nothing confirms it
                    out["RangeEffective"] = text(far, 1)
            else:
                out["RangeMax"] = text(far, 1)
                out["RangeMin"] = text(near, 1)
        return out

    def weapons(self, ref, comp):
        seats, out = [], []
        for name, (kind, p) in comp.items():
            code = p.get("MountCodeName")
            if kind in ("VehicleSeatComponent", "StructureSeatComponent") and p.get("bIsEnabled", True) and code not in (None, "None"):
                d = self.defaults(p["MountComponent"].split(".")[0]) if p.get("MountComponent") else {}
                ammo = (d.get("MultiAmmo") or {}).get("CompatibleAmmoNames") or [a for a in [d.get("AmmoName")] if a and a != "None"]
                seats.append((p.get("Index", 0), code, self.mounts.get(code.lower()), d, ammo))
        for index, code, row, d, ammo in seats:
            if row and ammo and row["MaxAmmo"] > 0:
                loader = next((r["ReloadDuration"] for _, _, r, e, _ in seats if r and e.get("TargetMountIndex") == index and d.get("bRequiresExternalReload")), None)
                out.append({"mount": code, **self.weapon(row, ammo, loader)})
        for w in self.defaults(ref).get("WeaponConfigs") or []:                   # guns that a pilot fires
            row = self.mounts.get(w["WeaponCodeName"].lower())
            if row:
                out.append({"mount": w["WeaponCodeName"], **self.weapon(row, [w["AmmoCodeName"]], every=w["FiringRate"])})
        return sorted(out, key=lambda w: w["mount"])

    def item(self, it, by_code):
        code = it["code"].lower()
        ref = self.bp.ref(it["code"])
        d, comp, v = self.defaults(ref), self.components(ref), self.vehicles.get(code)
        if not v:
            v = self.structures[code]
            return {"structure_hp": text(v["MaxHealth"]), "repair": text(v["RepairCost"]), "field_cost": self.cost(v["ResourceAmounts"]), "arms": self.weapons(ref, comp)}
        out = {"vehicle_hp": text(v["MaxHealth"]), "disable": text(100 - 100 * v["MinorDamagePercent"]), "repair": text(v["RepairCost"])}
        if v["TankArmour"]:
            out.update(armour_hp=text(v["TankArmour"]), min_pen_chance=text(100 * v["TankArmourMinPenetrationChance"], 0),
                       max_pen_chance=text(100 - 100 * v["MinTankArmourPercent"], 0))
        rails = bool(TRACK.search(it["type"]))
        if not rails:
            rate = 60 * v["FuelConsumptionPerSecond"]
            out.update(fuelcap=text(v["FuelCapacity"]), fuelrate=text(rate), fuelrate_water=text(rate * v["SwimmingFuelConsumptionModifier"]))
        fuel = (d.get("FuelTank") or {}).get("FuelItemCodeName")
        if fuel and fuel.lower() in self.names:
            out["fueltype"] = self.names[fuel.lower()]
        movement = str(d.get("VehicleMovementProfileType", "")).split("::")[-1]
        if code in self.air:
            out["airspeed"] = text(self.air[code]["MaxSpeedFromEngine"] / 100)
        elif (it["kind"] not in NO_ROAD or it["type"] == "Landing APC") and movement in self.movement and v["EngineForce"] and not rails and it["type"] != "Trailer":
            speed = self.top_speed(movement, v["EngineForce"])
            out.update(speed=text(speed), offspeed=text(speed * v["DefaultSurfaceMovementRate"]))
            if d.get("BoostSpeedModifier", 1) > 1:
                out["boostspeed"] = text(self.top_speed(movement, v["EngineForce"] * d["BoostSpeedModifier"]))
        out["seats"] = len({p.get("Index", 0) for kind, p in comp.values() if kind == "VehicleSeatComponent" and p.get("bIsEnabled", True)})
        out["field_cost"] = self.cost(v["ResourceAmounts"], v["ResourcesPerBuildCycle"])
        out["prod"] = []
        for r in self.recipes.get(code, []):
            r = dict(r)
            needed = r.pop("from")
            if needed:
                known = by_code.get(needed.lower())
                r["InputVehicle"] = known or self.defaults(self.bp.ref(needed))["DisplayName"]
            parts = [p["BasePartCodeName"].lower() for _, p in comp.values() if p.get("BasePartCodeName")]
            r["parts"] = [(self.names[p], parts.count(p)) for p in sorted(set(parts))]
            out["prod"].append({**r, "cost": self.cost(v["AltResourceAmounts"])})
        out["arms"] = self.weapons(ref, comp)
        return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", help="Foxhole's folder, if it is not in the usual place")
    ap.add_argument("--show", metavar="NAME", help="print one item and write nothing")
    a = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    pak = Pak(find_game(a.game)).open_index()
    stats, roster = Stats(Assets(pak)), [i for i in load_roster() if i.get("code")]
    by_code = {i["code"].lower(): i["name"] for i in roster}
    if a.show:
        for i in roster:
            if a.show.lower() in i["name"].lower():
                print(i["name"])
                pprint(stats.item(i, by_code), sort_dicts=False, width=150)
        return
    items = json.loads(json.dumps({i["name"]: stats.item(i, by_code) for i in roster}))      # as it will be read back
    old = load_json(DATA / "game-stats.json", {"items": {}})
    changed = [f"{n}: {k} {old['items'][n].get(k, 'not there')} -> {v}" for n, d in items.items() if n in old["items"] for k, v in d.items() if old["items"][n].get(k) != v]
    new = [n for n in items if n not in old["items"]]
    if new or changed or old.get("pak") != pak.id or len(items) != len(old["items"]):
        save_json(DATA / "game-stats.json", {"pak": pak.id, "read": date.today().isoformat(), "items": items})
    save_json(CACHE / "stats-report.json", {"changes": changed, "new": new})
    print(f"{len(items)} items read from pak {pak.id}: {len(new)} new, {len(changed)} changed values")
    print("\n".join("  " + c for c in changed[:60]))


if __name__ == "__main__":
    main()
