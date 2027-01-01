"""The gallery page in each renders folder, the small preview pictures, and the numbers inside README.md."""
import html
import re
from datetime import date
from urllib.parse import quote

from PIL import Image

from common import KINDS, ROOT, file_name, picture_path

HEADINGS = {"War": "Warden", "Col": "Colonial", "Both": "Neutral (both factions)"}


def write(path, text):
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8", newline="\n")


def gallery(kind, items):
    md = [f"# {KINDS[kind]}", "", "Click a picture for the full-size PNG with a transparent background.", ""]
    if kind == "ships":
        md += ["Ships are cut off at the waterline, as you see them in game.", ""]
    previews = ROOT / "previews" / kind
    previews.mkdir(parents=True, exist_ok=True)
    wanted = set()
    for faction, heading in HEADINGS.items():
        mine = [i for i in items if i["faction"] == faction]
        if not mine:
            continue
        md += [f"## {heading} ({len(mine)})", "", "<table>"]
        for a in range(0, len(mine), 4):
            md.append("<tr>")
            for i in mine[a:a + 4]:
                png = picture_path(i)
                small = previews / f"{png.stem}.webp"
                wanted.add(small.name)
                if not small.exists() or small.stat().st_mtime < png.stat().st_mtime:
                    im = Image.open(png).convert("RGBA")
                    im.thumbnail((360, 300), Image.LANCZOS)
                    im.save(small, quality=82)
                md.append(f'<td align="center"><a href="{quote(png.name)}"><img src="../../previews/{kind}/{quote(small.name)}" width="200" '
                          f'alt="{html.escape(i["name"])}"></a><br>{html.escape(i["name"])}</td>')
            md.append("</tr>")
        md += ["</table>", ""]
    md.append("[Back to the main page](../../README.md)")
    write(ROOT / "renders" / kind / "README.md", "\n".join(md) + "\n")
    for old in previews.glob("*.webp"):
        if old.name not in wanted:
            old.unlink()


def size(path):
    return f"{(ROOT / path).stat().st_size / 1e6:.0f} MB"


def day(iso):
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def block(text, name, new):
    """Replace what is between <!-- name --> and <!-- /name --> in README.md."""
    out, n = re.subn(rf"(<!-- {name} -->).*?(<!-- /{name} -->)", lambda m: m[1] + new + m[2], text, flags=re.S)
    if n != 1:
        raise SystemExit(f"README.md needs exactly one <!-- {name} --> ... <!-- /{name} --> pair")
    return out


def write_pages(roster, stats):
    here = {k: [i for i in roster if i["kind"] == k and not i.get("removed")] for k in KINDS}
    for kind, items in here.items():
        gallery(kind, items)
    rows = "\n".join(f"| {title} | {len(here[k])} | [PDF](boards/{k[:-1]}-spotting-board.pdf) ({size(f'boards/{k[:-1]}-spotting-board.pdf')}) | "
                     f"[PNG](boards/{k[:-1]}-spotting-board.png) | [Gallery](renders/{k}/README.md) |" for k, title in KINDS.items())
    days = {}
    for k, d in stats["fetched"].items():
        days.setdefault(d, []).append(k)
    if len(days) == 1:
        when = f"The wiki was read on {day(next(iter(days)))}"
    else:
        when = "The wiki was read on " + " and ".join(f"{day(d)} ({', '.join(k)})" for d, k in sorted(days.items()))
    if stats.get("read"):
        when = f"The game files were read on {day(stats['read'])}. " + when
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    text = block(text, "boards", "\n\n| Board | Items | PDF | Image | Individual renders |\n|---|---|---|---|---|\n" + rows + "\n\n")
    text = block(text, "boards-size", size("boards/all-spotting-boards.pdf"))
    text = block(text, "guides-size", size("stats-guides/all-full-stats-guides.pdf"))
    text = block(text, "count", str(sum(map(len, here.values()))))
    text = block(text, "stats-date", when)
    write(readme, text)
