"""Checks before publishing: every picture, PDF and link is there, and nothing from the game itself is about to be committed."""
import re
import subprocess
import sys
from urllib.parse import unquote

from common import DATA, KINDS, RENDERS, ROOT, load_json, load_roster, picture_path

# Links in the live Reddit post and on the wiki point here. Never move or rename these.
PUBLIC = ["boards/all-spotting-boards.pdf", "boards", "renders", "stats-guides/all-full-stats-guides.pdf",
          *[f"renders/{k}" for k in KINDS], *[f"boards/{k[:-1]}-spotting-board.{e}" for k in KINDS for e in ("pdf", "png")]]
BANNED = re.compile(r"\.(uasset|uexp|ubulk|umap|pak|psk|psa|zip|tar|tgz)$", re.I)


def check():
    bad, review, roster, stats = [], [], load_roster(), load_json(DATA / "stats.json")["items"]
    for key in ("slug", "name"):
        seen = [i[key] for i in roster]
        bad += [f"data/roster.json has two items with the {key} {s}" for s in set(seen) if seen.count(s) > 1]
    wanted = {k: set() for k in KINDS}
    for i in roster:
        if i.get("removed"):
            continue
        wanted[i["kind"]].add(picture_path(i).name)
        if not picture_path(i).exists():
            bad.append(f"{i['name']} has no picture: run python miner/mine.py render")
        if i["name"] not in stats:
            bad.append(f"{i['name']} has no stats: run python tools/fetch_wiki.py")
        if i.get("check"):
            review.append(f"{i['name']} is new. Look at its picture, write its role and short name, then delete its \"check\" line in data/roster.json")
        elif not i.get("role"):
            review.append(f"{i['name']} has no role text")
    for k, names in wanted.items():
        for f in (RENDERS / k).glob("*.png"):
            if f.name not in names:
                review.append(f"renders/{k}/{f.name} belongs to nothing in the roster (renamed or removed?)")
    bad += [f"{p} is missing, and public links point to it" for p in PUBLIC if not (ROOT / p).exists()]
    game = load_json(DATA / "game-stats.json", {"pak": None, "items": {}})
    if game["pak"] != load_json(DATA / "manifest.json")["pak"]:
        bad.append("data/game-stats.json is from another build of the game than the pictures: run python miner/stats.py")
    bad += [f"{i['name']} has no stats from the game: run python miner/stats.py" for i in roster if i.get("code") and not i.get("removed") and i["name"] not in game["items"]]
    for page in [ROOT / "README.md", *(RENDERS / k / "README.md" for k in KINDS), *(ROOT / "docs").glob("*.md")]:
        text = page.read_text(encoding="utf-8")
        for link in re.findall(r"\]\(([^)\s]+)\)|(?:href|src)=\"([^\"]+)\"", text):
            link = (link[0] or link[1]).split("#")[0]
            if link and "://" not in link and not (page.parent / unquote(link)).exists():
                bad.append(f"{page.relative_to(ROOT).as_posix()} has a broken link: {link}")
    files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT, capture_output=True).stdout.decode("utf-8").split("\0")
    bad += [f"{f} must not be committed (raw game file or archive)" for f in files if BANNED.search(f)]
    bad += [f"{f} is too big for GitHub" for f in files if f and (ROOT / f).is_file() and (ROOT / f).stat().st_size > 95e6]
    return bad, review


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    problems, todo = check()
    print("\n".join([f"PROBLEM  {p}" for p in problems] + [f"REVIEW   {t}" for t in todo]) or "All checks passed.")
    sys.exit(1 if problems else 2 if todo else 0)
