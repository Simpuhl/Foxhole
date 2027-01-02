# How it works

```
Foxhole's .pak --miner/mine.py---> renders/*.png ----------+
Foxhole's .pak --miner/stats.py--> data/game-stats.json ---+
foxhole.wiki.gg --tools/fetch_wiki.py--> data/stats.json --+--tools/build.py--> boards, guides, galleries, README
data/roster.json (names, order, nicknames, camera) --------+
```

## Reading the game
Foxhole runs on Unreal Engine 4. Its content is in `War/Content/Paks/War-WindowsNoEditor.pak`: about 26 GB, pak version 8, not encrypted and not compressed. The other paks in that folder are optional UI mods and are ignored.

| File | Job |
|---|---|
| `miner/pak.py` | Finds the game, reads the index and single files. The index has a fingerprint (SHA-1) of every file |
| `miner/ue4.py` | Parses packages, properties, skeletal meshes and static meshes |
| `miner/assets.py` | Loads meshes, textures and materials, and remembers which files each item used |
| `miner/vehicles.py` | Reads a vehicle's blueprint and its parents to find its meshes, sockets and paint. Lists every vehicle in the game |
| `miner/raytracer.c`, `raytracer.py` | The renderer, compiled on first use into `.cache/` |
| `miner/render.py` | Scene, camera, light, waterline, and the grading that matches in-game photos |
| `miner/mine.py` | Compares game and repository, and renders what is needed |
| `miner/stats.py` | Reads the stats into `data/game-stats.json`. [Where each one comes from](stats-from-game.md) |
| `miner/probe_stats.py` | Prints the raw table rows of one vehicle with `--dump CODENAME` |
| `tools/merge_stats.py` | Picks the game's or the wiki's value for each field and lists the differences |

A real vehicle is a blueprint that sets its own `CodeName` and has a `DisplayName`. Base classes set no code name. Structures other than emplaced guns are not looked at.

`data/manifest.json` lists the files and fingerprints behind every picture. An item is rendered again when one of them changed, or when its camera settings in the roster changed. If a changed script should alter all pictures, use `-All`.

If Unreal is upgraded in a big patch, `ue4.py` is what breaks. The sign is many `FAILED` lines at once. Compare the header of one package with the layout in `Pkg.__init__`, `skelmesh` and `statmesh`.

## The roster
`data/roster.json`, one entry per item:

| Field | Meaning |
|---|---|
| `slug` | Key used inside the project. Never changes |
| `name` | The wiki page's name. Also the PNG's file name, without quotes, apostrophes and commas |
| `kind` | `tanks`, `vehicles`, `guns`, `planes` or `ships`: which board and folder |
| `faction` | `War`, `Col` or `Both` |
| `type` | The wiki's type. It decides the section in the guides |
| `short`, `label`, `aka` | Board name, the small line under it (guns and vehicles), and nicknames in yellow |
| `role` | One line for the guides |
| `code` | The game's code name, `MediumTankC` for `BPMediumTankC` |
| `parts` | Meshes listed by hand, for guns on a separate carriage. Replaces the blueprint |
| `crop` | Show only this part of the picture on the board and in the guide: left, top, right, bottom as shares. For a tall antenna that makes the rest small. The PNG stays whole |
| `yaw`, `width`, `height`, `spp` | Camera angle, picture size (the shape of its tile on the board) and samples per pixel |
| `water`, `waterline` | Cut off at the water, and the height of the water in the hull mesh's own space |
| `wide` | A second camera for a double-width tile. Saved in `data/wide/` |
| `big_tile`, `artillery` | Double-width ship tile, and the artillery row of the gun board |
| `removed`, `photo` | No longer in the game: only in the tank guides, with a wiki photo |
| `game_name` | The in-game name, when it differs from the wiki's on purpose |
| `known_missing` | Textures known to be missing, so they are not reported each time |
| `check` | New and not finished. Publishing waits until it is gone |

The tank board draws every tank to one scale: `miner/mine.py render` measures the models and writes `data/sizes.json`, and `TANK_TILE` in `tools/pictures.py` is how many metres fit across a tile. The PNGs and the guides still fill the frame.

Picture sizes: tanks 1080x800, vehicles 1136x800 (neutral 1000x848), planes 1160x1000, ships 1000x952 (neutral 1180x800, capital ships 1480x688), guns 1240x626 (artillery 1400x498).

## Fixing a picture
- **A part is missing or floating:** run `python miner/mine.py render --only <name>`, then read `Blueprints.parts()` in `vehicles.py`. Parts named like engines, levers, interiors or collision boxes are skipped by name there.
- **A crane, ramp or door sticks out:** add the mesh to `POSES` in `vehicles.py`.
- **Plain grey:** the material has no `Albedo` texture of its own. The script prints which one. Glass is drawn dark on purpose.
- **Too light or too dark:** that is `grade()` in `render.py`, and it applies to everything. It was tuned against in-game photos, so do not change it for one item.

## Ships
Ships are cut at the waterline, because that is how players see them. `waterline` is the height where the sea meets the hull, in centimetres in the hull mesh's own space. The height of the ship's wake effect in its blueprint is a good start. Landing APCs are shown whole, because they also drive on land.

## Boards and guides
`tools/boards.py` and `tools/guides.py` make HTML, and Chromium prints it. Grids grow when items are added, but the tiles then get a new shape and crop the pictures slightly. If a board gains a row, look at it, and change `width` and `height` of its items if needed. `build.py` warns about text that does not fit.

`data/build.json` stores what each PDF was made from, so unchanged PDFs are left alone.

`tools/pages.py` writes the galleries and replaces the numbers between `<!-- name -->` marks in `README.md`. The rest of the README is edited by hand.
