# Handoff: take the stats from the game files instead of the wiki

Status on 1 January 2027: **possible, and probed, but not built.** The guides still use the wiki. This page says what is known, so nobody has to find it again.

## Goal
Every number in the stats guides comes from the installed game. After a patch the new numbers are there at once, without waiting for wiki editors and without the browser steps. The wiki stays as a cross-check, and for the few things the game does not say.

## Start here
```powershell
python miner/probe_stats.py                       # known fields against the saved wiki stats
python miner/probe_stats.py --dump MediumTankC    # everything in the tables for one vehicle
```
It changes nothing. `Assets.table(name)` in `miner/assets.py` reads any of the tables below.

## Where the numbers are
Data tables in `War/Content/Blueprints/Data/`. The row key is the vehicle's code name, which is `code` in the roster. Compare in lower case, because the spelling differs between tables.

| Table | Holds |
|---|---|
| `BPVehicleDynamicData` | Health, armour, repair, fuel, cost, slots, engine force. Has a row for 186 of the 189 items |
| `BPStructureDynamicData` | The 3 fixed artillery guns |
| `BPMountDynamicData` | One row per weapon seat: reload, range, magazine, accuracy |
| `BPAmmoDynamicData`, `BPWeaponDynamicData`, `BPGrenadeDynamicData` | Damage and ammo values |
| `BPShipDynamicData`, `BPAirDynamicData`, `BPAircraftPartDynamicData` | Extra values for ships and planes. Not looked at yet |
| `BPVehicleMovementProfileList` | Movement profiles. Not a table, but one `MapProperty`, which `ue4.py` cannot read yet |

Use the table, not the vehicle's blueprint, when both have a value.

## Solved
Compared with the wiki for every item that has the value:

| Stat | Source in `BPVehicleDynamicData` | Match |
|---|---|---|
| Health | `MaxHealth` | 186 of 186 |
| Disabled below | `100 - 100 * MinorDamagePercent` | 142 of 142 |
| Repair cost | `RepairCost` | 173 of 173 |
| Armour | `TankArmour` | 98 of 98 |
| Lowest penetration chance | `100 * TankArmourMinPenetrationChance` | 98 of 98 |
| Highest penetration chance | `100 - 100 * MinTankArmourPercent` | 94 of 94 |
| Fuel tank | `FuelCapacity` | 154 of 155 |
| Fuel use per minute | `60 * FuelConsumptionPerSecond` | 121 of 123 |
| Fuel use on water | the same, times `SwimmingFuelConsumptionModifier` | 35 of 35 |
| Off-road speed | road speed times `DefaultSurfaceMovementRate` | 121 of 121 |
| Build cost | see below | 178 of 185 |

- **The fuel exceptions are trains.** Black Bolt: 1800 in the game, 18 on the wiki. Mineseeker: 600 and 6. They look like a different unit (coal), a factor of 100. Black Bolt's tank also differs (100 and 300).
- **Build cost:** `ResourceAmounts` is the cost in the field (Garage, Shipyard, Hangar). `AltResourceAmounts` is the cost at an assembly station or dry dock. One vehicle matched `UpgradeResourceAmounts`; its meaning is not confirmed.
- **The 7 costs that differ** are small boats and the freighter at the Shipyard. The wiki has exactly 2 or 5 times the table's number. Look at `ResourcesPerBuildCycle` or the number of build steps.
- **Material names:** the code name's pickup blueprint has the `DisplayName`. `Wood` is Refined Materials, `Cloth` is Basic Materials, `FacilityMaterials2` is Processed Construction Materials. Read them from the game, do not hard-code them.

## Partly solved
**Weapons.** A seat in the vehicle's blueprint has a `MountCodeName`, which is the row in `BPMountDynamicData`. `mounts()` in the probe lists them. In the rows:
- `ReloadDuration` is the reload in seconds.
- `MaxReachability / 100` is the maximum range in metres, and `MaxDistance / 100` the effective range. Both reload and maximum range matched for 111 of 166 weapons.
- **Flamethrowers, mortars and grenade launchers** are the other way round: the wiki's range is `MaxDistance`, and `MaxReachability` is larger.
- **Battle tank main guns** store the reload on a separate `...Engineer` mount (the loader), not on the gunner's.
- `MaxAmmo` is the magazine: 94 of 107 match.
- **Rate of fire:** `60 / (FiringDuration + ReloadDuration)` is right for single-shot guns (50 of 109 in all). For machine guns, `FiringDuration` is not the time between shots. Look in the mount component's blueprint (`MountComponent` on the seat, `ActivityStateInfos`).
- **Ammo:** the mount component has `AmmoName` and `MultiAmmo.CompatibleAmmoNames`. Turn the code names into in-game names.
- **Some mounts are shared** between vehicles or have other names, and some have no seat link. Go through the mismatches by kind, not one at a time.

**Top speed** is not stored. Within one movement profile it depends only on `EngineForce`: tanks with the same force and different `MassOverride` have the same wiki speed. So there is a formula that uses the profile's drag values. Steps: teach `ue4.py` to read `MapProperty`, read the profile, then fit the formula on known vehicles. Water, air and boost speeds were not looked at. **If the formula does not reproduce known speeds, keep the wiki's.**

**Crew and passengers.** Counting seat components matches crew plus passengers for 136 of 183 items. The rest count too many, probably seats inherited from a parent that are switched off.

**Inventory slots.** `ItemHolderCapacity` matches 66 of 99. Most of the others are off by one, in both directions. `ItemSlotFilters` probably explains it.

**Where it is built, time and power.** `AssemblyItems` in `BPFacilityVehicleFactory1`, `2` and `3` (small station, large station, dry dock) lists vehicle, `Duration` and `RequiredCodeName` (the vehicle it is made from). Upgraded stations are in `Structures/Facilities/Modifications/Data/BPFacilityVehicleFactory*_UpgradeSlotComponent`, again in a `MapProperty`. Power was not looked for.

## Not looked for yet
Towing, intel range, fuel types, shippable size (`ShippableInfo` on the vehicle blueprint is a good lead).

Nicknames and role lines stay hand-written in the roster. The blueprint's `Description` is the in-game text and can help to write them.

## Suggested order
1. Add `MapProperty` to `Pkg.val` in `ue4.py`. It unlocks movement profiles and upgraded stations. The layout for tagged properties is: number of keys to remove, those keys, number of pairs, then key and value without tags. Structs inside are read as tagged properties.
2. Write `miner/stats.py` that makes `data/game-stats.json`, with the same field names as `data/stats.json`, so the guides need few changes. Start with the solved table.
3. Write a comparison that lists every difference from the wiki per field. Work through the differences by kind until each is either fixed or explained.
4. Let `tools/build.py` prefer the game value per field and fall back to the wiki. Record which source each field uses.
5. Add it to `tools/update.py` before the wiki step, and change the wiki step to fill gaps and report differences.
6. Change the source lines in the guides, the README, `CLAUDE.md` and [how-it-works.md](how-it-works.md). Keep the wiki credit as long as any of its values or nicknames are used.

## Rules for this work
- **A difference is not proof that the wiki is wrong.** The formula may be wrong, or a mod on top may change the value. Only publish a game value for a field when the formula holds for nearly every item and the exceptions are understood.
- **Never guess.** A stat without a proven source keeps the wiki value.
- **Dynamic data can be overridden.** The tables are called dynamic, so the server may send newer values than the installed files. The matches above say the files are current now. Keep the wiki comparison in the update to notice it.
- When a difference turns out to be a wiki mistake, list it for the owner. Do not edit the wiki.
- Before publishing, compare the old and new guides and look at every value that changed. Many players rely on them.
- None of this touches the renders. After changing `ue4.py`, run `python miner/mine.py render --only 85k-b nakki` and check that it says "unchanged".
