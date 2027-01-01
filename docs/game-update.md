# After a game patch

Wait until Steam has finished updating Foxhole. The game can stay open.

## On the PC
```powershell
cd C:\Github\Foxhole
git pull
.\run.ps1 -Status     # what changed, in seconds
.\run.ps1             # do it all, then look at the boards
.\run.ps1 -Push       # the same, and publish if every check passes
```

| Option | Use |
|---|---|
| `-Status` | Only say what is new, changed, renamed or gone |
| `-Push` | Commit and push when every check passes. With open `REVIEW` or `WARNING` lines it stops before publishing |
| `-Only nakki,"flood mk"` | Render these again |
| `-All` | Render everything again (about 1 to 1.5 hours) |
| `-SkipWiki` | Keep the saved stats |
| `-Game "D:\...\Foxhole"` | If Foxhole is in an unusual place |

The first run installs the Python packages and a small browser for printing the PDFs. Each picture takes about 5 to 15 seconds. Only items whose own game files changed are rendered. A patch that touches a shared texture can mark many items at once: they are rendered again, but a picture that looks the same is not replaced.

## What the script does
1. `miner/mine.py render` compares the game's archive with `data/manifest.json`, adds new vehicles to `data/roster.json` and renders what is new or changed.
2. `miner/stats.py` reads the stats from the game and lists every changed value.
3. `tools/fetch_wiki.py` refreshes `data/stats.json` and lists every changed value.
4. `tools/build.py` rebuilds the boards, guides, galleries and README numbers that changed.
5. `tools/check.py` looks for missing files, broken links and game files that should not be published.
6. It writes `docs/updates/<date>-<pak>.md` with everything that changed.

## Finishing a new vehicle
The script fills in the name, faction, type and picture from the game. A person or Claude finishes it in `data/roster.json`:
1. Look at the picture in `renders/<kind>/`. Are parts missing, floating or plain grey? See [fixing a picture](how-it-works.md#fixing-a-picture).
2. Check `kind`. The script guesses it, so a new sort of vehicle can land on the wrong board.
3. Write `role` (one plain line from its wiki page), `short` (the name on the board), `aka` (nicknames that players really use) and `label` for guns and vehicles.
4. For a ship, set `waterline`: see [ships](how-it-works.md#ships). Then render it again with `-Only`.
5. Move the entry next to similar items, because the order in the file is the order on the board.
6. Delete its `check` line, then run `python tools/build.py` and `python tools/check.py`.

Things the game defines but players cannot use (test items, unreleased vehicles) go in `data/ignored.json` under their code name, with a reason. Take them out of the roster and delete their PNG.

- **GONE** means the blueprint was deleted or its code name changed. If it was renamed, update `code`. If the vehicle is really gone, ask the owner before removing it.
- **RENAMED** means the in-game name changed. Update `name`, then rename its PNG and its key in `data/stats.json`. The wiki page may be renamed too, and old links to the PNG will break, so tell the owner. If the wiki keeps the old name, put the new one in `game_name` instead.

## From a Claude session
Claude needs two folders connected from the desktop app: `C:\Github\Foxhole` (write) and the Foxhole game folder (read only).

- **Mining and rendering** run in the sandbox on the PC, where the game folder is mounted: `python3 miner/mine.py render --minutes 2.5`. Repeat until it stops saying how many are left. Commands there are cut off after 3 minutes, background jobs too, and progress is saved after every picture. It has Python, numpy, Pillow and gcc.
- **Stats** run there too: `python3 miner/stats.py`, in a second. Then `python tools/merge_stats.py` shows every difference from the wiki. Check new ones against the official release notes, then show them to the owner before publishing. `previews/stats-guides.jpg` (sample pages in the README) is not made by `build.py`: make it again when a value on it changed.
- **Building** needs Playwright, which that sandbox lacks. Use Claude's cloud workspace on a clone of the repo, and copy over the changed files in `renders/` and `data/`. Or let the owner run `.\run.ps1`.
- **The wiki** refuses Claude's servers and the sandbox has no internet. Open https://foxhole.wiki.gg in the desktop app's built-in browser and run what `python tools/fetch_wiki.py --print-js` prints. The owner gets a save dialog: ask him to save it in the Foxhole folder. Then run `python tools/fetch_wiki.py --from <file>` and delete the file.
- **Git** cannot finish a commit in the sandbox until the owner allows deleting in that folder. Pushing from the cloud clone avoids that. The owner then runs `git pull`.
