# Foxhole Spotting Boards: rules for Claude

Public repo: https://github.com/Simpuhl/Foxhole. Thousands of Foxhole players use the files, and a live Reddit post links to them.
It turns the installed game's own models into renders, one-page spotting boards and stats guides. 

New here? Read `docs/HANDOFF.md` once. Then read another doc only when the task needs it (`docs/README.md` lists them).

## When the owner says "the game updated"
1. `.\run.ps1 -Status` (or `python miner/mine.py status`): what is new, changed, renamed or gone. Tell him in a line or two.
2. Do the update: `docs/game-update.md`. On his PC that is `.\run.ps1`. From a Claude session with his folders connected, run the steps there and here as that guide says.
3. Finish every `REVIEW` line yourself: look at the picture, write the role and short name, delete the `check` line in `data/roster.json`.
4. `python tools/build.py`, then `python tools/check.py` until it says "All checks passed". Look at every board that changed.
5. Commit, push to `main`, and reply with what is new, plus two or three sentences he can post on Reddit.

## Never
- **Never move or rename published files.** `boards/`, `renders/<kind>/`, `stats-guides/` and `tank-guides/` are linked from Reddit and the wiki. `tools/check.py` guards the main ones.
- **Never commit the game's own files** (`.uasset`, `.pak`, extracted meshes or textures, zips of them). The repo is public. Only renders go in.
- **Never write in the Foxhole game folder**, and do not launch the game. Everything is read-only there.
- **If the pak is ever encrypted, stop** and tell the owner. This project only reads unencrypted files, and its owner has said so publicly.
- **Never change** the Everlast, Legend of California or Winds of Valen repos or wikis. They are read-only references.
- No AI-drawn or hand-painted pictures. Every picture is a render of the game's model. The only exceptions are the two removed tanks in `data/photos/`.

## Facts come from two places
- **The game:** which vehicles exist, their names, factions, types, models and most stats (`miner/`). `data/game-stats.json` has the stats.
- **The wiki** (foxhole.wiki.gg, CC BY-NC-SA 4.0): the stats that the game files do not give, most nicknames, and a cross-check for the rest (`tools/fetch_wiki.py`). Keep the credit in the README and PDFs.
- `tools/merge_stats.py` picks one value per field and lists every difference. A game value is only used where `docs/stats-from-game.md` proves its source. Show the owner new differences before publishing them.
- Never invent a stat, nickname or role. A role is one plain line based on the wiki page or the in-game description. A missing stat is shown as a dash.

## One file to edit
`data/roster.json` has one entry per item, and its order is the order on the boards. Edit that, not the scripts. Fields: `docs/how-it-works.md#the-roster`.
`data/stats.json`, `data/game-stats.json`, `data/stat-sources.json`, `data/sizes.json`, `data/manifest.json` and `data/build.json` are written by the scripts. Do not edit them by hand.
Vehicles that are left out on purpose, and why: `data/ignored.json`.

## Working style
- Give the owner one command or do it yourself, and say what happened in plain words.
- Publish to `main`, no side branches. Run `git pull --rebase` first and never force push. Stage only the changed files.
- PDFs are large, and every new version stays in the Git history for good. `build.py` skips the ones that would not change: do not use `--force` without a reason.
- Fix a wrong picture with a rule or a roster setting, then render it with `-Only <name>`. Do not render everything again to fix one item.
- Redirect long output to a log and read the last lines. Do not print whole JSON files.
- Settled decisions are in `docs/decisions.md`. Read it before "fixing" something that looks odd, and add to it when something is settled.
- When you learn something about the game files, the wiki or this workflow, update the matching doc in the same commit.
