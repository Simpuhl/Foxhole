# Stats from the game files

Since 1 January 2027 most stats in the guides come from the installed game. The wiki fills the rest and is the cross-check.

```powershell
python miner/stats.py                     # read the game, write data/game-stats.json, list what changed
python miner/stats.py --show falchion     # everything found for one item
python tools/merge_stats.py               # every difference from the wiki, and which value is used
python miner/probe_stats.py --dump MediumTankC    # the raw table rows of one vehicle
```
`data/stat-sources.json` records, for each field, how many values come from where, and every difference.

## Rules
- **A difference is not proof that the wiki is wrong.** A field uses the game's value only when its formula holds for nearly every item and the exceptions are understood.
- **Never guess.** A stat without a proven source keeps the wiki's value. A single difference nobody understands goes in `HOLD` in `tools/merge_stats.py`, with the reason.
- **An empty wiki field is not filled,** except for weapons. The tables are full of defaults: every push gun "has" a 100 L fuel tank.
- **Weapons are paired by ammo, never by their numbers.** Otherwise the comparison would prove itself.
- **The installed files can be behind the live game.** It happened with the relic tanks below. Before publishing differences, look for them in the official release notes on foxholegame.com, hotfixes included. They call the two ranges "max range" (effective) and "max reachability". If many wiki values differ at once after a hotfix, suspect this.
- Show the owner new differences before publishing. Wiki mistakes are listed for him. Do not edit the wiki.
- After changing `ue4.py`, run `python miner/mine.py render --only 85k-b nakki` and check that it says "unchanged".

## Where the numbers are
Tables in `War/Content/Blueprints/Data/`, with the code name as the key. Compare in lower case.

| Stat | Source | Equal to the wiki |
|---|---|---|
| Health, repair cost, armour | `BPVehicleDynamicData`: `MaxHealth`, `RepairCost`, `TankArmour` (fixed guns: `BPStructureDynamicData`) | all |
| Disabled below | `100 - 100 * MinorDamagePercent` | 142 of 142 |
| Penetration chance | `100 * TankArmourMinPenetrationChance` to `100 - 100 * MinTankArmourPercent` | all |
| Fuel tank, use per minute, use on water | `FuelCapacity`, `60 * FuelConsumptionPerSecond`, times `SwimmingFuelConsumptionModifier`. Not trains | all |
| Heavy or enriched oil | `FuelTank.FuelItemCodeName` on the blueprint. Without one, the wiki decides | 36 of 36 |
| Road speed | `AirResistance * v² + RollingResistance * v = EngineForce`, solved for v. The first two are in the movement profile (`BPVehicleMovementProfileList`) | 108 of 108 |
| Off-road speed | road speed times `DefaultSurfaceMovementRate` | 108 of 108 |
| Boost speed | the same formula with the force times `BoostSpeedModifier` from the blueprint | 10 of 10 |
| Air speed | `BPAirDynamicData`: `MaxSpeedFromEngine / 100` | 16 of 16 |
| Cost in the field | `ResourceAmounts` times `ResourcesPerBuildCycle` | 80 of 82 |
| Cost at a station or dry dock | `AltResourceAmounts` | 108 of 108 |
| Station, time, power, vehicle needed | `AssemblyItems`, `Modifications` and `PowerGridInfo` on `BPFacilityVehicleFactory1`, `2`, `3` | 108 of 108 |
| Aircraft parts | count `BasePartCodeName` on the blueprint's part slots | 12 of 12 |
| Ammo | `AmmoName` or `MultiAmmo` on the seat's `MountComponent` | all |
| Magazine | `BPMountDynamicData`: `MaxAmmo` | 113 of 113 |
| Reload | `ReloadDuration`. With `bRequiresExternalReload` it is the one on the loader's seat (`TargetMountIndex`). 0 means that an animation decides: the wiki's value stays | 154 of 165 |
| Range | Bullets and RPGs: `MaxReachability`, accurate to `MaxDistance`. Everything else: `MaxDistance` | 142 of 162 |
| Rate of fire | One round: `60 / (FiringDuration + ReloadDuration)`, or 60 / the longer one when there is a loader. Guns fired by a pilot: `60 / FiringRate` in `WeaponConfigs` | 48 of 54 |

The names of materials, parts and ammo are the `DisplayName` of their pickup blueprints.
A child blueprint stores only what differs from its parent, also inside structs. `overlay()` in `stats.py` puts them together.

## Still from the wiki
| Stat | What is known |
|---|---|
| Crew and passengers | Seats with `bIsEnabled` not false add up to the wiki's total for every tank, gun, plane and land vehicle except the Scar Twin (7 seats, wiki 4). Ships do not: passengers stand on deck. Used as a cross-check |
| Inventory slots | `ItemHolderCapacity` includes slots kept for ammo. Taking off one for each weapon explains 83 of 99 |
| Speed of boats and ships | `MaxSwimSpeed` fits amphibious vehicles and the motorboat. The rest use the physics in `BPShipDynamicData` |
| Trains: speed and fuel | Other systems. The fuel numbers are 100 times the wiki's, and the Black Bolt's tank is 100 in the game and 300 on the wiki |
| Towing words (Light, Heavy) | They follow `TowingResistance` and `TractorTowingResistanceModifier`, but the words are the wiki's |
| Rate of fire of machine guns and magazines with several rounds | `FiringDuration` is 0 or not the time between shots, and the wiki counts them in two ways |
| Range of grenade launchers and small depth charges | The table says 40 and 25 m, the wiki 28 to 30 and 18 |
| Anti-air range, build place in the field | Not looked for |

## Held back
- **Storm Tank and Phalanx cost: the wiki is right.** They are only in Relic Wars. The [official notes for hotfix 1.62.11.5](https://www.foxholegame.com/post/update-62-release-notes) lowered them from 120x2 and 600x4 to 120 and 150x4 Relic Materials. The files of 1.68.20.2 still have the old numbers.
- **Stockade and Stygian Bolt, effective range.** The wiki says 42.5 m, and so do the official notes for update 68 (Stockade). The table has only 47.5 m.
- **Armoured trains, highest penetration chance.** The table gives 67 or 77%, the wiki leaves it empty. Their armour is 100,000, so it may never wear down that far.
- **Palaemon torpedoes, rate of fire.** The wiki's 20 per minute was worked out from its 2 s reload. The game's reload is 13 s.
