"""The whole update in one go: find what changed in the game, render it, read its stats, refresh the wiki stats, rebuild the files, check them.
On Windows use run.ps1, which installs what is missing and then calls this."""
import argparse
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from common import CACHE, DATA, load_json

PUBLISH = ["README.md", "boards", "renders", "previews", "stats-guides", "tank-guides", "data", "docs"]


def run(*command, ok=(0,)):
    print(f"\n==> {' '.join(command)}", flush=True)
    code = subprocess.run([sys.executable, *command] if command[0].endswith(".py") else command, cwd=ROOT).returncode
    if code not in ok:
        raise SystemExit(f"{command[0]} stopped with code {code}. Nothing was published.")
    return code


def write_report(mine, wiki, build, stats):
    """docs/updates/<date>-<pak>.md: what this update changed, in words that can go in a post."""
    if not (mine["pictures"] or mine["gone"] or mine["renamed"] or wiki["changes"] or stats["changes"]):
        return None
    out = ROOT / "docs" / "updates" / f"{date.today().isoformat()}-{mine['pak']}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    part = lambda title, rows: [f"## {title} ({len(rows)})", "", *[f"- {r}" for r in rows], ""] if rows else []
    build_id = f"Steam build {mine['steam_build']}, " if mine.get("steam_build") else ""
    lines = [f"# Update {date.today().isoformat()}", "", f"{build_id}pak {mine['pak']} (before: {mine.get('previous') or 'first run'})", "",
             *part("New in the game", mine["new"]), *part("New or changed pictures", mine["pictures"]), *part("No longer in the game files", mine["gone"]),
             *part("Renamed", mine["renamed"]), *part("Changed stats in the game", stats["changes"]), *part("Changed stats on the wiki", wiki["changes"]), *part("To look at", mine["problems"] + wiki["notes"] + build["warnings"])]
    out.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8", newline="\n")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", help="Foxhole's folder, if it is not in the usual place")
    ap.add_argument("--only", nargs="+", metavar="NAME", help="render just these again")
    ap.add_argument("--all", action="store_true", help="render everything again")
    ap.add_argument("--skip-wiki", action="store_true", help="keep the saved stats")
    ap.add_argument("--push", action="store_true", help="commit and push when every check passes")
    a = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    for old in ("mine-report.json", "stats-report.json", "wiki-report.json", "build-report.json"):
        (CACHE / old).unlink(missing_ok=True)
    game = ["--game", a.game] if a.game else []
    run("miner/mine.py", "render", *game, *(["--only", *a.only] if a.only else []), *(["--all"] if a.all else []))
    run("miner/stats.py", *game)
    if not a.skip_wiki and run("tools/fetch_wiki.py", ok=(0, 1)):
        print("The stats were not refreshed; the saved ones are used. Run this again later to refresh them.")
    run("tools/build.py")
    mine = load_json(CACHE / "mine-report.json")
    wiki = load_json(CACHE / "wiki-report.json", {"changes": [], "notes": []})
    build = load_json(CACHE / "build-report.json")
    stats = load_json(CACHE / "stats-report.json")
    sources = load_json(DATA / "stat-sources.json")
    report = write_report(mine, wiki, build, stats)
    code = run("tools/check.py", ok=(0, 1, 2))
    print("\n" + "=" * 70)
    print(f"{len(mine['new'])} new, {len(mine['pictures'])} new or changed pictures, {len(stats['changes'])} changed stats in the game and {len(wiki['changes'])} on the wiki, {len(build['changed'])} PDF sets rebuilt")
    print(f"The game's value replaces a different one from the wiki {len(sources['changed'])} times: see data/stat-sources.json")
    if report:
        print(f"Report: {report.relative_to(ROOT).as_posix()}")
    if code or build["warnings"]:
        print('Not published yet: see PROBLEM, REVIEW and WARNING above. Fix them, or open the Claude project and say "finish the Foxhole update".')
        raise SystemExit(0 if code != 1 else 1)
    changed = subprocess.run(["git", "status", "--porcelain", "--", *PUBLISH], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if not changed:
        print("Everything was already up to date. Nothing to publish.")
        return
    message = f"Game update {date.today().isoformat()}" + (f" (build {mine['steam_build']})" if mine.get("steam_build") else f" (pak {mine['pak']})") if mine["pictures"] or mine["new"] else f"Refresh stats {date.today().isoformat()}"
    if not a.push:
        print("Ready to publish. Look at the boards, then run:\n"
              f'git add -- {" ".join(PUBLISH)}; git commit -m "{message}"; git pull --rebase; git push')
        return
    run("git", "add", "--", *PUBLISH)
    run("git", "commit", "-m", message, "--", *PUBLISH)
    run("git", "pull", "--rebase", "--autostash")
    run("git", "push")
    print("Published: https://github.com/Simpuhl/Foxhole")


if __name__ == "__main__":
    main()
