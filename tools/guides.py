"""The printable stats guides: a tank guide per faction (full and picture-only) and a full guide per faction for everything else."""
import html
import re
from urllib.parse import unquote

from common import FACTIONS
from pictures import board_picture, guide_picture

WIKI = "https://foxhole.wiki.gg"
esc = lambda s: html.escape(str(s))
# Tank classes in the order they are printed.
CLASSES = ["Tankette", "Scout Tank", "Light Tank", "Light Infantry Tank", "Siege Tank",
           "Assault Tank", "Cruiser Tank", "Destroyer Tank", "Battle Tank", "Super Tank"]
CLASS_NOTE = {
    "Tankette": "Small, cheap two-crew tracks", "Scout Tank": "Two-crew recon and light support",
    "Light Tank": "Fast, small-chassis tanks and variants", "Light Infantry Tank": "Machine-gun support for infantry",
    "Siege Tank": "Demolition of fortifications", "Assault Tank": "Medium tanks, the core of the line",
    "Cruiser Tank": "Medium tanks with a speed boost", "Destroyer Tank": "Low, heavily armoured, hull-mounted weapons",
    "Battle Tank": "Heavy tanks from the Large Assembly Station", "Super Tank": "The heaviest tank each faction fields",
}
THEMES = {
    "War": "--deep:#1d2f45;--main:#2f5278;--soft:#e4ebf2;--line:#b9c7d5;--ink:#17212c;--mute:#526273;",
    "Col": "--deep:#333d1f;--main:#5b6b32;--soft:#ebeedd;--line:#c5ccaa;--ink:#20251a;--mute:#5d6550;",
}
CSS = """
@page{size:Letter;margin:.55in .6in .65in}
*{box-sizing:border-box;margin:0;padding:0}
body{font:10pt/1.4 Arial,"Liberation Sans",Helvetica,sans-serif;color:var(--ink);-webkit-print-color-adjust:exact;print-color-adjust:exact}
a{color:var(--main);text-decoration:none}
header{background:var(--deep);color:#fff;padding:22pt 22pt 18pt;margin-bottom:16pt}
h1{font-size:27pt;line-height:1.1;font-weight:700}
header p{margin-top:5pt;font-size:10.5pt;opacity:.88}
.unit,.card,.tank,tr{break-inside:avoid}
h2{font-size:15pt;line-height:1.2;color:var(--deep);border-bottom:2pt solid var(--main);padding-bottom:3pt;margin:0 0 9pt;break-after:avoid;display:flex;justify-content:space-between;align-items:baseline}
h2 span{font-size:9pt;font-weight:400;color:var(--mute)}
.row{display:flex;gap:12pt;margin-bottom:12pt;break-inside:avoid}
.card{min-width:0;border:.75pt solid var(--line);background:#fff}
.card .txt{padding:7pt 9pt 8pt}
h3{font-size:12pt;line-height:1.25;color:var(--deep)}
h3 a{color:inherit}
.link{font-size:8pt;word-break:break-all}
.tag{display:inline-block;font-size:8pt;font-weight:600;background:#8a3b2a;color:#fff;padding:1pt 5pt;margin-top:3pt}
.wide{display:flex;flex:1}.wide .pic{flex:none}.wide .txt{align-self:center;padding:12pt 16pt}.wide h3{font-size:15pt}
.pic{background:var(--soft);overflow:hidden}
.pic img{width:100%;height:100%;object-fit:cover;object-position:50% 25%;display:block}
.icon,.none{background:var(--deep);color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5pt;text-align:center;padding:8pt}
.icon img{width:auto;height:auto;max-width:72%;max-height:78%;object-fit:contain}
.icon span,.none span{font-size:8pt;opacity:.85}
.tank{border:.75pt solid var(--line);margin-bottom:13pt}
.top{display:flex}
.top .pic{min-height:2.2in;flex:none;position:relative}
.top .pic:not(.icon) img{position:absolute;inset:0}
.top .txt{flex:1;padding:10pt 13pt}
.top h3{font-size:15pt}
.aka{font-size:9pt;color:var(--mute)}
.role{margin:5pt 0 6pt;font-size:10.5pt}
.role b,.cost b,.armtext b{display:block;font-size:8.5pt;color:var(--main)}
.grid{display:flex;background:var(--soft);border-top:.75pt solid var(--line)}
.grid div{flex:1;padding:6pt 8pt;border-left:.75pt solid var(--line)}
.grid div:first-child{border-left:0}
.grid b{display:block;font-size:8.5pt;color:var(--main)}
.grid span.v{font-size:13pt;font-weight:600;line-height:1.25}
small{display:block;font-size:8pt;font-weight:400;line-height:1.35;color:var(--mute)}
.na{font-size:9pt;font-weight:400;color:var(--mute)}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
thead{display:table-header-group}
th{font-size:8.5pt;text-align:left;color:var(--main);font-weight:600}
td,th{padding:3.5pt 8pt;border-top:.75pt solid var(--line);vertical-align:top}
.arms{font-size:9pt}.arms td:first-child{font-weight:600}
.armtext{padding:6pt 8pt;border-top:.75pt solid var(--line);font-size:9.5pt}
.cost{margin-bottom:6pt;font-size:9.5pt}
.cost ul{list-style:none}
td small{white-space:nowrap}
.glance td:nth-child(-n+2){white-space:nowrap}
.glance{font-size:8.5pt}.glance thead th{background:var(--deep);color:#fff;border:0}.glance td{padding:3pt 6pt}.glance th{padding:4pt 6pt}
.glance tbody tr:nth-child(even){background:var(--soft)}
.glancewrap{break-before:page}
.n{text-align:right}
.src{margin-top:8pt;font-size:8pt;color:var(--mute);break-inside:avoid}
"""
THEMES["Both"] = "--deep:#2f343a;--main:#59626c;--soft:#e9ebee;--line:#c3c8ce;--ink:#1c2024;--mute:#5a626b;"
# Section heading, note, and the wiki types that go in it, in print order.
GROUPS = {
    "vehicles": [
        ("Light utility vehicles", "Fast scout cars", ["Light Utility Vehicle"]),
        ("Armoured cars", "Light armour and weapons", ["Armoured Car"]),
        ("Half-tracks", "Troop carriers and mobile weapons", ["Half-Track"]),
        ("Trucks, tankers and buses", "Moving cargo, fuel and people", ["Truck", "Heavy-Duty Truck", "Fuel Tanker", "Transport Bus"]),
        ("Ambulances and fire engines", "Support behind the front", ["Ambulance", "Fire Engine"]),
        ("Motorcycles", "Small, quick two-seaters and intelligence bikes", ["Motorcycle", "Half-Track Motorcycle"]),
        ("Construction and hauling", "Building, lifting and harvesting", ["Construction Vehicle", "Advanced Construction Vehicle", "Crane", "Large Crane",
                                                                       "Flatbed Truck", "Flatbed Concrete Truck", "Harvester"]),
        ("Bicycle and relic vehicles", "Found in the world or built from relic materials", ["Bicycle", "Relic Vehicle", "Relic Truck", "Relic Armoured Car", "Relic Light Tank", "Relic Assault Tank"]),
        ("Trailers", "Must be towed", ["Trailer"]),
        ("Trains", "Run on railway tracks", ["Locomotive", "Container Car", "Flatbed Car", "Infantry Car", "First Aid Car", "Caboose", "Long-Range Artillery Car", "Combat Car"]),
        ("Small trains", "Run on small gauge tracks", ["Small Train Locomotive", "Small Container Car", "Small Flatbed Car", "Small Liquid Container Car", "Small Box Car"])],
    "guns": [
        ("Push guns", "Pushed by hand or towed", None),
        ("Fixed artillery", "Built in place", ["Player Manned Defense"])],
    "planes": [
        ("Scouts", "Light two-seaters", ["Scout Aircraft", "Amphibious Scout Aircraft"]),
        ("Fighters and attack planes", "Air combat and strikes on armour", ["Fighter Aircraft", "Amphibious Fighter Aircraft", "Rocket-Armed Aircraft"]),
        ("Bombers", "Strikes on ships and fortifications", ["Dive Bomber Aircraft", "Torpedo Bomber Aircraft", "Heavy Bomber Aircraft"]),
        ("Transports", "Carrying passengers", ["Transport Aircraft"])],
    "ships": [
        ("Landing craft", "Getting troops ashore", ["Landing APC", "Landing Ship"]),
        ("Boats", "Coastal and river combat", ["Light Boat", "Gunboat", "Siege Boat", "Gunship"]),
        ("Submarines", "Attacks from below the surface", ["Light Submarine", "Submarine"]),
        ("Large warships", "Built in a Dry Dock", ["Light Frigate", "Destroyer", "Aircraft Carrier", "Battleship"]),
        ("Small transports and support", "Moving people and cargo", ["Motorboat", "Barge", "Light Freighter", "Freighter", "Mine Boat"]),
        ("Large support ships", "Built in a Dry Dock", ["Storage Ship", "Resource Ship", "Base Ship", "Liquid Transport Ship"])],
}
GUIDE_CSS = """
.tank{margin-bottom:10pt}.top .txt{padding:8pt 12pt}
.top .pic{width:2.5in;min-height:0;background:#989386}.top .pic:not(.icon) img{position:static;height:auto}.water .top .pic{background:#688082}
.kind{font-size:9pt;color:var(--mute)}
.grid div{padding:6pt 7pt}
"""


def num(s):
    try:
        f = float(s)
    except (TypeError, ValueError):
        return None
    return int(f) if f == int(f) else f


def fmt(s, unit=""):
    n = num(s)
    return (f"{n:,}{unit}" if n is not None else esc(s) + unit) if s not in ("", None) else ""


def duration(sec):
    sec = int(float(sec))
    return f"{sec // 3600} h" if sec >= 3600 and sec % 3600 == 0 else f"{sec // 60} min"


NA = '<span class="na">Not listed</span>'


def stats(t):
    hp = fmt(t["vehicle_hp"])
    if t["disable"]:
        hp += f'<small>disabled below {round(float(t["vehicle_hp"]) * float(t["disable"]) / 100):,}</small>'
    armour = fmt(t["armour_hp"]) or NA
    if t["armour_hp"] and t["max_pen_chance"]:
        armour += f'<small>{t["min_pen_chance"]}–{t["max_pen_chance"]}% penetration chance</small>'
    crew = fmt(t["crew"])
    if num(t["passengers"]):
        crew += f'<small>+ {t["passengers"]} passengers</small>'
    speed = fmt(t["speed"], " m/s")
    extra = [fmt(t["offspeed"], " m/s off-road")] if t["offspeed"] else []
    if t["boostspeed"]:
        extra.append(fmt(t["boostspeed"], " m/s boost"))
    if extra:
        speed += f"<small>{'<br>'.join(extra)}</small>"
    fuel = fmt(t["fuelcap"], " L")
    fuel += f'<small>{esc(t["fueltype"] or "Diesel or Petrol")}<br>{fmt(t["fuelrate"])} L/min · {float(t["fuelcap"]) / float(t["fuelrate"]):.0f} min</small>'
    return [("Health", hp), ("Armour", armour), ("Crew", crew), ("Speed (road)", speed), ("Fuel", fuel)]


def cost(t):
    if not t["prod"]:
        return '<span class="na">Cannot be produced in the current game</span>' if not t["available"] else NA
    p = sorted(t["prod"], key=lambda p: num(p["RecipeRank"]) or 1)[0]
    parts = [f'1 × {esc(p["InputVehicle"])}'] if p["InputVehicle"] else []
    parts += [f'{fmt(p[f"InputItem{i}Amount"])} × {esc(p[f"InputItem{i}"])}' for i in range(1, 7) if p[f"InputItem{i}"]]
    where = [esc(p["Source"])]
    if num(p["InputPower"]):
        where.append(f'{p["InputPower"]} MW')
    if num(p["ProductionTime"]):
        where.append(duration(p["ProductionTime"]))
    return "<ul>" + "".join(f"<li>{x}</li>" for x in parts) + f'</ul><small>{" · ".join(where)}</small>'


def arm_table(t):
    if not t["arms"]:
        return f'<p class="armtext"><b>Armament</b> {esc(t.get("equipped", "")) or NA}. <span class="na">No detailed weapon stats are listed.</span></p>'
    return guide_arms(t)


def picture(t, size=""):
    return f'<div class="pic" style="{size}"><img src="{t["_src"]}" alt=""></div>'


def head_txt(t):
    tag = '<div><span class="tag">Not in the current game</span></div>' if not t["available"] else ""
    shown = unquote(t["url"]).replace("https://", "")
    return f'<h3><a href="{esc(t["url"])}">{esc(t["page"])}</a></h3>', f'<div class="link"><a href="{esc(t["url"])}">{esc(shown)}</a></div>{tag}'


def roster_units(tanks):
    """Rows of two or three. Card widths follow each photo's shape, so little or nothing is cropped."""
    n, sizes = len(tanks), []
    while n:
        k = 2 if n in (2, 4) else min(3, n)
        sizes.append(k)
        n -= k
    units, i = [], 0
    for k in sizes:
        row, i = tanks[i:i + k], i + k
        room = 7.3 - (k - 1) * 12 / 72
        height = min({1: 1.95, 2: 2.45, 3: 2.3}[k], room / sum(t["_ar"] for t in row))
        cards = ""
        for t in row:
            width = room * t["_ar"] / sum(x["_ar"] for x in row)
            size = f"height:{height:.3f}in" + (f";width:{height * t['_ar']:.3f}in" if k == 1 else "")
            style = "" if k == 1 else f' style="width:{width:.3f}in"'
            cards += (f'<div class="card{" wide" if k == 1 else ""}"{style}>{picture(t, size)}'
                      f'<div class="txt">{"".join(head_txt(t))}</div></div>')
        units.append(f'<div class="row">{cards}</div>')
    return units


def stat_unit(t):
    title, link = head_txt(t)
    width = f"width:{min(3.4, max(2.7, 2.2 * t['_ar'])):.2f}in"
    aka = t["aka"]
    aka = f'<div class="aka">Also called {esc(", ".join(aka))}</div>' if aka else ""
    role = esc(t["role"])
    grid = "".join(f'<div><b>{k}</b><span class="v">{v}</span></div>' for k, v in stats(t))
    return (f'<div class="tank"><div class="top">{picture(t, width)}<div class="txt">{title}{aka}'
            f'<div class="role"><b>Role</b>{role}</div><div class="cost"><b>Production cost</b>{cost(t)}</div>'
            f'{link}</div></div><div class="grid">{grid}</div>{arm_table(t)}</div>')


def glance(tanks):
    rows = "".join(
        f'<tr><td><a href="{esc(t["url"])}">{esc(t["page"])}</a></td><td>{t["type"]}</td><td class="n">{fmt(t["vehicle_hp"])}</td>'
        f'<td class="n">{fmt(t["armour_hp"]) or "–"}</td><td class="n">{t["crew"]}</td><td class="n">{fmt(t["speed"])}</td>'
        f'<td>{esc(", ".join(a["ArmamentName"] for a in t["arms"]) or t["equipped"])}</td></tr>' for t in tanks)
    return ('<section class="glancewrap"><h2>All tanks compared</h2><table class="glance"><thead><tr><th>Tank</th><th>Class</th>'
            '<th class="n">Health</th><th class="n">Armour</th><th class="n">Crew</th><th class="n">Road m/s</th><th>Armament</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></section>')


def page_html(fac, tanks, full, fetched):
    faction = FACTIONS[fac][1]
    body = ""
    for c in CLASSES + sorted({t["type"] for t in tanks} - set(CLASSES)):
        group = [t for t in tanks if t["type"] == c]
        if not group:
            continue
        units = [stat_unit(t) for t in group] if full else roster_units(group)
        h = f'<h2>{c}s<span>{CLASS_NOTE.get(c, "")}</span></h2>'
        body += f'<section><div class="unit">{h}{units[0]}</div>{"".join(units[1:])}</section>'
    title = f'{faction} Tanks: ' + ("Full Stats" if full else "Visual Roster")
    n = len({t["type"] for t in tanks})
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Foxhole {title}</title>
<style>:root{{{THEMES[fac]}}}{CSS}</style></head><body>
<header><h1>{title}</h1><p>Foxhole · {len(tanks)} tanks in {n} classes · {fetched}</p></header>
{body}{glance(tanks) if full else ""}
<p class="src">Stats: {"the installed game’s files, and the Official Foxhole Wiki for what they do not say" if full else "Official Foxhole Wiki"}, <a href="{WIKI}">foxhole.wiki.gg</a>, CC BY-NC-SA 4.0. Pictures are rendered from the game’s own models, except tanks no longer in the game, which use wiki photos. Foxhole is made by Siege Camp. Unofficial fan document.
Tanks marked “Not in the current game” still have a wiki page but cannot be built; their stats are from the last version that had them.</p>
</body></html>"""


def seconds(s):
    s = int(float(s))
    return f"{s} s" if s < 60 or s % 60 and s < 600 else f"{s // 3600} h" + (f" {s % 3600 // 60} min" if s % 3600 else "") if s >= 3600 else f"{round(s / 60)} min"


def guide_stats(t, kind):
    g = lambda k: t.get(k, "")
    small = lambda rows: "".join(f"<small>{r}</small>" for r in rows if r)
    out, hp = [], g("vehicle_hp") or g("structure_hp")
    cut = f"disabled below {round(float(hp) * float(g('disable')) / 100):,}" if g("disable") else ""
    out.append(("Health", fmt(hp) + small([cut])))
    if g("armour_hp"):
        lo, hi = g("min_pen_chance"), g("max_pen_chance")
        pen = f"{lo}–{hi}% penetration chance" if lo and hi else f"{lo or hi}% penetration chance" if lo or hi else ""
        out.append(("Armour", fmt(g("armour_hp")) + small([pen])))
    if num(g("crew")):
        n = num(g("passengers"))
        out.append(("Crew", fmt(g("crew")) + small([n and f"+ {n} passenger{'s' if n > 1 else ''}"])))
    water = [fmt(g("waterspeed_Sub"), " m/s submerged") if g("waterspeed_Sub") else ""]
    if g("airspeed"):
        out.append(("Air speed", fmt(g("airspeed"), " m/s")))
    elif g("speed"):
        label = "Push speed" if kind == "guns" else "Speed (road)" if g("offspeed") else "Speed"
        out.append((label, fmt(g("speed"), " m/s") + small([fmt(g("offspeed"), " m/s off-road") if g("offspeed") else "",
                    fmt(g("boostspeed"), " m/s boost") if g("boostspeed") else "", fmt(g("waterspeed"), " m/s in water") if g("waterspeed") else ""])))
    elif g("waterspeed"):
        out.append(("Speed", fmt(g("waterspeed"), " m/s") + small(water)))
    if g("fuelcap"):
        rate = g("fuelrate") or g("fuelrate_water")
        fuel = g("fueltype") or ("Diesel or Petrol" if g("mobility") in ("Truck", "Moto", "APC", "CV", "Ship", "Motorboat", "TrackedHeavyTruck") else "")
        use = f"{fmt(rate)} L/min · {float(g('fuelcap')) / float(rate):.0f} min" if rate else ""
        out.append(("Fuel", fmt(g("fuelcap"), " L") + small([esc(fuel), use])))
    if num(g("slots")):
        out.append(("Inventory", f'{g("slots")} slot{"s" if num(g("slots")) > 1 else ""}' + small([g("towing_power") and f'tows up to {g("towing_power")}'])))
    if g("towed_weight"):
        out.append(("Towing weight", esc(g("towed_weight"))))
    return out


def guide_cost(t):
    if not t["prod"]:
        return "Cannot be built. It spawns in the world." if t["type"] == "Bicycle" else NA
    p = t["prod"][0]
    parts = [f'1 × {esc(p["InputVehicle"])}'] if p.get("InputVehicle") else []
    pairs = [(p.get(f"InputItem{i}"), p.get(f"InputItem{i}Amount")) for i in range(1, 7)] + [(p.get(f"ExtraPart{i}"), p.get(f"ExtraPart{i}Amount")) for i in (1, 2)]
    parts += [f"{fmt(n)} × {esc(x)}" for x, n in pairs if x]
    where = [" or ".join(dict.fromkeys(esc(q["Source"]) for q in t["prod"]))]
    if num(p.get("InputPower")):
        where.append(f'{p["InputPower"]} MW')
    if num(p.get("ProductionTime")):
        where.append(seconds(p["ProductionTime"]))
    return "<ul>" + "".join(f"<li>{x}</li>" for x in parts) + f'</ul><small>{" · ".join(where)}</small>'


def guide_arms(t):
    rows = ""
    for a in t["arms"]:
        g = lambda k: a.get(k, "")
        ammo = " / ".join(esc(g(f"AmmoName{i}").replace("⧸", "/")) for i in range(1, 6) if g(f"AmmoName{i}")) or "–"
        rng = fmt(g("RangeMax").replace("-", "–"), " m") if g("RangeMax") else "–"
        if g("RangeEffective") and g("RangeEffective") != g("RangeMax"):
            rng += f'<small>effective to {g("RangeEffective")} m</small>'
        if g("RangeSecondary"):
            rng += f'<small>{esc(g("SecondaryMode") or "Second mode")}: {esc(g("RangeSecondary").rstrip("m").replace("-", "–"))} m</small>'
        rows += (f'<tr><td>{esc(g("ArmamentName"))}</td><td>{ammo}</td><td>{rng}</td><td>{fmt(g("FireRate"), "/min") or "–"}</td>'
                 f'<td>{fmt(g("MagazineSize")) or "–"}</td><td>{fmt(g("ReloadTime"), " s") or "–"}</td></tr>')
    return ('<table class="arms"><thead><tr><th>Armament</th><th>Ammo</th><th>Range</th><th>Rate of fire</th>'
            f'<th>Magazine</th><th>Reload</th></tr></thead><tbody>{rows}</tbody></table>') if rows else ""


def guide_unit(t, kind):
    shown = unquote(t["url"]).replace("https://", "")
    aka = f' · also called {esc(", ".join(t["aka"]))}' if t["aka"] else ""
    kindname = "Fixed artillery" if t["type"] == "Player Manned Defense" else t["type"]
    grid = "".join(f'<div><b>{k}</b><span class="v">{v}</span></div>' for k, v in guide_stats(t, kind))
    wet = " water" if kind == "ships" and t["type"] != "Landing APC" else ""
    return (f'<div class="tank{wet}"><div class="top"><div class="pic"><img src="{t["_src"]}" alt=""></div><div class="txt">'
            f'<h3><a href="{esc(t["url"])}">{esc(t["page"])}</a></h3><div class="kind">{esc(kindname)}{aka}</div>'
            f'<div class="role"><b>Role</b>{esc(t["role"])}</div><div class="cost"><b>Production cost</b>{guide_cost(t)}</div>'
            f'<div class="link"><a href="{esc(t["url"])}">{esc(shown)}</a></div></div></div><div class="grid">{grid}</div>{guide_arms(t)}</div>')


def guide_glance(items, kind):
    armour = any(t.get("armour_hp") for t in items)
    speed = lambda t: t.get("airspeed") or t.get("speed") or t.get("waterspeed") or ""
    rows = "".join(
        f'<tr><td><a href="{esc(t["url"])}">{esc(t["page"])}</a></td><td>{esc("Fixed artillery" if t["type"] == "Player Manned Defense" else t["type"])}</td>'
        f'<td class="n">{fmt(t.get("vehicle_hp") or t.get("structure_hp"))}</td>' + (f'<td class="n">{fmt(t.get("armour_hp", "")) or "–"}</td>' if armour else "")
        + f'<td class="n">{t["crew"] if num(t.get("crew")) else "–"}</td><td class="n">{fmt(speed(t)) or "–"}</td>'
        f'<td>{esc(", ".join(a["ArmamentName"] for a in t["arms"])) or "–"}</td></tr>' for t in items)
    return (f'<section class="glancewrap"><h2>All {kind} compared</h2><table class="glance"><thead><tr><th>Name</th><th>Type</th><th class="n">Health</th>'
            + ('<th class="n">Armour</th>' if armour else "") + f'<th class="n">Crew</th><th class="n">Speed m/s</th><th>Armament</th></tr></thead><tbody>{rows}</tbody></table></section>')


OTHER = ("Other", "Everything else", ())


def guide_html(fac, kind, items, fetched):
    body, order = "", []
    placed = {x for _, _, types in GROUPS[kind] if types for x in types}
    for head, note, types in GROUPS[kind] + ([OTHER] if all(g[2] for g in GROUPS[kind]) else []):
        group = [t for t in items if (t["type"] in types if types else t["type"] not in placed)]
        if types:
            group.sort(key=lambda t: types.index(t["type"]))
        if not group:
            continue
        order += group
        units = [guide_unit(t, kind) for t in group]
        body += f'<section><div class="unit"><h2>{head}<span>{note}</span></h2>{units[0]}</div>{"".join(units[1:])}</section>'
    assert len(order) == len(items), [t["page"] for t in items if t not in order]
    title = f"{FACTIONS[fac][1]} {kind.capitalize()}: Full Stats"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Foxhole {title}</title>
<style>:root{{{THEMES[fac]}}}{CSS}{GUIDE_CSS}</style></head><body>
<header><h1>{title}</h1><p>Foxhole · {len(items)} {kind}{" used by both factions" if fac == "Both" else ""} · {fetched}</p></header>
{body}{guide_glance(order, kind)}
<p class="src">Stats: the installed game’s files, and the Official Foxhole Wiki for what they do not say, <a href="{WIKI}">foxhole.wiki.gg</a>, CC BY-NC-SA 4.0. Pictures are rendered from the game’s own models. A dash means that no value is known. Foxhole is made by Siege Camp. Unofficial fan document.</p>
</body></html>"""


class Row(dict):
    """Stats. Anything that is not listed reads as an empty string."""
    def __missing__(self, key):
        return ""


def join(item, stats):
    """Roster entry plus stats."""
    d = stats["items"].get(item["name"], {"url": WIKI, "available": True, "arms": [], "prod": []})
    return Row({**d, "page": item["name"], "type": item["type"], "faction": item["faction"], "aka": item["aka"], "role": item["role"], "item": item,
                "arms": [Row(a) for a in d["arms"]], "prod": [Row(p) for p in d["prod"]]})


def source(stats, kind):
    """The line under a guide's title."""
    return f"stats from the game files ({stats['read']}) and the wiki ({stats['fetched'][kind]})" if stats.get("read") else f"wiki data from {stats['fetched'][kind]}"


def guides(roster, stats):
    """Every guide as (folder, file name, HTML)."""
    tanks = [join(i, stats) for i in roster if i["kind"] == "tanks"]
    for t in tanks:
        t["_src"], shape = board_picture(t["item"])
        t["_ar"] = min(1.6, max(1.0, shape))
    for fac in ("War", "Col"):
        mine = [t for t in tanks if t["faction"] == fac]
        mine.sort(key=lambda t: (CLASSES.index(t["type"]) if t["type"] in CLASSES else 99, not t["available"]))
        for full, name in ((False, "tanks-visual-roster"), (True, "tanks-full-stats")):
            yield "tank-guides", f"{FACTIONS[fac][0]}-{name}", page_html(fac, mine, full, source(stats if full else {"fetched": stats["fetched"]}, "tanks"))      # the visual roster has no stats
    for kind in GROUPS:
        items = [join(i, stats) for i in roster if i["kind"] == kind]
        for t in items:
            t["_src"] = guide_picture(t["item"])
        for fac, (slug, _) in FACTIONS.items():
            mine = [t for t in items if t["faction"] == fac]
            if mine:
                yield "stats-guides", f"{slug}-{kind}-full-stats", guide_html(fac, kind, mine, source(stats, kind))
