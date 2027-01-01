# Handoff

State on 1 January 2027.

## What this is
The owner wanted a picture of every Foxhole tank on his second monitor so he could tell them apart while playing. It grew into renders, boards and stats guides for everything that drives, floats, flies or fires. It was posted to r/foxholegame and took off, so the files are now public and used by many people.

## What exists
- **189 renders** with transparent backgrounds (43 tanks, 77 vehicles, 19 guns, 16 planes, 34 ships), made from the game's own models. Wiki editors may upload them.
- **5 one-page boards** for a 16:9 screen, as PDF and PNG, and all of them in one PDF.
- **12 full stats guides** with a picture, role, cost and stats for every item, one book with all of them, and 2 picture-only tank guides.
- **The scripts that make all of it**, and a manifest that knows which game files each picture came from.

## How it is laid out
| Folder | What is in it |
|---|---|
| `boards/` `renders/` `stats-guides/` `tank-guides/` `previews/` | The published files. Public links point here, so the paths are fixed |
| `data/` | The roster, game and wiki stats, manifest and ignore list |
| `miner/` | Reads the game's archive, works out the parts of each vehicle and renders them |
| `tools/` | Wiki fetch, boards, guides, galleries, README numbers, checks and the one-step update |
| `docs/` | This guide and the others |

It differs from the three wiki repos in two ways. The published folders are at the top level instead of in `output/`, because the Reddit post links to them. And it has its own renderer instead of Blender, so it needs only Python.

## What was tested, and what was not
- **Tested on the owner's PC in Claude's Linux sandbox:** reading the archive, listing every vehicle, and rendering all 187 pictures that were already published. Every one came out the same. Two missing relic tanks were found and added the same way a new vehicle would be.
- **Tested in Claude's cloud workspace:** boards, guides, galleries, README and checks. Rebuilding gives the published boards again.
- **Checked against the live wiki on 1 January 2027:** every stat of every item that is still in the game. The queries were run from a browser tab on the wiki.
- **Not yet run: `run.ps1` on Windows itself.** The Python is the same, but the first Windows run is the first time the renderer is compiled there (with the `ziglang` package) and the first time `fetch_wiki.py` talks to the wiki without a browser. Start with `.\run.ps1 -Status`, then `.\run.ps1 -Only nakki`. If something fails, give Claude the message.

## Stats
Most stats come from the game files since 1 January 2027. What is proven, what is not, and what is left to solve: [stats-from-game.md](stats-from-game.md).

## Ideas from readers, not started
Ask the owner before doing these.
- **Sizes:** a reader asked for tankettes to look smaller than mediums and superheavies to be full size, or for a reference object in the pictures. One option is a separate to-scale board with a soldier next to each vehicle. The meshes share one scale (1 unit = 1 cm), so the data for it is there.
- **Odyssey:** it looks small next to the Argonaut and Icarus on the vehicle board, because its tall antenna sets the zoom. Framing it on the body would fix that.
- **Emplacements:** the game has nine smaller emplaced guns that are not on the gun board. They are in `data/ignored.json`.

## Where the old files are
`C:\Github\Foxhole Bunkers\foxhole-tanks` holds the first version: old scripts, about 2 GB of extracted game files (`raw-models`) and old exports. This repo does not use any of it. The owner can delete it once he is happy with this one.
The Foxhole bunker instructions (foxbunker.com) are a separate project and stay in `C:\Github\Foxhole Bunkers\CLAUDE.md`.
