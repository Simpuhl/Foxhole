"""Refresh data/stats.json from the Official Foxhole Wiki (foxhole.wiki.gg, CC BY-NC-SA 4.0) and report what changed.

  python tools/fetch_wiki.py                     fetch and update (needs normal internet access, so run it on the PC)
  python tools/fetch_wiki.py --print-js          JavaScript that fetches the same tables from a browser tab on the wiki
  python tools/fetch_wiki.py --from raw.json     update from the file that JavaScript saved
"""
import argparse
import json
import sys
import time
from datetime import date
from urllib.parse import quote, urlencode

from common import CACHE, DATA, load_json, load_roster, save_json, save_roster

WIKI = "https://foxhole.wiki.gg"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
# Whole tables, no conditions: the wiki's firewall refuses queries with LIKE or OR.
TABLES = {
    "vehicles": """type faction status codename chassis vehicle_hp disable repair armour_type armour_hp min_pen_chance max_pen_chance crew passengers slots
        build_location fuelcap fueltype fuelrate fuelrate_water speed offspeed boostspeed boostspeed_off waterspeed waterspeed_Sub airspeed mobility
        shippable_size towing_power towed_weight intel_range""".split(),
    "structures": "type faction status codename structure_hp armour_type repair slots".split(),
    "armament2": """ArmamentIndex ArmamentName AmmoName1 AmmoName2 AmmoName3 AmmoName4 AmmoName5 ReloadTime RangeMax RangeEffective FireRate MagazineSize
        DeploymentNeeded SecondaryMode RangeSecondary""".split(),
    "Production": ["Source", "Output", "InputVehicle", "InputPower", "ProductionTime", "RecipeRank", "OutputAmount", "IsCrateOutput",
                   *[f"InputItem{i}{s}" for i in range(1, 7) for s in ("", "Amount")], *[f"ExtraPart{i}{s}" for i in (1, 2) for s in ("", "Amount")]],
}
JS = """// Run this in a browser tab that is open on https://foxhole.wiki.gg, then pass the saved file to: python tools/fetch_wiki.py --from <file>
const tables = %s, raw = {}, wait = ms => new Promise(r => setTimeout(r, ms));
for (const [table, fields] of Object.entries(tables)) {
  raw[table] = [];
  for (let offset = 0, tries = 0; ;) {
    const r = await fetch('/api.php?' + new URLSearchParams({action: 'cargoquery', format: 'json', formatversion: 2, tables: table, fields: '_pageName=page,' + fields.join(','), limit: 500, offset}));
    const j = r.ok ? await r.json() : {};
    await wait(1500);
    if (!j.cargoquery) { if (++tries > 6) throw Error(table + ' failed: ' + r.status + ' ' + JSON.stringify(j.error || '')); await wait(8000); continue; }
    raw[table].push(...j.cargoquery.map(x => x.title));
    if (j.cargoquery.length < 500) break;
    offset += 500;
  }
}
const a = document.createElement('a');
a.href = URL.createObjectURL(new Blob([JSON.stringify(raw)], {type: 'application/json'}));
a.download = 'foxhole-wiki-raw.json'; a.click();
Object.entries(raw).map(([k, v]) => k + ': ' + v.length).join(', ')"""


def get(url, state={}):
    """Plain request first; a real browser if the wiki refuses it."""
    import requests
    for wait in (5, 15, 30, 60, 0):
        try:
            if "browser" not in state:
                r = requests.get(url, headers={"User-Agent": UA, "Referer": WIKI + "/"}, timeout=40)
                if r.status_code == 403:
                    from playwright.sync_api import sync_playwright
                    print("The wiki refused a plain request; trying with a browser.")
                    state["pw"] = sync_playwright().start()
                    state["browser"] = state["pw"].chromium.launch().new_context(user_agent=UA)
                    state["browser"].new_page().goto(WIKI + "/wiki/Vehicles", wait_until="domcontentloaded")
                    continue
                code, body = r.status_code, r.text
            else:
                r = state["browser"].request.get(url, timeout=40000)
                code, body = r.status, r.text()
            if code == 200:
                d = json.loads(body)
                if "error" not in d:
                    return d
                code = d["error"]
        except (OSError, ValueError) as e:
            code = e
        if wait:
            print(f"Waiting {wait} s, the wiki answered: {code}", flush=True)
            time.sleep(wait)
    raise SystemExit(f"The wiki could not be read ({code}). data/stats.json was not changed.")


def fetch():
    raw = {}
    for table, fields in TABLES.items():
        raw[table], offset = [], 0
        while True:
            d = get(f"{WIKI}/api.php?" + urlencode({"action": "cargoquery", "format": "json", "formatversion": 2, "tables": table,
                                                    "fields": "_pageName=page," + ",".join(fields), "limit": 500, "offset": offset}))["cargoquery"]
            raw[table] += [x["title"] for x in d]
            time.sleep(1.2)
            if len(d) < 500:
                break
            offset += 500
        print(f"{table}: {len(raw[table])} rows")
    return raw


def assemble(raw, roster, old):
    """One entry per roster item. Returns the new data, the differences and things to look at."""
    raw = {t: [{k.replace(" ", "_"): v for k, v in r.items()} for r in rows] for t, rows in raw.items()}
    if len(raw["vehicles"]) < 150 or not raw["armament2"] or not raw["Production"]:
        raise SystemExit("The wiki returned far fewer rows than expected; data/stats.json was not changed.")
    clean = lambda r, skip=(): {k: v for k, v in r.items() if v not in ("", None) and k not in skip}
    rows = {r["page"]: r for r in raw["structures"] + raw["vehicles"]}
    codes = {r["codename"].lower(): r["page"] for r in raw["structures"] + raw["vehicles"] if r.get("codename")}
    items, notes = {}, []
    for it in roster:
        name = it["name"]
        row = rows.get(name) or rows.get(codes.get((it.get("code") or "-").lower()))
        if not row:
            notes.append(f"{name} is not in the wiki's tables" + (", so its previous stats were kept" if name in old else ", so it has no stats yet"))
            items[name] = old.get(name) or {"url": WIKI + "/wiki/" + quote(name.replace(" ", "_")), "available": True, "type": it["type"], "faction": it["faction"], "arms": [], "prod": []}
            continue
        page = row["page"]
        if page != name:
            notes.append(f"{name} is called {page} on the wiki")
        items[name] = {"url": WIKI + "/wiki/" + quote(page.replace(" ", "_")), "available": row.get("status") != "Unavailable", **clean(row, ("page", "status", "codename"))}
        if old.get(name, {}).get("equipped"):
            items[name]["equipped"] = old[name]["equipped"]
        items[name]["arms"] = sorted((clean(a, ("page",)) for a in raw["armament2"] if a["page"] == page), key=lambda a: float(a.get("ArmamentIndex") or 0))
        items[name]["prod"] = sorted((clean(p, ("page", "Output")) for p in raw["Production"] if p["Output"] == page), key=lambda p: float(p.get("RecipeRank") or 1))
        if it.get("check") and row.get("type"):
            it["type"] = row["type"]
        if row.get("type") and row["type"] != it["type"]:
            notes.append(f"{name}: the wiki's type is now {row['type']} (roster: {it['type']})")
        if it.get("removed") is None and not items[name]["available"]:
            notes.append(f"{name} is marked as unavailable on the wiki")
    have = {n for it in roster for n in (it["name"], codes.get((it.get("code") or "-").lower()))}
    ignored = {c.lower() for c in load_json(DATA / "ignored.json", {})}
    for r in raw["vehicles"]:
        if r["page"] not in have and r.get("status") != "Unavailable" and (r.get("codename") or "-").lower() not in ignored:
            notes.append(f"{r['page']} ({r.get('type')}) is on the wiki but not in data/roster.json")
    return items, differences(old, items), notes


def differences(old, new):
    out = []
    flat = lambda d: {**{k: v for k, v in d.items() if k not in ("arms", "prod", "url", "equipped")},
                      **{f"{a.get('ArmamentName', 'weapon')} {k}": v for a in d["arms"] for k, v in a.items() if k != "ArmamentIndex"},
                      **{f"production ({p.get('Source')}) {k}": v for p in d["prod"] for k, v in p.items()}}
    for name, d in new.items():
        if name not in old:
            out.append(f"{name}: new")
            continue
        a, b = flat(old[name]), flat(d)
        out += [f"{name}: {k} {a.get(k, 'not listed')} -> {b.get(k, 'not listed')}" for k in {**a, **b} if a.get(k) != b.get(k)]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--print-js", action="store_true")
    ap.add_argument("--from", dest="source")
    a = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    if a.print_js:
        print(JS % json.dumps(TABLES))
        return
    raw = load_json(a.source) if a.source else fetch()
    stats, roster = load_json(DATA / "stats.json"), load_roster()
    items, changes, notes = assemble(raw, roster, stats["items"])
    today = date.today().isoformat()
    save_json(DATA / "stats.json", {"fetched": {k: today for k in stats["fetched"]}, "items": items})
    save_roster(roster)
    save_json(CACHE / "wiki-report.json", {"changes": changes, "notes": notes})
    print(f"{len(items)} items, {len(changes)} changed values")
    print("\n".join(["  " + c for c in changes[:60]] + (["  ..."] if len(changes) > 60 else []) + ["NOTE  " + n for n in notes]))


if __name__ == "__main__":
    main()
