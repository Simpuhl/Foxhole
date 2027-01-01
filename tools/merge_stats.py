"""Choose between the game's stats (data/game-stats.json) and the wiki's (data/stats.json), one value at a time.

  python tools/merge_stats.py             how many values come from where, and every difference
  python tools/merge_stats.py --record    the same, and write data/stat-sources.json

The game's value is used for the fields that were proven (docs/stats-from-game.md). The wiki fills the rest and is the cross-check.
HOLD lists differences that are not understood yet: there the wiki's value stays.
"""
import argparse
import copy
import sys

from common import DATA, load_json, save_json

# Fields that the game decides, when the wiki lists a value too. An empty wiki field stays empty, because the tables are full of
# defaults that mean nothing (every push gun has a fuel tank of 100).
FIELDS = """vehicle_hp structure_hp disable repair armour_hp min_pen_chance max_pen_chance fuelcap fueltype fuelrate fuelrate_water
         speed offspeed boostspeed airspeed""".split()
# Loose: the wiki may have rounded these to a whole number, or cut a digit off.
LOOSE = {"FireRate", "disable"}
ARM_FIELDS = ["ReloadTime", "RangeMax", "RangeEffective", "FireRate", "MagazineSize"]
# (item, weapon or "", field) -> why the wiki's value stays although the game's table says something else.
RELIC = "official notes for hotfix 1.62.11.5 lowered it to the wiki's number, and the files still have the old one"
HOLD = {
    ("Storm Tank", "Garage", "cost"): RELIC,
    ("PL-1 “Phalanx”", "Garage", "cost"): RELIC,
    ("Balfour Stockade 75mm", "75mm Cannon", "RangeEffective"): "official notes for update 68 say 42.5 m, the table does not",
    ("945g “Stygian Bolt”", "94.5mm Cannon", "RangeEffective"): "the wiki's 42.5 m is not in the gun's table, and its source is not known",
}


def number(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def same(a, b, loose=False):
    """Equal, or the same number rounded differently. loose: the wiki may have rounded it further, see LOOSE."""
    x, y = number(a), number(b)
    if x is None or y is None:
        return (a or "") == (b or "")
    digits = min(len(s.partition(".")[2]) for s in (a, b))
    return abs(x - y) <= ((1 if loose and digits else .5) * 10 ** -digits + .006 if digits or loose else 1e-9)


def ammo_names(arm):
    return {arm[f"AmmoName{i}"].replace("⧸", "/") for i in range(1, 6) if arm.get(f"AmmoName{i}")}


def pair(arm, arms, guns):
    """The game's weapons that a wiki row describes: those with the same ammo. Never chosen by their numbers."""
    ammo = ammo_names(arm)
    found = [g for g in guns if ammo & set(g["ammo"])]
    rows = [a for a in arms if ammo_names(a) & ammo]
    if not ammo and len(arms) == len({tuple(g["ammo"]) for g in guns}):      # the wiki forgot the ammo: pair by what is left over
        taken = [a for a in arms if ammo_names(a)]
        left = [g for g in guns if not any(ammo_names(a) & set(g["ammo"]) for a in taken)]
        kinds = {tuple(g["ammo"]) for g in left}
        if len(kinds) == 1 and len(arms) - len(taken) == 1:
            return left, [arm]
    return found, rows


def merge(stats, game):
    """Returns the stats to publish and one record per compared value: {item, where, field, wiki, game, used, note}."""
    out, log = copy.deepcopy(stats), []
    for name, d in out["items"].items():
        g = game["items"].get(name)
        if not g:
            continue

        def choose(target, where, field, value, fill=False):
            old = target.get(field)
            note = HOLD.get((name, where, field), "")
            if value is None and old is None:
                return
            row = {"item": name, "where": where, "field": field, "wiki": old, "game": value, "used": "wiki", "note": note}
            if value is not None and same(old, value, field in LOOSE):
                row["used"] = "game"                       # the wiki's spelling of the same number stays, so nothing moves in the PDFs
            elif value is not None and not note and (old is not None or fill):
                row["used"] = "game"
                target[field] = value
            elif value is not None and old is None:
                return
            log.append(row)

        for f in FIELDS:
            choose(d, "", f, g.get(f))
        seats = int(d.get("crew") or 0) + int(d.get("passengers") or 0)
        if d.get("crew") and "seats" in g:
            log.append({"item": name, "where": "", "field": "crew + passengers", "wiki": str(seats), "game": str(g["seats"]), "used": "wiki", "note": "cross-check only"})
        arms(d, g, name, choose, log)
        cost(d, g, name, choose, log)
    return out, log


def arms(d, g, name, choose, log):
    for arm in d["arms"]:
        label = arm.get("ArmamentName", "weapon")
        guns, rows = pair(arm, d["arms"], g["arms"])
        if not guns:
            log.extend({"item": name, "where": label, "field": f, "wiki": arm[f], "game": None, "used": "wiki", "note": "no weapon with this ammo found in the game"}
                       for f in ARM_FIELDS if f in arm)
            continue
        before = dict(arm)
        for f in ARM_FIELDS:
            values = {x.get(f) for x in guns}
            if len(values) > 1:
                log.append({"item": name, "where": label, "field": f, "wiki": arm.get(f), "game": " or ".join(sorted(map(str, values))), "used": "wiki", "note": "several weapons use this ammo"})
                continue
            value = values.pop()
            if f == "RangeMax" and value:                   # the nearest distance is shown where the wiki shows it, and for indirect fire
                low = guns[0].get("RangeMin", "0")
                if "-" in (arm.get(f) or "") or arm.get(f) is None and float(low) >= 20:
                    value = f"{low}-{value}"
            if f == "RangeEffective" and value is None and guns[0].get("RangeMax") == before.get(f):
                continue
            if f == "MagazineSize" and value is None and before.get(f) == "1":
                continue
            choose(arm, label, f, value, fill=True)


def cost(d, g, name, choose, log):
    """Costs are compared as a whole. Materials keep the wiki's order when nothing changed."""
    for p in d["prod"]:
        recipe = next((r for r in g.get("prod", []) if r["Source"] == p["Source"]), None)
        mine = {p[f"InputItem{i}"]: int(p[f"InputItem{i}Amount"]) for i in range(1, 7) if p.get(f"InputItem{i}")}
        theirs = dict(recipe["cost"] if recipe else g.get("field_cost") or [])
        note = HOLD.get((name, p["Source"], "cost"), "")
        log.append({"item": name, "where": p["Source"], "field": "cost", "wiki": listing(mine), "game": listing(theirs), "used": "wiki" if note or not theirs else "game", "note": note})
        if theirs and mine != theirs and not note:
            for i in range(1, 7):
                p.pop(f"InputItem{i}", None), p.pop(f"InputItem{i}Amount", None)
            for i, (item, n) in enumerate(theirs.items(), 1):
                p[f"InputItem{i}"], p[f"InputItem{i}Amount"] = item, str(n)
        if recipe:
            for f in ("InputVehicle", "InputPower", "ProductionTime"):
                old = (p.get(f) or "").replace("’", "'")
                choose({f: old or None} if old == (recipe.get(f) or "").replace("’", "'") else p, p["Source"], f, (recipe.get(f) or "").replace("’", "'") or None, fill=True)
            parts = {p[f"ExtraPart{i}"]: int(p[f"ExtraPart{i}Amount"]) for i in (1, 2) if p.get(f"ExtraPart{i}")}
            if parts or recipe["parts"]:
                log.append({"item": name, "where": p["Source"], "field": "aircraft parts", "wiki": listing(parts), "game": listing(dict(recipe["parts"])), "used": "game", "note": ""})
                if parts != dict(recipe["parts"]):
                    for i, (item, n) in enumerate(recipe["parts"], 1):
                        p[f"ExtraPart{i}"], p[f"ExtraPart{i}Amount"] = item, str(n)


def listing(cost):
    return ", ".join(f"{n} {item}" for item, n in sorted(cost.items()))


def differs(r):
    return not same(r["wiki"], r["game"], r["field"] in LOOSE)


def confirm(log, stats, game):
    """For each changed weapon value: the same gun on another vehicle (same ammo and the same numbers in the game's table)
    where the wiki already shows the value that the game gives."""
    guns = {}
    for name, d in stats["items"].items():
        for arm in d["arms"]:
            found = pair(arm, d["arms"], game["items"][name]["arms"])[0] if name in game["items"] else []
            if found:
                guns[name, arm.get("ArmamentName", "weapon")] = {k: v for k, v in found[0].items() if k != "mount"}
    for r in changes(log):
        gun = guns.get((r["item"], r["where"]))
        r["confirmed_by"] = list(dict.fromkeys(o["item"] for o in log if gun and o["field"] == r["field"] and o["item"] != r["item"] and o["wiki"] is not None
                                               and not differs(o) and guns.get((o["item"], o["where"])) == gun))
    return log


def changes(log):
    """Values that the guides show differently because of the game."""
    return [r for r in log if r["used"] == "game" and differs(r)]


def kept(log):
    """Differences where the wiki's value stays."""
    return [r for r in log if r["used"] == "wiki" and r["game"] is not None and r["wiki"] is not None and differs(r)]


def summary(log):
    out = {}
    for f in dict.fromkeys(r["field"] for r in log):
        rows = [r for r in log if r["field"] == f]
        both = [r for r in rows if r["game"] is not None and r["wiki"] is not None]
        out[f] = {"game": sum(r["used"] == "game" for r in rows), "wiki": sum(r["used"] == "wiki" for r in rows), "compared": len(both), "equal": sum(not differs(r) for r in both)}
    return out


def load():
    """The stats the guides are made from."""
    stats, game = load_json(DATA / "stats.json"), load_json(DATA / "game-stats.json")
    if not game:
        return stats, []
    out, log = merge(stats, game)
    out["read"] = game["read"]
    return out, confirm(log, stats, game)


def record(log):
    """data/stat-sources.json: for each field how many values come from where, and every difference."""
    save_json(DATA / "stat-sources.json", {"fields": summary(log), "changed": changes(log), "kept": kept(log)})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--record", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    log = load()[1]
    line = lambda r: f"  {r['item']}{' / ' + r['where'] if r['where'] else ''}: {r['field']}  wiki {r['wiki'] or '–'}  game {r['game'] or '–'}{'  (' + r['note'] + ')' if r['note'] else ''}{'  [wiki agrees on ' + ', '.join(r['confirmed_by'][:2]) + ']' if r.get('confirmed_by') else ''}"
    print(f"{'field':20}{'from game':>10}{'from wiki':>10}{'compared':>10}{'equal':>7}")
    for f, n in summary(log).items():
        print(f"{f:20}{n['game']:>10}{n['wiki']:>10}{n['compared']:>10}{n['equal']:>7}")
    for title, rows in (("CHANGED BY THE GAME", changes(log)), ("DIFFERENT, WIKI KEPT", kept(log))):
        print(f"\n{title} ({len(rows)})")
        print("\n".join(line(r) for r in rows))
    if a.record:
        record(log)


if __name__ == "__main__":
    main()
