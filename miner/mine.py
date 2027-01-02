"""Compare the installed game with what the repository was made from, and render what changed.

  python miner/mine.py status                what changed since the last run (changes nothing)
  python miner/mine.py render                add new vehicles to data/roster.json and render everything new or changed
  python miner/mine.py render --only nakki   render these items again (part of a name is enough)
  python miner/mine.py render --all          render everything again (about 1 to 1.5 hours)
  python miner/mine.py render --accept       keep the current pictures and only record the installed build
"""
import argparse
import hashlib
import json
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from PIL import Image

from assets import Assets
from common import CACHE, DATA, load_json, load_roster, picture_path, save_json, save_roster, slugify, wide_path
from pak import Pak, find_game
from render import build_scene, fit, grade, outline, same_picture, shoot
from vehicles import Blueprints

MANIFEST, IGNORED, REPORT = DATA / "manifest.json", DATA / "ignored.json", CACHE / "mine-report.json"
SIZES = {"tanks": (1080, 800), "planes": (1160, 1000), "ships": (1000, 952), "vehicles": (1136, 800), "guns": (1240, 626)}
LAND_TYPES = {"Landing APC"}


def view(item):
    """Everything that decides the picture apart from the game files."""
    keys = ("code", "parts", "yaw", "width", "height", "spp", "waterline", "wide")
    return hashlib.sha1(json.dumps({k: item.get(k) for k in keys}, sort_keys=True).encode()).hexdigest()[:12]


def guess_kind(v):
    if v["profile"] == "FieldWeapon" or "/Structures/" in v["blueprint"]:
        return "guns"
    if "aircraft" in v["blueprint"].split("/")[-1].lower() or "aircraft" in v["profile"].lower():
        return "planes"
    if any(w in v["profile"] + v["movement"] + v["blueprint"] + v["type"] for w in ("Ship", "Boat", "boat", "Submarine", "Landing", "Freighter", "Barge")):
        return "ships"
    # The tank board has no neutral strip, so neutral relic tanks go with the vehicles.
    return "tanks" if "Tank" in v["type"] and "Tanker" not in v["type"] and v["faction"] != "Both" else "vehicles"


def measure(assets, roster):
    """data/sizes.json: how many metres fit across each tank's picture. The tank board uses it to draw them all to one scale."""
    out = {}
    for item in roster:
        if item["kind"] == "tanks" and not item.get("removed"):
            assets.start()
            points = outline(assets, Blueprints(assets).parts(item))
            out[item["slug"]] = {}
            for name, v in (("picture", item), ("wide", item.get("wide"))):
                if v:
                    _, _, _, half, aspect, _, dist = fit(points, v["yaw"], v["width"], v["height"])
                    out[item["slug"]][name] = round(float(2 * half * aspect * dist) / 100, 2)
    save_json(DATA / "sizes.json", out)


def new_item(code, v):
    kind = guess_kind(v)
    w, h = SIZES[kind]
    if v["faction"] == "Both" and kind in ("vehicles", "ships"):
        w, h = (1000, 848) if kind == "vehicles" else (1180, 800)
    short = v["name"].split("“")[1].split("”")[0] if "“" in v["name"] else v["name"]
    item = {"slug": slugify(v["name"]), "name": v["name"], "kind": kind, "faction": v["faction"], "type": v["type"], "short": short, "aka": [],
            "role": "", "code": code, "yaw": 140, "width": w, "height": h, "check": "New: added automatically. See docs/game-update.md, then delete this line."}
    if kind == "vehicles":
        item["label"] = v["type"]
    if kind == "guns":
        item["label"] = v["type"]
    if kind == "ships" and v["type"] not in LAND_TYPES:
        item["water"] = True
    return item


def compare(pak, prints, roster, manifest):
    """Which roster items need a new picture, and why."""
    out = {}
    for item in roster:
        if item.get("removed"):
            continue
        old = manifest.get("items", {}).get(item["slug"])
        if not picture_path(item).exists():
            out[item["slug"]] = "no picture yet"
        elif not old:
            out[item["slug"]] = "never recorded"
        elif old["view"] != view(item):
            out[item["slug"]] = "its settings in data/roster.json changed"
        else:
            changed = [f for f, sha in old["files"].items() if prints(f) != sha]
            if changed:
                out[item["slug"]] = f"{len(changed)} game file(s) changed: " + ", ".join(sorted(f.split('/')[-1] for f in changed)[:4])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["status", "render"])
    ap.add_argument("--game")
    ap.add_argument("--only", nargs="+", metavar="NAME")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--accept", action="store_true")
    ap.add_argument("--minutes", type=float, default=0, help="stop after this long; run it again to carry on")
    a = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    began = time.time()
    pak = Pak(find_game(a.game))
    manifest, roster, ignored = load_json(MANIFEST, {}), load_roster(), load_json(IGNORED, {})
    same = pak.id == manifest.get("pak")
    print(f"Installed game: pak {pak.id}" + (f", Steam build {pak.steam_build}" if pak.steam_build else "") + f"\nRepository:     pak {manifest.get('pak')} (checked {manifest.get('checked')})"
          + ("\nThe game has not been updated since." if same else "\nTHE GAME HAS BEEN UPDATED."))
    pak.open_index()
    assets = Assets(pak)
    game = Blueprints(assets).vehicles()
    known = {i.get("code", "").lower() for i in roster}
    new = {c: v for c, v in game.items() if c not in known and v["code"] not in ignored}
    gone = [i for i in roster if not i.get("removed") and i.get("code", "").lower() not in game]
    renamed = [(i, game[i["code"].lower()]["name"]) for i in roster if i.get("code", "").lower() in game
               and plain(game[i["code"].lower()]["name"]) not in (plain(i["name"]), plain(i.get("game_name", "")))]
    for v in new.values():
        print(f"NEW      {v['name']} ({v['faction']}, {v['type'] or 'no type given'}, BP{v['code']})")
    for i in gone:
        print(f"GONE     {i['name']} (BP{i.get('code')}) is not in the game files any more")
    for i, n in renamed:
        print(f"RENAMED  {i['name']} is now called {n}")
    by_slug = {i["slug"]: i for i in roster}
    todo = compare(pak, pak.sha, roster, manifest)
    for s, why in todo.items():
        print(f"RENDER   {by_slug[s]['name']}: {why}")
    print(f"{len(game)} vehicles and guns in the game, {sum(not i.get('removed') for i in roster)} in the roster, {len(ignored)} left out on purpose. "
          f"New: {len(new)}, gone: {len(gone)}, renamed: {len(renamed)}, to render: {len(todo)}")
    if a.action == "status":
        return

    for v in new.values():
        item = new_item(v["code"], v)
        roster.append(item)
        by_slug[item["slug"]] = item
        todo[item["slug"]] = "new in the game"
    if new:
        save_roster(roster)
    if a.all:
        todo = {i["slug"]: "asked for" for i in roster if not i.get("removed")}
    if a.only:
        todo = {i["slug"]: "asked for" for i in roster if not i.get("removed") and any(o.lower() in i["slug"] or o.lower() in i["name"].lower() for o in a.only)}
        if not todo:
            raise SystemExit(f"Nothing in data/roster.json matches {a.only}")
    report = load_json(REPORT, {})
    if report.get("pak") != pak.id:
        report = {"pak": pak.id, "steam_build": pak.steam_build, "previous": manifest.get("pak"), "new": [], "gone": [], "renamed": [], "pictures": [], "unchanged": [], "problems": []}
    note = lambda key, x: report[key].append(x) if x not in report[key] else None
    for v in new.values():
        note("new", v["name"])
    for i in gone:
        note("gone", i["name"])
    for i, n in renamed:
        note("renamed", f"{i['name']} -> {n}")
    measure(assets, roster)
    left = 0
    for n, slug in enumerate(todo, 1):
        item, t = by_slug[slug], time.time()
        if a.minutes and time.time() - began > 60 * a.minutes:
            left = len(todo) - n + 1
            break
        assets.start()
        blueprints = Blueprints(assets)
        try:
            parts = blueprints.parts(item)
            scene = build_scene(assets, parts)
            pictures = [(picture_path(item), item)] + ([(wide_path(item), {**item, **item["wide"]})] if item.get("wide") else [])
            result = "unchanged"
            for path, v in ([] if a.accept else pictures):
                im = grade(shoot(scene, v["yaw"], v["width"], v["height"], v.get("spp", 36), v.get("waterline")))
                if path.exists() and same_picture(Image.open(path), im):
                    continue
                path.parent.mkdir(parents=True, exist_ok=True)
                im.save(path, optimize=True)
                result = "new picture"
        except Exception as e:
            print(f"FAILED   {item['name']}: {e!r}", flush=True)
            note("problems", f"{item['name']} could not be rendered: {e!r}")
            continue
        for m in scene["missing"]:
            if f"{m}" not in item.get("known_missing", []):
                print(f"         no texture: {m}")
                note("problems", f"{item['name']}: no texture for {m}, so that part is plain grey")
        note("pictures" if result == "new picture" else "unchanged", item["name"])
        manifest.setdefault("items", {})[slug] = {"view": view(item), "files": dict(sorted(assets.used.items()))}
        save_json(MANIFEST, manifest)
        save_json(REPORT, report)
        print(f"{n}/{len(todo)}  {item['name']}: {result} ({time.time() - t:.0f} s)", flush=True)
    if left:
        print(f"Stopped after {a.minutes:g} minutes with {left} to go. Run the same command again to carry on.")
        sys.exit(3)
    failed = [p for p in report["problems"] if "could not be rendered" in p]
    if not a.only and not failed:
        manifest.update(pak=pak.id, steam_build=pak.steam_build or ("" if not same else manifest.get("steam_build", "")), checked=date.today().isoformat())
        manifest["items"] = {s: manifest["items"][s] for s in sorted(manifest["items"]) if s in by_slug}
    save_json(MANIFEST, manifest)
    save_json(REPORT, report)
    if failed:
        raise SystemExit(f"{len(failed)} item(s) failed. Fix them before building the boards.")


def plain(name):
    return "".join(c for c in name.lower() if c.isalnum())


if __name__ == "__main__":
    main()
