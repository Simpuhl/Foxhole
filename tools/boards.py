"""The five one-page spotting boards (1920 x 1080)."""
import html

from common import FACTIONS
from pictures import board_picture

esc = lambda s: html.escape(str(s))
BOARD_CSS = """
@page{size:1920px 1080px;margin:0}
*{box-sizing:border-box;margin:0;padding:0}
body{width:1920px;height:1080px;overflow:hidden;background:#101317;color:#fff;font-family:Arial,"Liberation Sans",sans-serif;display:flex;-webkit-print-color-adjust:exact}
.side{width:960px;height:1080px;padding:8px 12px 10px;display:flex;flex-direction:column}
.War{background:#16263a}.Col{background:#2a3318}
h1{font-size:26px;line-height:34px;text-align:center;margin-bottom:4px}
.g{flex:1;display:grid;grid-template-columns:repeat(5,1fr);grid-template-rows:repeat(var(--r),1fr);gap:8px;min-height:0}
.t{display:flex;flex-direction:column;min-height:0;min-width:0;background:#0b0e12}
.p{flex:1;min-height:0;overflow:hidden;display:flex;align-items:center;justify-content:center}
.p img{width:100%;height:100%;object-fit:cover;object-position:50% 20%}
.p.whole img{object-fit:contain}
.big{grid-column:span 2}
.p.icon img{object-fit:contain;padding:8px}
.t b{font-size:22px;line-height:25px;padding-top:3px;text-align:center;white-space:nowrap}
.t em{font-style:normal;font-weight:700;font-size:16px;line-height:18px;height:18px;text-align:center;white-space:nowrap;color:#ffc53d}
.t i{font-style:normal;font-size:12px;line-height:14px;padding-bottom:4px;height:18px;text-align:center;white-space:nowrap;color:#c9d2dc}
"""
TANK_CSS = """
h1{position:relative}h1 small{position:absolute;right:2px;top:2px;font-size:14px;font-weight:400;color:#c9d2dc}
"""
CRAFT_CSS = """
.wrap{width:1920px;height:1080px;display:flex;flex-direction:column}
.sides{flex:1;min-height:0;display:flex}
.sides .side{height:auto}
.planes .g{grid-template-columns:repeat(3,1fr)}
.planes .t b{font-size:26px;line-height:30px}.planes .t em{font-size:18px;line-height:20px;height:20px}.planes .t i{font-size:14px;line-height:17px;height:20px}
.both{background:#33383f;height:262px;padding:4px 12px 10px;display:flex;flex-direction:column}
.both .g{grid-template-columns:repeat(var(--c),1fr)}
.ships h1{font-size:24px;line-height:28px;margin-bottom:3px}
.t u{text-decoration:none;font-size:13px;line-height:15px;height:15px;text-align:center;color:#fff}
"""
GUN_CSS = """
.guns .side{height:1080px;padding-bottom:8px}
.guns .g{grid-template-columns:repeat(3,1fr);flex:3}
.guns .a{grid-template-columns:repeat(var(--c),1fr);grid-template-rows:1fr;flex:1.02}
.guns h2{font-size:17px;line-height:22px;margin:5px 0 3px;color:#fff}
.guns h1{margin-bottom:0}
.guns .t b{font-size:23px;line-height:26px}
.guns .t u{font-size:14px;line-height:16px;height:16px}
"""
VEH_CSS = """
.veh .wrap{width:1920px;height:1080px;display:flex;flex-direction:column}
.veh .sides{height:742px;display:flex}.veh .side{height:742px;padding:4px 10px 6px}
.veh .side .g{grid-template-columns:repeat(6,1fr)}
.veh .both{height:338px;padding:2px 10px 8px}.veh .both .g{grid-template-columns:repeat(var(--c),1fr);--r:2}
.veh h1{font-size:20px;line-height:24px;margin-bottom:2px}.veh .g{gap:5px}
.veh .t b{font-size:15px;line-height:17px;padding-top:1px}.veh .t u{font-size:11.5px;line-height:14px;height:15px;white-space:nowrap}
.veh .t u em{display:inline;font-size:12px;line-height:14px;height:auto}
"""


def page(title, css, body, attrs=""):
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Foxhole {title} spotting board</title>'
            f'<style>{css}</style></head><body{attrs}>{body}</body></html>')


def rows(n, cols, least=1):
    return max(least, -(-n // cols))


def pick(items, faction):
    return [t for t in items if t["faction"] == faction]


def tank_board(items):
    sides = ""
    for fac in ("War", "Col"):
        mine, tiles = [t for t in pick(items, fac) if not t.get("removed")], ""
        for t in mine:
            aka = " / ".join(t["aka"])
            if len(aka) > 20:                               # too long for a tile: first nickname only
                aka = t["aka"][0]
            src = board_picture(t, wide=bool(t.get("wide")), to_scale=True)[0]
            tiles += (f'<div class="t{" big" if t.get("wide") else ""}"><div class="p photo"><img src="{src}" alt=""></div><b>{esc(t["short"])}</b><em>{esc(aka)}</em>'
                      f'<i>{esc(t["name"]) if t["name"] != t["short"] else ""}</i></div>')
        cells = len(mine) + sum(bool(t.get("wide")) for t in mine)
        sides += f'<div class="side {fac}"><h1>{FACTIONS[fac][1]}<small>All tanks are shown at the same scale</small></h1><div class="g" style="--r:{rows(cells, 5)}">{tiles}</div></div>'
    return page("tank", BOARD_CSS + TANK_CSS, sides)


def craft_board(kind, items):
    def tiles(group):
        out = ""
        for t in group:
            cls, full = t["type"].replace(" Aircraft", ""), t["name"] if t["name"] != t["short"] else ""
            small = f"<i>{esc(cls)} · {esc(full)}</i>" if kind == "planes" else f"<u>{esc(cls)}</u><i>{esc(full)}</i>"
            out += (f'<div class="t{" big" if t.get("big_tile") else ""}"><div class="p photo"><img src="{board_picture(t)[0]}" alt=""></div><b>{esc(t["short"])}</b>'
                    f'<em>{esc(" / ".join(t["aka"]))}</em>{small}</div>')
        return out

    cols, sides = (3 if kind == "planes" else 5), ""
    for fac in ("War", "Col"):
        mine = pick(items, fac)
        cells = len(mine) + sum(bool(t.get("big_tile")) for t in mine)
        sides += (f'<div class="side {fac}"><h1>{FACTIONS[fac][1]}</h1><div class="g" style="--r:{rows(cells, cols)}">{tiles(mine)}</div></div>')
    both = pick(items, "Both")
    strip = (f'<div class="both"><h1>Used by both factions</h1><div class="g" style="--r:1;--c:{max(9, len(both))}">{tiles(both)}</div></div>' if both else "")
    return page(kind, BOARD_CSS + CRAFT_CSS, f'<div class="wrap {kind}"><div class="sides">{sides}</div>{strip}</div>')


def gun_board(items):
    def tile(t):
        return (f'<div class="t"><div class="p photo"><img src="{board_picture(t)[0]}" alt=""></div><b>{esc(t["short"])}</b><em>{esc(" / ".join(t["aka"]))}</em>'
                f'<u>{esc(t["label"])}</u><i>{esc(t["name"])}</i></div>')

    sides = ""
    for fac in ("War", "Col"):
        push, arty = ([t for t in pick(items, fac) if bool(t.get("artillery")) == a] for a in (False, True))
        sides += (f'<div class="side {fac}"><h1>{FACTIONS[fac][1]}</h1><h2>Push guns</h2><div class="g" style="--r:{rows(len(push), 3, 3)}">{"".join(map(tile, push))}</div>'
                  f'<h2>Artillery: 120mm and 150mm</h2><div class="g a" style="--c:{max(2, len(arty))}">{"".join(map(tile, arty))}</div></div>')
    return page("gun", BOARD_CSS + CRAFT_CSS + GUN_CSS, sides, ' class="guns"')


def vehicle_board(items):
    tiles = {f: "" for f in FACTIONS}
    for t in items:
        nick = f'<em>{esc(" / ".join(t["aka"]))}</em> · ' if t["aka"] else ""
        tiles[t["faction"]] += f'<div class="t"><div class="p photo"><img src="{board_picture(t)[0]}" alt=""></div><b>{esc(t["short"])}</b><u>{nick}{esc(t["label"])}</u></div>'
    most = max(len(pick(items, f)) for f in ("War", "Col"))
    sides = "".join(f'<div class="side {f}"><h1>{FACTIONS[f][1]}</h1><div class="g" style="--r:{rows(most, 6, 5)}">{tiles[f]}</div></div>' for f in ("War", "Col"))
    both = len(pick(items, "Both"))
    return page("vehicle", BOARD_CSS + CRAFT_CSS + VEH_CSS,
                f'<div class="wrap"><div class="sides">{sides}</div><div class="both"><h1>Neutral: used by both factions</h1>'
                f'<div class="g" style="--c:{max(13, -(-both // 2))}">{tiles["Both"]}</div></div></div>', ' class="veh"')


BOARDS = {"tank": lambda r: tank_board([t for t in r if t["kind"] == "tanks"]), "vehicle": lambda r: vehicle_board([t for t in r if t["kind"] == "vehicles"]),
          "gun": lambda r: gun_board([t for t in r if t["kind"] == "guns"]), "plane": lambda r: craft_board("planes", [t for t in r if t["kind"] == "planes"]),
          "ship": lambda r: craft_board("ships", [t for t in r if t["kind"] == "ships"])}
