# GregTech: New Horizons (2.9.2) — Factory Planner GameData v4 Pack Notes

## 1. Status
- **Current Phase:** Phase 2 — Stage 2C (Consolidated Pack Blueprint; awaiting user sign-off before authoring `template/game.json`)
- **Phase 2 Planning Roadmap:**
  - [x] **Round 1:** Subsystems, Extra Mod Sources (`CropsNH`) & Combinatorial Bloat Filtering
  - [x] **Round 2:** Recipe Unification, Machine Grouping, OreDict Inputs & Picker Filters
  - [x] **Round 3:** Core Voltage Tiers, Overclocking, Sub-Tick Parallels, Multi-Amp/Laser & Steam Math (+ Botania/Blood Magic/Witchery check)
  - [x] **Round 4:** Heating Coils & Tiered-Casing Multiblocks (EBF, Pyrolyse, Cracker, ChemPlant, Vat, PCB, etc.)
  - [x] **Round 5:** Standard/GT++/Mega Multiblocks, Assembly Line & Endgame (`Fusion`, `DTPF`, `QFT`, `Space Elevator`, `Waterline`, `Godforge`, `EoH`)
  - [x] **Round 6:** Power Generation, Large/XL Turbines, Boilers, Heat Exchangers & Nuclear/Naquadah
  - [x] **Round 7:** CropsNH (`Crop Manager`, `Industrial Farm`, `Extreme Industrial Greenhouse` & Crop Machines)
  - [x] **Round 8:** Magic (`Thaumcraft`, `Botania`, `Blood Magic`, `WitcheryExtras`/`CoreMod`), Vanilla/Early, Drills, Void Miner & EEC
  - [x] **Round 9:** Node Parameters, Project Globals, Metrics, Canvas UX, Sharding & Icon Plan
  - [ ] **Stage 2C:** Consolidated Pack Blueprint sign-off & `template/game.json` smoke-test
- **Last Verified:** Not yet generated (in Phase 2 planning).

## 2. Package Metadata
- **Game / Modpack:** Minecraft — GregTech: New Horizons (GTNH)
- **Exact Version:** `2.9.2` (`gregtech-5.09.54.277.jar`, `cropsnh-2.0.142.jar`, `GTNewHorizonsCoreMod-2.9.106.jar`)
- **Manifest `game.id`:** `gtnh`
- **Package Path:** `packs/minecraft/gtnh-2.9.2/` (converter in `converters/minecraft/`, cases in `converters/minecraft/cases/gtnh-2.9.2/`)
- **Raw Dump Provenance:** NotEnoughSQL (`0.5.7-ShadowTheAge`, HSQLDB `2.7.2`) dump under `raw/minecraft/GTNH-2.9.2/nesql-repository/` (`nesql-db.script` + `image.zip`), pack configs under `raw/minecraft/GTNH-2.9.2/config/` (incl. `cropsnh/`), and exact `GT5-Unofficial-5.09.54.277` + `CropsNH-2.0.142` Java source trees under `raw/minecraft/GTNH-2.9.2/mod-src/` (read-only, gitignored).

## 3. Authoritative References
- **Primary (exact `2.9.2` local data & engine source):**
  - `raw/minecraft/GTNH-2.9.2/nesql-repository/nesql-db.script` (items, fluids, OreDict, Thaumcraft aspects, 251,878 recipes, GT metadata)
  - `raw/minecraft/GTNH-2.9.2/nesql-repository/image.zip` (`123,404` `64×64` PNG sprites)
  - `raw/minecraft/GTNH-2.9.2/mod-src/GT5-Unofficial-5.09.54.277/` (exact in-game `5.09.54.277` Java source: `OverclockCalculator.java`, `ParallelHelper.java`, `HeatingCoilLevel.java`, `MTELargeEssentiaSmeltery.java`, `MTEDrillerBase.java`, multiblock & recipe-map implementations)
  - `raw/minecraft/GTNH-2.9.2/mod-src/CropsNH-2.0.142/` + `raw/minecraft/GTNH-2.9.2/config/cropsnh/` (exact in-game `2.0.142` CropsNH crop definitions, drops, biome nutrients, Crop Manager, and Industrial Farm source)
  - `raw/minecraft/GTNH-2.9.2/mod-src/NewHorizonsCoreMod-2.9.106/`, `Botania-1.13.44-GTNH/`, `BloodMagic-1.9.19/`, `BloodArsenal-1.5.12/`, `WitcheryExtras-1.4.20/` (GTNH `2.9.2` custom magic workstations & script overrides)
  - `raw/minecraft/GTNH-2.9.2/config/` (`GregTech/*.cfg`, `GTPlusPlus/GTPlusPlus.cfg`, `bartworks.cfg`, `tectech.cfg`, `cropsnh/`) + `mods_list.txt`
- **Secondary (gameplay documentation & aspect art):**
  - Official GTNH Wiki: `https://wiki.gtnewhorizons.com/` (`raw/minecraft/GTNH-2.9.2/wiki`), including Thaumcraft aspect icons (`File:Aspect-<Name>.png`).

## 4. Decision Log
- **Phase 1 Confirmed:**
  - Identity & paths: Display name `"GregTech: New Horizons"`, exact version `"2.9.2"`, `game.id: "gtnh"`, package path `packs/minecraft/gtnh-2.9.2/`, converter directory `converters/minecraft/`, cases directory `converters/minecraft/cases/gtnh-2.9.2/`.
  - Authoritative references: Local `nesql-db.script` + `config/` + `config/GT5-Unofficial-5.09.54.277/` (primary) + `https://wiki.gtnewhorizons.com/` (secondary).
  - High-level scope: Exclude `QUEST*`/`TASK*`/`REWARD*`; include `64×64` icons from `image.zip`; include Thaumcraft + Aspects.
- **Stage 2A Roadmap Confirmed:**
  - Maximize v1 subsystem coverage across GTNH `2.9.2` (including Endgame megastructures, Large/XL Turbines, EEC Mob Drops, Thaumcraft + Aspects, and full CropsNH Crop Manager / Industrial Farm / EIG modeling with crop stats, planted count, and biome/nutrient matching).
  - Filter unused `TConstruct` combinatorial tool parts rather than blanket-excluding all `TConstruct` items (`401` `TConstruct` recipes are used downstream; `24,143` incl. all `23,584` `BoltPart` rows are unused dead ends).
- **Phase 2 — Round 1 Confirmed (Subsystems, Extra Mod Sources & Bloat Filtering):**
  - **Standard Defaults:** Maximum-coverage v1 baseline across all active GT & non-GT recipe maps; exclude `QUEST*`/`TASK*`/`REWARD*`; prune unreferenced NBT `ITEM` duplicates (`V-W-2`).
  - **D1 (A):** Added `raw/minecraft/GTNH-2.9.2/mod-src/CropsNH-2.0.142/` and `raw/minecraft/GTNH-2.9.2/config/cropsnh/` (and relocated `GT5-Unofficial-5.09.54.277` under `mod-src/`) for 100% local extraction of crop drops, biome nutrients, and Crop Manager / Industrial Farm / EIG formulas.
  - **D2 (A):** Defer Apiary bee-to-comb production to v2+ (all downstream comb processing recipes in NESQL remain in v1).
  - **Thaumcraft Aspect Icons:** Fetch missing compound aspect icons (`File:Aspect-<Name>.png`) from `https://wiki.gtnewhorizons.com/` during icon staging.
  - **D3 (A):** Prune unused combinatorial `TConstruct` tool parts/casts and unused GT `metatool` material×handle permutations, keeping 100% of items referenced downstream in recipes, OreDict input groups, `setup`, or machines.
  - **D4 (A):** Cross-mod reachability filter on decorative mods (`Ztones`, `chisel`, `BiblioWoods*`, `ArchitectureCraft`, `ForgeMicroblock`) + `gt.recipe.industrialchisel`, keeping every block reachable from non-decorative inputs and pruning closed cosmetic texture loops.
  - **D5 (A):** Keep GT auto-recycling recipes (`recycle == 1` + equipment breakdown) flagged with `recipe.is_recycling = true` and hidden by default behind Project Global `show_recycling` (`bool`, default `false`).
  - **D6 (B):** Include Void Miner I–III & Space Mining Mk I–III **and** synthesize parameterized `"Ore Drilling Plant"` & `"Fluid Drilling Rig"` nodes from `MTEDrillerBase.java` / `MTEOilDrillBase.java` (`GT5-Unofficial-5.09.54.277`).
  - **D7 (A):** Include `gt.recipe.ic2nuke` (`33` fuel-rod breeding/depletion recipes with rod life durations from `GT5-Unofficial` + manual `reactor_eut` parameter) alongside `Waterline`, `Godforge`, and `Eye of Harmony` in v1.
- **Phase 2 — Round 2 Confirmed (Recipe Unification, Machine Grouping, OreDict Inputs & Picker Filters):**
  - **Standard Defaults:** Deterministic `<category>-<short_hash>` recipe IDs; route all `stack_size == 0` inputs and `GREG_TECH_RECIPE_ITEM` (`mSpecialItems`) to `recipe.setup`; merge identical duplicate ports within a recipe (`V-W-3`); unify same-material cross-mod/NBT `ITEM_GROUP` duplicates (`739` groups) and strip uncraftable `dreamcraft:Circuit*` display placeholders.
  - **D8 (A):** Collapse tiered electric singleblocks into 1 logical machine per family parameterized by `voltage_tier` (`ulv`..`max` gated by `machine.min_tier..max_tier`).
  - **D9 (A):** Unify exact-signature recipe overlaps across paired singleblock ↔ multiblock maps (`centrifuge`/`multicentrifuge`, `mixer`/`multimixer`, `electrolyzer`/`multielectro`, `chemicalreactor`/`largechemicalreactor`, `chemicaldehydrator`/`multidehydrator`, `furnace`/Multi Smelter) into 1 recipe with `"machines": [...]`.
  - **D10 (A):** Default machine preference order (`machines[0]`): Electric Singleblock → Standard Electric Multiblock → GT++/Advanced/Mega Multiblocks → Steam Multiblock → HP Steam → Bronze Steam.
  - **D11 (A):** Port-bound `resource_choice` (`input_slot_1`..`input_slot_6` in `panel`) on gameplay-choice OreDicts (Circuits, Fuels/Coals, Woods/Stones, Dyes, Foods, Catalysts) with canonical defaults; resolve `40`-planet `variantOre*` groups to canonical Raw/Overworld Ore.
  - **D12 (A):** Assume Cleanroom & Low-Gravity conditions are satisfied (`100%` yield) without adding separate Cleanroom/Space globals.
  - **D13 (A):** Expose 4 strictly picker-only Project Globals under `"Picker Filters"`: `max_unlocked_tier` (`All` [default], `Steam`, `LV`..`MAX`), `show_recycling` (`false`), `show_thaumcraft` (`true`), and `show_essentia_smelting` (`false`).
- **Phase 2 — Round 3 Confirmed (Core Voltage Tiers, Overclocking, Sub-Tick Parallels, Multi-Amp/Laser, Steam & Magic Sources):**
  - **Standard Defaults:** 15 voltage tiers (`ULV=8` .. `MAX=2,147,483,640`); `ULV` treated as `LV=32` base for OC step count; Imperfect (`4×/2×`) vs Perfect (`4×/4×`) OC truncated to `max(1, floor(dur))` ticks; singleblock multi-amp recipes (`2A/3A/8A`) draw `eut * amp * 4^oc` without amperage-OC; Macerator output slot gating (`1` slot LV/MV/Steam/Steam Grinder, `2` HV, `3` EV, `4` IV+ & Industrial Maceration Stack [`T1` `2×tier` P & `1.6×` spd; `T2` `8×tier` P & `6.4×` spd]).
  - **D14 (A, except closed-source `witchery` jar):** Added `NewHorizonsCoreMod-2.9.106`, `Botania-1.13.44-GTNH`, `BloodMagic-1.9.19`, `BloodArsenal-1.5.12`, and `WitcheryExtras-1.4.20` under `raw/minecraft/GTNH-2.9.2/mod-src/` to extract custom Botania (`Mana`), Blood Magic (`Life Essence` / Alchemy), and `NewHorizonsCoreMod`/`WitcheryExtras` workstation recipes (any base-`witchery`-only hardcoded recipes lacking source in `NewHorizonsCoreMod`/`WitcheryExtras` will be documented in Round 8 / `PACK_NOTES.md`).
  - **D15 (A):** `voltage_tier` (`ulv`..`max`) + `hatch_amps` (`2A` [1 hatch], `4A` [2 hatches — `+1` tier default on standard multis], `16A`, `64A`, plus Laser `256A`..`1,048,576A` gated by `machine.allows_laser`), implementing exact `amperageOC` and `calculateLaserOCs` (`4.0 + 0.3 * k` step multiplier).
  - **D16 (A):** Singleblocks cap at `1` tick (`0.05 s`, `1×` I/O), while multiblocks apply `calculateMultiplierUnderOneTick()` to scale `input_amount` & `output_amount` at `1` tick.
  - **D17 (B):** Expose `batch_mode` (`bool` in `panel`, **`default: true`**) on multiblocks supporting Batch Mode (`128`-tick window).
  - **D18 (A):** Collapse Bronze + HP Steel Steam singleblocks into 1 Steam Singleblock per family with `steam_tier` (`bronze` [default] / `steel`), use `steam_tier` + `8` parallels on all Steam Multiblocks, and wire Steam consumption via `xin:steam`.
  - **D19 (A):** Filter `voltage_tier.allowed_if` by `recipe.eut` (accounting for multiblock hatch tier skip) so newly placed recipes automatically select the lowest valid voltage tier.
  - **D20 (A):** Use exact `OverclockCalculator.getConsumption()` EU/t with full `V[tier]` machine input voltage.
- **Phase 2 — Round 4 Confirmed (Heating Coils & Tiered-Casing Multiblocks):**
  - **Standard Defaults:** 14 heating coils (`Cupronickel` `1801 K` .. `Eternal` `13501 K`, auto-selecting minimum valid coil for `recipe.coil_heat`); exact `GT5-Unofficial-5.09.54.277` formulas for EBF (`+100 K/tier` above MV, `900 K` `0.95^k` discount, `1800 K` `4×` OC), Volcanus (`8` P, `2.2×` spd, `0.9×` EU, `10 L/s` Blazing Pyrotheum), Pyrolyse Oven (`2.0 / (1 + coil.tier)` dur), Oil Cracker (`10%/coil` EU discount up to `50%`), Multi Smelter (`4 * 2^(coil.tier + 1)` P), Utupu-Tanuri (`4` P, `2.2×` spd, heat discount & OC), Digester (`4×` Perfect OC), CoAL (`2×` spd per casing over-tier), and DEFC (`1` `4×` Perfect OC per casing over-tier).
  - **D21 (A):** Exothermic Hearth defaults to steady-state warmed-up `512` parallels (`hearth_warmup = 2.0`, `0` Pyrotheum by default) with optional `pyrotheum_supply` `bool` (`default: false`).
  - **D22 (A):** ExxonMobil Chemical Plant models Solid Casing (`1..8`), Coil (`+50%` spd/tier), Pipe Casing (`1..4` → `2..8` P), and fractional Catalyst consumption `(1.2 - 0.2 * pipe_tier) / 50 * P` → `Empty Catalyst Carrier` output loop, becoming unbreakable (`0` consumed) at `Awakened Draconium`+ coils & `Tungstensteel` pipes.
  - **D23 (A):** Precise Auto-Assembler MT-3662 supports both `precise_assembler` recipes (`1` P, `1×` dur, casing tier gate) and standard `assembler` recipes (`16..256` P, `0.5×` dur) automatically via `recipe.is_precise`.
  - **D24 (A):** Bacterial Vat exposes `vat_fill_efficiency` preset (`Optimal 50% fill (1001×)` [default], `Empty / Full (1×)`, `Custom...` `1..1001`) + automatic `GLASS` tier gating.
  - **D25 (A):** PCB Factory exposes `pcb_tier` (`1..3`), `nanite_count` (`clamp(ceil(n^0.75), 1, 256)` P), `pcb_cooling` (`None`, `Distilled Water 2× OC`, `Super Coolant 4× OC` + `10 L/s` coolant & `sqrt(structures)` EU), `biochamber` `bool`, and `trace_size` (`50..200 µm`, default `100 µm`).
  - **D26 (A):** Nano Forge exposes `nanoforge_tier` (`1..4` Carbon..Eternity) + `magmatter_parallels` (`visible_if: nanoforge_tier == 4`, consuming sacrificial nanite + Molten Magmatter).
- **Phase 2 — Round 5 Confirmed (Standard/GT++/Mega Multiblocks, Assembly Line & Endgame):**
  - **Standard Defaults:** Exact `GT5-Unofficial-5.09.54.277` speed/EU/parallel modifiers across all GT++, GoodGenerator, BartWorks, TecTech, and Mega (`256` P) multiblocks; Component Assembly Line (`1..12` tier gating + over-tier `2×` speed steps); Space Elevator Miner/Pumping/Assembler modules (`mk 1..3`, module tier `1..5`).
  - **D27 (A):** Cap effective parallels by available power `floor(avail_eut / recipe_eut)` per `ParallelHelper.java` and expose optional `parallel_limit` (`int`, `0` = Auto [default]) in `panel` to mimic the in-game Parallel Controller / GUI cap.
  - **D28 (A):** Expose `aal_slices` (`1..4`, default `4`) on Advanced Assembly Line for exact TecTech slice pipeline timing, and `computation_per_s` (`2000` default) on Research Station to scale `gt.recipe.scanner` research duration (`total_computation / computation_per_s`).
  - **D29 (A):** Collapse Fusion Reactors into 1 `"Fusion Reactor"` (`fusion_mk` `1..5`, gated by startup EU & EU/t; `2×/2×` OC on Mk I–III, `4×/4×` OC on Mk IV–V) and 1 `"Compact Fusion Reactor"` (`compact_mk` `1..5`, `64 * (1 + extraPara)` P).
  - **D30 (A):** Expose `dtpf_discount_pct` (`0..50`, default `50%` steady-state) and `dtpf_convergence` (`bool`, default `false` → `4×` Perfect OC + proportional catalyst discount) on DTPF, consuming the matching tier Excited Catalyst (`1000 L/s` base).
  - **D31 (A):** Model Quantum Force Transformer with `qft_tier` (`1..4`), `qft_catalysts` (`1..6`), `qft_focus_slot` (`None`..`Output 6`, consuming Neptunium Plasma), and `qft_fermium_boost` (`bool`, consuming Fermium Plasma).
  - **D32 (A):** Model Purification Plant (`Waterline` Grades 1–8) with `waterline_success_pct` (`95%` default, or `100%` when `water_boost` `bool` consumes `15%` Grade *N* boost water) and `waterline_parallels`.
  - **D33 (A):** Model Forge of the Gods (`Godforge`) via Upgrade Stage Presets (`Ring 1 Base`, `Mid-Tree`, `3 Rings Maxed`, `Graviton Shards Maxed`, `Custom...`) + fuel type/rate controls, and Eye of Harmony (`EoH`) via its 3 Spacetime/Stabilisation/Time-Dilation Field Tiers (`0..8`) + `astral_arrays` (`0..8637`), computing exact success chance, Raw Stellar Plasma/Star Matter, power/fluid balance, and cycle time from `MTEEyeOfHarmony.java`.
- **Phase 2 — Round 6 Confirmed (Power Generation, Large/XL Turbines, Boilers, Heat Exchangers & Nuclear/Naquadah):**
  - **Standard Defaults:** Use active `2.9.2` Large Boilers (`15529..15532`), Large Turbines (`15524..15528`), XL Turbo Turbines (`15519..15523`), and Thermal Boiler (`15557`) rather than deprecated `*Legacy` classes; collapse singleblock generator families with `generator_tier` at exact per-tier efficiency; steady-state `100%` warmup; closed-loop return fluids on Steam/HP/SC/Plasma Turbines.
  - **D34 (A):** Expose switchable `power_mode` Project Global (`"Metric only"` [default], `"Resource (solver)"`, `"Both"`) with `eu` (`kind: "power"`, unit `"EU/t"`, `rate_invariant: true`), keeping consumer recipes clean by default while pure EU generators expose `EU` output and `"Resource (solver)"` / `"Both"` wires `EU/t` across all electric consumers.
  - **D35 (A):** Expose `engine_boost` (`bool` in `panel`, `default: true`, consuming exact `Lubricant` + `Oxygen`/`Liquid Oxygen`) on `LCE`, `ECE`, and `Large Semifluid Burner`, `ucfe_target_eff_pct` (`100..149%`, default `145%`) on `UCFE`, and `rocket_fuel_per_s` + `loh_boost` on `Large Rocket Engine`.
  - **D36 (A):** Parameterize Large & XL Turbines via a curated ~30-option `turbine_rotor` `option_set` (popular progression rotors across `Small`/`Normal`/`Large`/`Huge` + `"Custom Rotor Stats..."` `custom_opt_flow` & `custom_eff_pct`) and `turbine_fitting` (`Tight` [default] / `Loose`) at `100%` optimal flow (`16×` flow on XL + XL Plasma low-fuel efficiency cap).
  - **D37 (A + Rotor Lifetime Metric):** Keep `model_rotor_wear` off by default (`bool`, `default: false`) on Large/XL Turbines **and add a node metric (`rotor_lifetime`, in hours, `scale_by_machines: false`) showing expected rotor lifetime** before breakage on breakable rotors; expose `use_lava_filter` (`bool`, `default: true`, `1/3,000` `Lava Filter`/s) on mineral-producing `Thermal Boiler` recipes.
  - **D38 (A):** Keep the 4 distinct Large Boiler machines (`Bronze` `19,200 L/s` Steam, `Steel` `48,000 L/s` Steam, `Titanium` `64,000 L/s` SH Steam, `Tungstensteel` `256,000 L/s` SH Steam), consuming exact `Water` via `extra_ports`.
  - **D39 (A):** Emit both `"Superheated / Supercritical Steam"` (with `ehe_circuit` `1..24`, default `1` @ `100%` eff) and sub-threshold `"Normal Steam"` recipes for each Extreme Heat Exchanger hot fluid.
  - **D40 (A):** Model `Large Naquadah Reactor` (`lnr_coolant`, `lnr_excited_liquid`, `2,400 L/s` `Liquid Air`), `LFTR` (`4 × lftr_output_power` EU/t + `11/30 L/s` `U-233`), and `THTR`/`HTGR` (`reactor_fill_pct` default `100%` + `htgr_coolant` & `htgr_water` toggles).
- **Phase 2 — Round 7 Confirmed (CropsNH, Industrial Farm, EIG & Tree Growth Simulator):**
  - **Standard Defaults:** Exact `TileEntityCropSticks.java` nutrient (`5..55` unscaled / `25..275` scaled), growth tick (`256` ticks = `12.8 s`, `ceil(growthDuration / growthRate)`), and drop yield formulas; Seed Bags and Sub-Soil / Under-blocks attached to `recipe.setup`; `crop_nutrients` node metric (`0..275`, `scale_by_machines: false`); `EIGIC2Bucket` confirmed removed in `2.9.2`.
  - **D41 (A):** Emit 1 `"Grow: <Crop>"` recipe per harvestable CropsNH crop (~180 crops, excluding `Weed` and `Migrator`), shared across `["crop-manager", "industrial-farm"]` (`Crop Manager` default first per `D10`, except `MachineOnlyGrowthRequirement` crops which list `["industrial-farm"]` only and enforce `min_seed_bed_tier`).
  - **D42 (B):** Expose `crop_growth` (`1..31`), `crop_gain` (`1..31`), `crop_resistance` (`1..31`), and `crops_planted` (`1..max_capacity`), defaulting to maxed **`31 / 31 / 31`** stats (which never spread weeds in CropsNH because `Resistance >= Growth`) and **`crops_planted = 120`**.
  - **D43 (A):** Hybrid `crop_biome` `option_set` (4 direct tag/humidity match overrides at the top, defaulting to `"Optimal (2+ Liked Biome Tags, +140)"`, followed by real GTNH farming biomes that intersect their exact `BiomeDictionary` tags and `rainfall` with the crop's `likedBiomes`) + `sky_access` (`bool`, `default: true`).
  - **D44 (A):** Unified `"Crop Manager"` (`LV`–`UMV`, `+5% * tier` harvest rounds, `V[tier]/8` harvest EU + `V[tier]/32` tending EU) with `cm_hydration` (`Water` [default], `Distilled Water`, `None`), `cm_fertilizer` (`Liquid Fertilizer` [default], `Enriched Liquid Fertilizer`, `Fertilizer Item`, `None`), and `cm_weed_ex` (`Auto when Growth ≥ 24 & Res < Growth (Weed-EX 9000)` [default], `Weed-EX Can`, `Off`).
  - **D45 (A):** Full `"Industrial Farm"` (`MV`–`UXV` `seed_bed_tier`, `5 s` cycle, `VP[tier]` base EU/t, `(4*tier+7)^2` capacity, `+20% * tier` harvest rounds) with `if_hydration_fluid`, `if_fertilizer_fluid`, `if_env_units` (`0..2`), `if_fert_unit` (`0..1`), `if_harvest_units` (`0..2`), `if_growth_units` (`0..12`), and `if_oc_unit` (`0..1` at `ZPM`+ with `voltage_tier` & `hatch_amps`).
  - **D46 (B):** Defer the 4 CropsNH singleblock seed-lab machines (`Seed Generator`, `Crop Breeder`, `Crop Gene Extractor`, `Crop Synthesizer`) to v2+, keeping planted seeds as non-consumed `setup` items.
  - **D47 (A):** Include `Extreme Industrial Greenhouse` (`EV`+ for regular `IPlantable` non-CropsNH seeds, flowers, Melon/Pumpkin, Rainbow Cactus; `eig_seeds`, `eig_fertilize` `bool` default `true` [`5×`], auto `Weed-EX 9000` at `>= 1,000` seeds) and `Tree Growth Simulator` (`LV`+ sapling modes with tool selectors, defaulting to `Chainsaw 4×` for Logs).
- **Phase 2 — Round 8 Confirmed (Magic Mods, Vanilla/Early, Synthesized Drills, Void Miner & EEC):**
  - **Standard Defaults:** Vanilla Crafting (`1 s` nominal in `Crafting Table` + `Autocrafting Table`), Smelting across `["Electric Furnace", "Multi Smelter", "Steam Furnace", "Furnace"]` (`10 s`, `1/8` coal-equivalent), `Coke Oven`, `Bricked Blast Furnace`, and Avaritia `Extreme Crafting Table` (`138` recipes, `1 s`); separate `69` `essentia` (`kind: "essentia"`) from `6` primal `vis` (`kind: "vis"`) + `63` `Essentia Centrifuge` recipes; extract Botania, Blood Magic / Blood Arsenal, and `NewHorizonsCoreMod` + `WitcheryExtras` custom workstation recipes.
  - **D48 (A):** Curate `ASPECT_ENTRY` Essentia Smelting to ~2,500–4,000 practical sources covering all 69 aspects (deduplicated across OreDict/NBT), gated behind `show_essentia_smelting` (`false`).
  - **D49 (A):** Share Essentia Smelting across `["Large Essentia Smeltery", "Advanced Alchemical Furnace", "Alchemical Furnace"]`, parameterizing `Large Essentia Smeltery` with `les_length` (`3..7`), `essentia_cell_tier` (`Novice 1×`..`Master 8×` → `(len + 1) * 2^tier` P), `480 EU/t` `4×/4×` Perfect OC, and `perditio_vis_boost` (`0..50%`).
  - **D50 (A):** Model Botania `Mana` (`kind: "mana"`, with Generating Flora / Mana Fluxfield sources) and parameterize `"Blood Altar"` with `altar_tier` (`1..6`) + `speed_runes` (`0..184`, `+20%` LP rate/rune at Tier 2+).
  - **D51 (A):** Broaden `show_thaumcraft` (`D13`) into a single `show_magic` (`bool`, `default: true`) picker filter covering Thaumcraft, Botania, Blood Magic, and WitcheryExtras (keeping `show_essentia_smelting` `false` separate).
  - **D52 (A):** Unify `Ore Drilling Plant Mk I–IV` into 1 `"Ore Drilling Plant"` (`drill_mk` `1..4`: `MV..IV`, base `960/800/640/480` ticks `/ 2^tier`, `3 * 4^tier` EU/t, `2,000 L` `Drilling Fluid`/block, Fortune `3 + mk` + `2.5×` average macerated/crushed yield).
  - **D53 (B):** Split `"Fluid Drilling Rig"` (`Mk I–IV`, `MV..IV`, range `1/2/4/8`) and `"Infinite Oil/Fluid Drilling Rig"` (`UHV+`, range `8`, `(tier - 9) * 2 + 1` P) into 2 machines sharing Underground Fluid recipes and `base_chunk_yield` (default `250 L`) / `active_chunks` (`1..64`, default `1`).
  - **D54 (A):** Unify `Void Miner I–III` (`LuV/ZPM/UV`, `VP[tier]` EU/t, `0.5 s` cycle, `noble_gas_boost`: `None 1×`, `Neon 4×`, `Krypton 8×`, `Xenon 16×`, `Oganesson 64×` @ `2 L/s`), emitting 1 Dimension Void-Mining recipe per dimension weighted by `dropMap` probabilities.
  - **D55 (A):** Model `Extreme Entity Crusher (EEC)` across all `MOB_INFO` soul-vial mobs (`1,920 EU/t` base, `4×/4×` OC floored at `1 s` then `4×` output/XP scaling, `120 L` `Liquid XP`/op) with `eec_weapon_damage` (default `9`), `eec_looting` (`0..4`, default `4`), `eec_infernal` (`bool`, default `false`), and `eec_ritual_mode` (`bool`, default `false` → Well of Suffering `480 EU/t`, `20 s`, `5,000 L` Liquid XP + `Life Essence`).
- **Phase 2 — Round 9 Confirmed (Node Parameters, Project Globals, Metrics, Canvas UX, Sharding & Icon Plan):**
  - **Standard Defaults:** Clean player-facing UI copy (zero `.java`/line citations in labels/tooltips/messages); resource kinds `item`, `fluid` (`L`), `essentia`, `vis` (`cv/t`, `rate_invariant: true`), `mana` (`Mana`), `power` (`EU/t`, `rate_invariant: true`); subsystem metrics `computation` (`/s`), `rotor_lifetime` (`h`, `scale_by_machines: false`), and `crop_nutrients` (`scale_by_machines: false`); deterministic sharding across `game.json`, `machines.json`, `waivers.json`, `resources/*.json`, and `recipes/*.json`.
  - **D56 (A):** Default all node parameters to `"panel"`, placing at most 1 primary control on `"body"` (`voltage_tier` on tiered electric machines, `steam_tier` on dual-tier steam machines, `crops_planted` on Crop Manager / Industrial Farm).
  - **D57 (A):** Native `"EU/t"` (`display_scale: 1`) on both the `eu` power resource and the `power` metric (`Consumed` / `Generated`).
  - **D58 (A + `enable_pollution` default `false`) & D60 (B):** Add Project Global `enable_pollution` (`bool`, `default: false`) alongside the 5 core globals (`max_unlocked_tier`, `show_recycling`, `show_magic`, `show_essentia_smelting`, `power_mode`). When `enable_pollution` is `false` (default), hide both the `pollution` (`gibbl/s`) metric and the `muffler_tier` parameter (`visible_if: "global.enable_pollution && machine.pollutes_multi"`) so Node Properties stay uncluttered; when `true`, compute exact `Pollution.cfg` + `MTEHatchMuffler` (`LV 100%` .. `UHV+ 0%`, defaulting to `"Match Voltage Tier"`) emissions.
  - **D59 (A):** Include `buildings` metric (`label: "Whole Machines"`, `unit: ""`, `is_rate: false`, `display: ["tooltip", "totals"]`) computed as `ceil(max(0, node.machines - 1e-6))`.
  - **D61 (A):** Stage `<= 64×64` square PNGs into `.tmp_icons/minecraft/gtnh-2.9.2/` from `nesql-repository/image.zip` + `mod-src/` textures + GTNH Wiki `File:Aspect-<Name>.png` (`63` compound Thaumcraft aspects), waiving `V-W-1` in `template/waivers.json` strictly for text-only `option_sets`.

## 5. Formulas & Sources Table
*(To be populated during Stage 2B / Stage 2C as formulas are locked from `GT5-Unofficial-5.09.54.277` and `config/`.)*

| Profile / Entity | Equation | Authoritative Source (`GTNH 2.9.2` / `GT5u 5.09.54.277`) |
|---|---|---|
| *(Pending Stage 2B–2C)* | — | — |

## 6. Dependencies
- Planned: Python 3 standard library only (`json`, `hashlib`, `pathlib`, `re`, `shutil`, `struct`, `zipfile`). No third-party packages or `.venv/`.

## 7. Rerun Commands
*(To be finalized in Phase 4–5 once converter scripts are implemented.)*
```bash
# 1. Regenerate GameData v4 JSON + report.json (deterministic)
python3 converters/minecraft/convert/convert.py

# 2. Validate JSON & schema (CI / no-icons mode)
gamedata_tool validate packs/minecraft/gtnh-2.9.2 --no-icons --werror

# 3. Run hand-verified eval regression cases
gamedata_tool eval packs/minecraft/gtnh-2.9.2 --cases converters/minecraft/cases/gtnh-2.9.2

# 4. Measure entity counts and load timing (< 2 s Release budget)
gamedata_tool stats packs/minecraft/gtnh-2.9.2 --timing --repeat 5
```

## 8. Coverage, Skipped Records, Deferred Subsystems (v2+) & Open Issues
- *(Pending Phase 2 scope lock and Phase 4–5 `report.json` reconciliation.)*
