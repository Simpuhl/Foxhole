# Foxhole Spotting Boards

One-page picture boards for telling apart the tanks, vehicles, guns, planes and ships in [Foxhole](https://www.foxholegame.com/). They're sized for a 16:9 screen, so you can keep one open on a second monitor while you play. There are also [full stats guides](#full-stats-guides) for everything on them.

**[Download all five boards in one PDF](boards/all-spotting-boards.pdf)** (<!-- boards-size -->34 MB<!-- /boards-size -->)

<!-- boards -->

| Board | Items | PDF | Image | Individual renders |
|---|---|---|---|---|
| Tanks | 43 | [PDF](boards/tank-spotting-board.pdf) (9 MB) | [PNG](boards/tank-spotting-board.png) | [Gallery](renders/tanks/README.md) |
| Vehicles | 77 | [PDF](boards/vehicle-spotting-board.pdf) (12 MB) | [PNG](boards/vehicle-spotting-board.png) | [Gallery](renders/vehicles/README.md) |
| Guns and artillery | 19 | [PDF](boards/gun-spotting-board.pdf) (3 MB) | [PNG](boards/gun-spotting-board.png) | [Gallery](renders/guns/README.md) |
| Planes | 16 | [PDF](boards/plane-spotting-board.pdf) (4 MB) | [PNG](boards/plane-spotting-board.png) | [Gallery](renders/planes/README.md) |
| Ships | 34 | [PDF](boards/ship-spotting-board.pdf) (6 MB) | [PNG](boards/ship-spotting-board.png) | [Gallery](renders/ships/README.md) |

<!-- /boards -->

To save a PDF, open its link and use GitHub's download button.

## How to read the boards

- Wardens are on the left and Colonials are on the right.
- Neutral vehicles and ships are in a strip along the bottom.
- Common nicknames are in yellow, such as SvH for the Silverhand.
- Ships are cut off at the waterline, as you see them in game.

## Previews

Click a board to open its PDF.

### Tanks

[![Tanks spotting board](previews/tank-board.jpg)](boards/tank-spotting-board.pdf)

### Vehicles

[![Vehicles spotting board](previews/vehicle-board.jpg)](boards/vehicle-spotting-board.pdf)

### Guns and artillery

[![Guns and artillery spotting board](previews/gun-board.jpg)](boards/gun-spotting-board.pdf)

### Planes

[![Planes spotting board](previews/plane-board.jpg)](boards/plane-spotting-board.pdf)

### Ships

[![Ships spotting board](previews/ship-board.jpg)](boards/ship-spotting-board.pdf)

## Full stats guides

Printable PDFs with a picture, role, production cost, health, armour, crew, speed, fuel and weapon stats for everything on the boards. Each one ends with a table comparing everything in it.

**[Download every stats guide in one PDF](stats-guides/all-full-stats-guides.pdf)** (<!-- guides-size -->22 MB<!-- /guides-size -->, with bookmarks)

| Guide | Warden | Colonial | Neutral |
|---|---|---|---|
| Tanks | [Open](tank-guides/warden-tanks-full-stats.pdf) | [Open](tank-guides/colonial-tanks-full-stats.pdf) | – |
| Vehicles | [Open](stats-guides/warden-vehicles-full-stats.pdf) | [Open](stats-guides/colonial-vehicles-full-stats.pdf) | [Open](stats-guides/neutral-vehicles-full-stats.pdf) |
| Guns and artillery | [Open](stats-guides/warden-guns-full-stats.pdf) | [Open](stats-guides/colonial-guns-full-stats.pdf) | – |
| Planes | [Open](stats-guides/warden-planes-full-stats.pdf) | [Open](stats-guides/colonial-planes-full-stats.pdf) | – |
| Ships | [Open](stats-guides/warden-ships-full-stats.pdf) | [Open](stats-guides/colonial-ships-full-stats.pdf) | [Open](stats-guides/neutral-ships-full-stats.pdf) |

[![Sample pages from the stats guides](previews/stats-guides.jpg)](stats-guides/all-full-stats-guides.pdf)

For tanks, there are also picture-only versions: [Warden](tank-guides/warden-tanks-visual-roster.pdf) and [Colonial](tank-guides/colonial-tanks-visual-roster.pdf).

Most stats come straight from the installed game's files: health, armour, costs, speed, fuel, and most weapon reloads, ranges and magazines. Crew, inventory slots, large-ship speeds, machine-gun rates of fire and a few others come from the wiki. <!-- stats-date -->The game files were read on 1 January 2027. The wiki was read on 1 January 2027<!-- /stats-date -->, so they may have changed with later game updates. A dash means that no value is known.

## Individual renders

The [`renders`](renders) folder has <!-- count -->189<!-- /count --> PNGs with transparent backgrounds, named after each item's wiki page. Quotes and apostrophes are left out of the names, and slashes are replaced with dashes.

## About the pictures

The renders use the game's own models and textures. The lighting is not the game's: it was set up separately and then darkened to match in-game photos. Some rocket launchers are shown unloaded.

Flood Ascension Mk. V and Lance-40 "Halberd" are no longer in the game files. They appear only in the tank guides, with wiki photos.

## For developers

Everything here is generated from the installed game and the wiki by the scripts in this repository. After a game update, one command finds the new and changed vehicles, renders them and rebuilds the files:

```powershell
.\run.ps1
```

See [updating after a game patch](docs/game-update.md) and [how it works](docs/how-it-works.md). The game's own files are only read, and none of them are included here.

## Credits

- Foxhole and its models, textures and names belong to [Siege Camp](https://www.siegecamp.com/). This is an unofficial fan project and is not affiliated with or endorsed by them.
- The stats that the game files do not give, wiki photos and most nicknames come from the [Official Foxhole Wiki](https://foxhole.wiki.gg/), licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
- The boards and renders were made with help from Claude (AI).

Spotted a mistake or a missing nickname? [Open an issue](https://github.com/Simpuhl/Foxhole/issues).
