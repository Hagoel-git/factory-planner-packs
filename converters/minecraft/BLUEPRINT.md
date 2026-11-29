# GregTech: New Horizons (2.9.2) — Stage 2C Pack Blueprint

- **Status:** **Approved (2026-11-27)** (Phase 2 Rounds 1–9, `D1`–`D61` settled)
- **Game / Modpack:** Minecraft — GregTech: New Horizons `2.9.2` (`gregtech-5.09.54.277`, `cropsnh-2.0.142`, `GTNewHorizonsCoreMod-2.9.106`)
- **Manifest `game.id`:** `gtnh` · **Package Path:** `packs/minecraft/gtnh-2.9.2/`
- **Template Authoring Plan:** 4 incremental batches (smoke-tested per batch against `gamedata_tool validate --no-icons --werror` and `eval`) before Phase 4 full converter execution.

---

## 1. Scope, Unification, Default Machine Order & Sharding

- **In-Scope Subsystems (`D1`, `D5`–`D7`, `D14`, `D41`–`D55`):**
  - Full GT5u (`5.09.54.277`) electric singleblocks, steam singleblocks & multiblocks, standard/GT++/Mega/tiered-casing multiblocks, Assembly Line / AAL / Research Station, Fusion & Compact Fusion, DTPF, QFT, Purification Plant (Waterline Grades 1–8), Space Elevator modules, Forge of the Gods (`Godforge`), Eye of Harmony (`EoH`), Large/XL Turbines, Boilers, Heat Exchangers, Nuclear (`ic2nuke` + LNR/LFTR/THTR/HTGR).
  - Synthesized resource extractors: Ore Drilling Plant (`D6`, `D52`), Fluid Drilling Rig & Infinite Oil/Fluid Drilling Rig (`D6`, `D53`), Void Miner I–III (`D54`), Extreme Entity Crusher (`D55`).
  - CropsNH (`2.0.142`): ~180 harvestable crops across Crop Manager & Industrial Farm (`D1`, `D41`–`D45`), plus Extreme Industrial Greenhouse & Tree Growth Simulator (`D47`).
  - Magic & Vanilla/Early: Thaumcraft + 69 Essentia + 6 Primal Vis + Essentia Centrifuge + curated Essentia Smelting (`D48`–`D49`), Botania (`Mana`), Blood Magic / Blood Arsenal (`Blood Altar`), `NewHorizonsCoreMod` / `WitcheryExtras` custom workstations (`D14`, `D50`–`D51`), Vanilla Crafting/Smelting, Coke Oven, Bricked Blast Furnace, Avaritia Extreme Crafting.
- **Exclusions & Filters (`D3`–`D5`):**
  - Exclude `QUEST*`/`TASK*`/`REWARD*` tables and unreferenced NBT duplicates (`V-W-2`).
  - Prune unused combinatorial `TConstruct` tool parts/casts and unused GT `metatool` material×handle permutations, keeping 100% of downstream-referenced items (`D3`).
  - Reachability filter on decorative mods (`Ztones`, `chisel`, `BiblioWoods*`, `ArchitectureCraft`, `ForgeMicroblock`) + `gt.recipe.industrialchisel`, removing closed cosmetic texture loops (`D4`).
  - Retain GT auto-recycling recipes with `recipe.is_recycling = true`, hidden by default via `show_recycling` (`D5`).
  - Cleanroom and Low-Gravity conditions are assumed satisfied (`100%` yield) without extra globals (`D12`).
- **Deferred to v2+ (`D2`, `D46`, `D14`):**
  - Apiary / Forestry bee-to-comb production (`D2`; downstream comb processing remains in v1).
  - CropsNH seed-lab machines (`Seed Generator`, `Crop Breeder`, `Crop Gene Extractor`, `Crop Synthesizer` — `D46`; planted seeds remain `setup`).
  - Closed-source base-`witchery` hardcoded recipes lacking source in `NewHorizonsCoreMod` / `WitcheryExtras` (`D14`).
- **Recipe Unification & Machine Grouping (`D8`–`D11`):**
  - Deterministic `<category>-<short_hash>` recipe IDs; `stack_size == 0` inputs & `mSpecialItems` routed to `recipe.setup`; identical duplicate ports merged (`V-W-3`); same-material `ITEM_GROUP` duplicates unified; uncraftable `dreamcraft:Circuit*` display placeholders stripped.
  - Collapse tiered electric singleblocks into 1 logical machine per family parameterized by `voltage_tier` (`D8`); collapse Bronze + HP Steel steam singleblocks into 1 logical machine per family parameterized by `steam_tier` (`D18`).
  - Unify exact-signature recipe overlaps across paired singleblock ↔ multiblock maps (`centrifuge`, `mixer`, `electrolyzer`, `chemicalreactor`, `chemicaldehydrator`, `furnace`) into 1 recipe with `"machines": [...]` (`D9`).
  - **Default machine preference order (`machines[0]`, `D10`):**
    1. Electric Singleblock
    2. Standard Electric Multiblock
    3. GT++ / Advanced / Mega Multiblocks
    4. Steam Multiblock
    5. HP Steel Steam → Bronze Steam (single unified Steam Singleblock defaulting to `bronze`)
  - Port-bound `resource_choice` (`input_slot_1`..`input_slot_6` in `panel`) on gameplay-choice OreDicts with canonical defaults; collapse 40-planet `variantOre*` groups to canonical Raw/Overworld Ore (`D11`).
- **Package Sharding Plan:**
  - `game.json` (manifest, units, kinds, attributes, tables, option_sets, parameters, globals, metrics, profiles, `include` list)
  - `waivers.json` (scoped `V-W-1` waivers for text-only `option_sets`)
  - `machines.json`
  - `resources/<group>.json` (sharded by kind/mod group)
  - `recipes/<category>.json` (sharded by recipe map / subsystem)

---

## 2. Units & Resource Kinds

- **Units:** `"recipe_time": "tick"`, `"ticks_per_second": 20`, `"default_rate": "s"`.

| Kind | Label | `display_unit` | `display_scale` | `rate_invariant` | Notes |
|---|---|---|---|---|---|
| `item` | `Item` | `""` | `1` | `false` | Standard items & blocks |
| `fluid` | `Fluid` | `"L"` | `1` | `false` | GTNH uses `1 mB = 1 L` |
| `essentia` | `Essentia` | `""` | `1` | `false` | 69 Thaumcraft Essentia types |
| `vis` | `Vis` | `"cv/t"` | `1` | `true` | 6 primal Centivis/t flows |
| `mana` | `Mana` | `"Mana"` | `1` | `false` | Botania Mana |
| `power` | `Power` | `"EU/t"` | `1` | `true` | Native EU/t (`D34`, `D57`) |

---

## 3. Project Globals (6 Total)

| Global ID | Label | Group | Type / Widget | Options / Default | Scope |
|---|---|---|---|---|---|
| `max_unlocked_tier` | `Max Unlocked Tier` | `Picker Filters` | `enum` (`combo`, `picker_tier_filter`) | `all` (All, default), `steam` (Steam), `lv`..`max` | **Strictly picker-only** (`visible_if`, `recipe_visible_if`) (`D13`) |
| `show_recycling` | `Show Recycling Recipes` | `Picker Filters` | `bool` (`checkbox`) | `false` | **Strictly picker-only** (`recipe_visible_if`) (`D5`, `D13`) |
| `show_magic` | `Show Magic Mods` | `Picker Filters` | `bool` (`checkbox`) | `true` | **Strictly picker-only** (`visible_if`, `recipe_visible_if` for Thaumcraft/Botania/Blood Magic/WitcheryExtras) (`D51`) |
| `show_essentia_smelting` | `Show Essentia Smelting` | `Picker Filters` | `bool` (`checkbox`) | `false` | **Strictly picker-only** (`recipe_visible_if` for curated `ASPECT_ENTRY` recipes) (`D13`, `D48`) |
| `power_mode` | `Power Modeling` | `Simulation` | `enum` (`combo`, `power_modes`) | `metric` (`Metric only`, default), `resource` (`Resource (solver)`), `both` (`Both`) | Controls `xin:eu` / `xout:eu` extra ports & `power` metric enablement (`D34`) |
| `enable_pollution` | `Track Pollution` | `Simulation` | `bool` (`checkbox`) | `false` | Gates `pollution` metric & `muffler_tier` parameter visibility (`D58`, `D60`) |

---

## 4. Metrics (6 Total)

| Metric ID | Label | Unit | Format | Display | Aggregate | `split_sign` | `is_rate` | Profile Form & Semantics |
|---|---|---|---|---|---|---|---|---|
| `power` | `Power` | `"EU/t"` | `"%.4g"` | `["tooltip", "totals"]` | `"sum"` | `true` (`Consumed` / `Generated`) | `false` | `per_machine`; enabled when `global.power_mode != 'resource'` (`D34`, `D57`) |
| `buildings` | `Whole Machines` | `""` | `"%.0f"` | `["tooltip", "totals"]` | `"sum"` | `false` | `false` | `value`: `ceil(max(0, node.machines - 1e-6))` (`D59`) |
| `pollution` | `Pollution` | `"gibbl"` | `"%.4g"` | `["tooltip", "totals"]` | `"sum"` | `true` (`Emitted` / `Absorbed`) | `true` | `per_machine` (gibbl/s); enabled when `global.enable_pollution && ...` (`D58`, `D60`) |
| `computation` | `Computation` | `""` | `"%.4g"` | `["tooltip", "totals"]` | `"sum"` | `true` (`Consumed` / `Generated`) | `true` | `per_machine` (/s) for Research Station / QFT / optical computation consumers (`Round 9`) |
| `rotor_lifetime` | `Rotor Lifetime` | `"h"` | `"%.1f"` | `["tooltip"]` | `"none"` | `false` | `false` | `value` (unscaled per-turbine expected hours before rotor break, `D37`) |
| `crop_nutrients` | `Crop Nutrients` | `""` | `"%.0f"` | `["tooltip"]` | `"none"` | `false` | `false` | `value` (unscaled `0..275` nutrient score on CropsNH nodes, `Round 7`) |

*(Note: `rotor_lifetime` and `crop_nutrients` use `"value"` with `"aggregate": "none"` in GameData v4 so they display per-node without multiplying by `node.machines`.)*

---

## 5. Profile Architecture & Template Batches (1–4)

### Batch 1 — Foundation + Core GT5u *(current target)*
- **`gt_base`** (shared abstract base inherited by all GTNH profiles):
  - Picker visibility: `visible_if` (`max_unlocked_tier`, `show_magic`) and `recipe_visible_if` (`max_unlocked_tier`, `show_recycling`, `show_magic`, `show_essentia_smelting`).
  - Common metrics: `buildings` (`value: "ceil(max(0, node.machines - 1e-6))"`), `power` (gated by `global.power_mode != 'resource'`), `pollution` (gated by `global.enable_pollution`).
  - Common power solver `extra_ports`: `xin:eu` (when `global.power_mode != 'metric'` and net consumer `eu_in > 0`, amount `eu_in * craft_time`, using `rate_invariant` resource `eu`) and `xout:eu` (for generators when `global.power_mode != 'metric'` and `!native_power_out`).
  - Wait — let's double-check `rate_invariant` port amounts in GameData v4! For a `rate_invariant: true` resource like `eu`, the solver still solves `amount_per_craft / craft_time = rate_per_second`, so setting `amount = eu_per_tick * craft_time` makes `rate_per_second = eu_per_tick` (exact EU/t flow invariant to `/s` vs `/min` display rate)! We will verify this in our Batch 1 `gamedata_tool eval` smoke test.
  - Common `input_slot_1`..`input_slot_6` port-bound `resource_choice` parameters (when declared/bound by OreDict recipe ports, deferred to Batch 4 or added as tags exist in converter; in Batch 1 we keep the foundation clean with zero `V-W-2` unused warnings).
- **`gt_singleblock`** (extends `gt_base`):
  - Params: `voltage_tier` (`body`, `combo`, `gt_tiers`, filtered by `machine.min_tier..max_tier` and `recipe.eut` per `D19`).
  - Formulas: exact `OverclockCalculator` singleblock OC (ULV `8` treated as LV `32` base for OC steps; singleblock multi-amp `recipe.amperage` draws `eut * amp * 4^oc` without amperage-OC; duration `max(1, floor(dur / 2^oc))` ticks capped at `1` tick with `1×` I/O per `D16`; exact `getConsumption()` EU/t per `D20`).
  - Macerator output-slot gating (`port.min_tier <= tier`, `1` slot LV/MV, `2` HV, `3` EV, `4` IV+ per `Round 3`).
  - Pollution: `machine.base_pollution_per_s` (singleblocks don't use muffler hatches).
- **`gt_steam`** (extends `gt_base`):
  - Params: `steam_tier` (`body`, `combo`, `steam_tiers`: `bronze` [default] / `steel`, `D18`).
  - Supports both Steam Singleblocks (`1` P, Bronze `2×` dur & `1×` steam/t vs HP Steel `1×` dur & `2×` steam/t — exact constants verified in `research/01_core_and_coils.md`) and Steam Multiblocks (`8` P, `steam_tier` Basic/High Pressure, exact Steam Grinder/Oven/Compressor/etc. modifiers).
  - Wires Steam via `xin:steam` (`amount = steam_per_s * craft_time`), `power` metric disabled (steam-powered, no EU draw), `pollution` via `machine.base_pollution_per_s` when `enable_pollution`.
- **`gt_multiblock`** (extends `gt_base`):
  - Params: `voltage_tier` (`body`, `combo`, `gt_tiers`, filtered by `machine.min_tier..max_tier` and effective hatch voltage tier per `D19`), `hatch_amps` (`panel`, `combo`, `hatch_amps`: `2A`, `4A`, `16A`, `64A`, plus Laser `256A`..`1048576A` gated by `machine.allows_laser`, `D15`), `batch_mode` (`panel`, `checkbox`, default `true`, gated by `machine.supports_batch_mode`, `D17`), `parallel_limit` (`panel`, `stepper`, `0` = Auto, `D27`), `muffler_tier` (`panel`, `combo`, `muffler_tiers`, `visible_if: "global.enable_pollution && machine.pollutes_multi"`, `D58`/`D60`), plus optional machine-specific tier parameter where needed (e.g. `maceration_stack_tier` `1..2` for Industrial Maceration Stack).
  - Formulas: exact `ParallelHelper` + `OverclockCalculator` pipeline: effective parallels capped by `min(machine_max_parallel, floor(avail_eut / (recipe_eut * eu_discount)))`, `amperageOC` (`2A` → `0` step, `4A` → `+1` tier, `16A` → `+2`, `64A` → `+3`), `calculateLaserOCs` (`4.0 + 0.3 * k`), imperfect (`4×/2×`) vs perfect (`4×/4×`) OC, sub-tick parallel multiplier (`calculateMultiplierUnderOneTick()`, `D16`), Batch Mode `128`-tick window (`D17`), and `MTEHatchMuffler` pollution reduction (`100%` LV → `0%` UHV+, `D58`/`D60`).
- **`gt_coil_multi`** (extends `gt_multiblock`):
  - Params: adds `heating_coil` (`panel`, `combo`, `heating_coils`, 14 coils `Cupronickel` `1801 K` .. `Eternal` `13501 K`, `allowed_if: "option.heat >= recipe.coil_heat"` so minimum valid coil auto-selects, `Round 4`).
  - Covers `MTEElectricBlastFurnace` (`+100 K/tier` above MV, `900 K` `0.95^k` EU discount, `1800 K` `4×` perfect OC upgrade), `MTEAdvEBF` (Volcanus: `8` P, `2.2×` spd, `0.9×` EU, `10 L/s` Blazing Pyrotheum `xin:pyrotheum`), `MTEPyrolyseOven` (`2.0 / (1 + coil.tier)` dur multiplier), `MTEOilCracker` (`10%/coil` EU discount up to `50%`), `MTEMultiFurnace` (`4 * 2^(coil.tier + 1)` parallels or exact `2.9.2` formula verified in `research/01_core_and_coils.md`), and `Utupu-Tanuri` / `Digester`.

### Batch 2 — Specialized Multiblocks, Assembly Line & Endgame
- `gt_exothermic_hearth` (`D21`), `gt_chem_plant` (`D22`), `gt_precise_assembler` (`D23`), `gt_bacterial_vat` (`D24`), `gt_pcb_factory` (`D25`), `gt_nanoforge` (`D26`), `gt_coal` / `gt_defc` / `gt_space_elevator` (`Round 4–5`), `gt_aal` & `gt_research_station` (`D28`), `gt_fusion` & `gt_compact_fusion` (`D29`), `gt_dtpf` (`D30`), `gt_qft` (`D31`), `gt_waterline` (`D32`), `gt_godforge` & `gt_eoh` (`D33`).

### Batch 3 — Power Generation, Turbines, Boilers, Heat Exchangers & Nuclear/Naquadah
- `gt_singleblock_gen` (`Round 6`), `gt_engine_multi` (`LCE`/`ECE`/`LSB`/`UCFE`/`Large Rocket Engine`, `D35`), `gt_turbine` (Large & XL Turbines with ~30-option `turbine_rotor`, `turbine_fitting`, `model_rotor_wear`, `rotor_lifetime` metric, `D36`–`D37`), `gt_boiler` (4 Large Boilers + Thermal Boiler with `use_lava_filter`, `D37`–`D38`), `gt_ehe` (`D39`), `gt_naquadah_reactor` (`LNR`/`LFTR`/`THTR`/`HTGR` + `ic2nuke`, `D7`, `D40`).

### Batch 4 — CropsNH, EIG/TGS, Magic, Vanilla/Early, Mining/Drilling & EEC
- `cropsnh_crop_manager` (`D41`–`D44`), `cropsnh_industrial_farm` (`D41`–`D43`, `D45`), `gt_eig` & `gt_tgs` (`D47`), `vanilla_station` / `gt_primitive` (`Round 8`), `tc_essentia_smeltery` (`D48`–`D49`), `magic_botania` & `magic_blood_altar` & `magic_misc` (`D50`–`D51`), `gt_ore_drill` (`D52`), `gt_fluid_drill` & `gt_inf_fluid_drill` (`D53`), `gt_void_miner` (`D54`), `gt_eec` (`D55`).

---

## 6. Formulas & Edge-Case Verification Plan

All exact equations, constants, and line citations are verified from `raw/minecraft/GTNH-2.9.2/` and recorded per batch before authoring each template batch:
- **Batch 1:** `converters/minecraft/research/01_core_and_coils.md` (Core tiers, `OverclockCalculator`, `ParallelHelper`, Macerator, Steam singleblock/multiblock, `HeatingCoilLevel`, EBF, Volcanus, Pyrolyse Oven, Oil Cracker, Multi Smelter, `Pollution.cfg`, `MTEHatchMuffler`).
- **Batch 2:** `converters/minecraft/research/02_special_and_endgame.md`
- **Batch 3:** `converters/minecraft/research/03_power_and_nuclear.md`
- **Batch 4:** `converters/minecraft/research/04_crops_magic_drills.md`

---

## 7. Icon Plan (`D61`)

- Stage `<= 64×64` square PNGs into `.tmp_icons/minecraft/gtnh-2.9.2/` from:
  1. `raw/minecraft/GTNH-2.9.2/nesql-repository/image.zip` (`123,404` `64×64` sprites),
  2. `raw/minecraft/GTNH-2.9.2/mod-src/` textures (for synthesized machines/resources lacking NESQL icons),
  3. Official GTNH Wiki `File:Aspect-<Name>.png` for the 63 compound Thaumcraft aspects.
- Waive `V-W-1` in `converters/minecraft/template/waivers.json` strictly for intentionally text-only `option_sets` (tiers, hatch amperages, muffler tiers, global filter presets, etc.).
