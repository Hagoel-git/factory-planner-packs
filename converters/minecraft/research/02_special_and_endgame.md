# GTNH 2.9.2 Research — Batch 2: Specialized Multiblocks, Assembly Line & Endgame

All equations, constants, tier bounds, and edge cases verified directly against local `raw/minecraft/GTNH-2.9.2/mod-src/GT5-Unofficial-5.09.54.277/` and `raw/minecraft/GTNH-2.9.2/config/GregTech/Pollution.cfg`.

---

## 1. Exothermic Hearth (`gt_exothermic_hearth`, extends `gt_coil_multi`) — `D21`

- **Source:** `gregtech/common/tileentities/machines/multi/MTEExothermicHearth.java`, `bartworks/common/configs/Configuration.java:L64`, `gregtech/api/util/GTUtility.java:L461–L465`.
- **Power & Tier Skips (`L267–L271`):**
  - `setAvailableVoltage(getMaxInputEu())`, `setAvailableAmperage(1)`, `setUnlimitedTierSkips()` (`allows_laser = true`, `amperage_oc = true`, `max_tier_skip = -1`).
  - Glass requires `>= UV` for lasers and `>= energy hatch tier` (`L476–L489`).
- **Heat Capacity (`L491–L494`):**
  - `heatingCapacity = coil.heat + 100 * (GTUtility.getTierExtended(getMaxInputEu()) - 2)`
  - `GTUtility.getTierExtended(l)` (`GTUtility.java:L461–L465`): `0` for `l <= 8`, else `(64 - numberOfLeadingZeros(l - 1) - 2) / 2` — i.e. `ceil(log_4(l / 8))` extending beyond MAX (`14`) when multi-amp/laser `avail_eut > V[14]`.
  - Uses full EBF heat mechanics: `setHeatOC(true)` (`floor(surplus / 1800)` `4×` Perfect OCs) and `setHeatDiscount(true)` (`0.95^floor(surplus / 900)`) (`L280–L283`).
- **Warmup Parallel Scaling & Blazing Pyrotheum (`L288–L291, L300–L335, L371–L373`, `Configuration.java:L64`):**
  - `megaMachinesMax = 256`, `MAX_PARALLEL_MULTIPLIER = 2.0`, `PYROTHEUM_DRAIN_BASE = 250` L/s.
  - `getMaxParallelRecipes() = floor(parallelModifier * 256)` (`256` cold at `1.0`, `512` fully warmed at `2.0` — default `2.0` per `D21`).
  - Heat-up takes `30` min without Pyrotheum (`6×` faster = `5` min with Pyrotheum). Once warmed up, Pyrotheum is optional (`isPyroSupplied`, default `false` per `D21`).
  - When `pyrotheum_supply == true`: drains `floor(250 * parallelModifier)` L/s (`500` L/s at `2.0` warmup) of `fluid-pyrotheum` (`TFFluids.fluidPyrotheum`, `L321–L324`).
- **Batch Mode & Pollution:** `supportsBatchMode() = true` (`L513`); `getPollutionPerSecond() = 400 * 256 = 102,400` gibbl/s (`L392–L397`, muffler-reduced via `muffler_tier`).

---

## 2. ExxonMobil Chemical Plant (`gt_chem_plant`, extends `gt_coil_multi`) — `D22`

- **Source:** `gtPlusPlus/xmod/gregtech/common/tileentities/machines/multi/production/chemplant/MTEChemicalPlant.java`, `gtPlusPlus/xmod/gregtech/registration/gregtech/GregtechAlgaeContent.java:L38–L52`, `gtPlusPlus/xmod/gregtech/api/metatileentity/implementations/base/GTPPMultiBlockBase.java:L861`.
- **Tiered Components:**
  - **Solid Casing (`mSolidCasingTier`, `0..7`, `GregtechAlgaeContent.java:L38–L52`):** `0` Bronze, `1` Steel, `2` Aluminium, `3` Stainless Steel, `4` Titanium, `5` Tungstensteel, `6` Laurenium, `7` Botmium. Recipe gate: `recipe.mSpecialValue <= mSolidCasingTier` (`L630–L632`).
  - **Pipe Casing (`mPipeCasingTier`, `1..4`, `L93, L127–L131, L536–L538`):** `1` Bronze (`2` P), `2` Steel (`4` P), `3` Titanium (`6` P), `4` Tungstensteel (`8` P) — `max_parallel = 2 * pipe_tier`.
  - **Heating Coil (`mCoilTier = checkCoil.getTier()`, `0..13`, `L444, L680`):** `speed_bonus = 2.0 / (1.0 + coil.tier)` (same as Pyrolyse Oven: Cupronickel `tier=0` -> `2.0×` dur, Kanthal `tier=1` -> `1.0×` dur, Nichrome `tier=2` -> `2/3×` dur, `+50%` speed per coil tier).
  - **Energy Hatches (`L445, L470–L497`):** Standard `MTEHatchEnergy` only (no exotic/laser hatches; `allows_laser = false`, `max_amps = 4`).
- **Catalyst Consumption & Empty Catalyst Carrier Loop (`L94, L96–L98, L598–L619, L665–L670`):**
  - `MAX_CATALYST_DURABILITY = 50`, `CATALYST_SAVE_PER_PIPE_TIER = 0.2`, `UNBREAKABLE_COIL_TIER = 10` (Awakened Draconium), `UNBREAKABLE_PIPE_TIER = 4` (Tungstensteel).
  - `is_damageable = (coil.tier < 10 || pipe_tier < 4)` (`L618`).
  - Each parallel crafted damages the catalyst with probability `1.2 - 0.2 * pipe_tier` (`1.0, 0.8, 0.6, 0.4`). Upon `50` damage, `1` catalyst is consumed and `1` `Empty Catalyst Carrier` (`GregtechItemList.EmptyCatalystCarrier`) is output (`L605–L607`).
  - Expected catalyst consumed per craft (on `port.is_catalyst == true`) & `item-empty-catalyst-carrier` output per craft:
    $$\text{catalyst\_consumed} = \begin{cases} \dfrac{1.2 - 0.2 \cdot \text{pipe\_tier}}{50} \cdot P_{\text{final}} & \text{if } \text{coil.tier} < 10 \lor \text{pipe\_tier} < 4 \\ 0 & \text{otherwise} \end{cases}$$
- **Batch Mode & Pollution:** `supportsBatchMode() = true` (`GTPPMultiBlockBase.java:L861`); pollution = `0` (no muffler hatch).

---

## 3. Precise Auto-Assembler MT-3662 (`gt_precise_assembler`, extends `gt_multiblock`) — `D23`

- **Source:** `goodgenerator/blocks/tileEntity/MTEPreciseAssembler.java`.
- **Unit Casing Tiers (`L145–L155, L208, L226, L359–L363`):**
  - `impreciseUnitCasing` (`casingTier = -1`, effective tier `0`): Assembler mode only (`16` P).
  - `preciseUnitCasing:0..3` (`casingTier = 0..3`, effective tier `1..4` = Mk I–IV): Precise mode up to `recipe.min_casing_tier <= tier`, Assembler mode `2^(4 + tier)` P (`32, 64, 128, 256` P).
- **Dual Modes (`recipe.is_precise`, `L207–L227`):**
  - **Precise Mode (`recipe.is_precise == true`):** `max_parallel = 1`, `dur_mod = 1.0`, requires `tier >= recipe.min_casing_tier` (`1..4`).
  - **Assembler Mode (`recipe.is_precise == false`):** `max_parallel = 2 ^ (4 + tier)` (`16..256`), `dur_mod = 0.5` (`2×` speed).
- **Power (`L139, L230–L242`):** Accepts `ExoticEnergy.or(Energy)` (`allows_laser = true`), single standard hatch = `1A`, else `getMaxInputAmps()`, `amperageOC = true`, **`setMaxTierSkips(0)`** (no tier skips; `recipe.eut <= v_hatch` required!).
- **Batch Mode & Pollution:** `supportsBatchMode() = true` (`L465`); `getPollutionPerSecond() = 780` gibbl/s (`L322–L324`, `pollutes_multi = true`).

---

## 4. Bacterial Vat (`gt_bacterial_vat`, extends `gt_multiblock`) — `D24`

- **Source:** `bartworks/common/tileentities/multis/MTEBioVat.java`, `bartworks/common/configs/Configuration.java:L67`.
- **Glass Tier Gate (`L264–L271`):** Requires `glassTier >= recipe.getMetadataOrDefault(GLASS, 0)` (auto-selected via `vat_glass_tier.allowed_if` or assumed met; glass does not cap energy hatches in `checkMachine`, `L368–L374`).
- **Output-Hatch Fill Efficiency Multiplier (`L238–L252, L318–L336`, `Configuration.java:L67`):**
  - `bioVatMaxParallelBonus = 1000`.
  - For stored fluid `x` and half-capacity `y = outputCapacity / 2`:
    $$\text{calcMod}(x) = \operatorname{clamp}\!\left(1,\; \left\lceil \frac{-y^{-1}(x - y)^2 + y}{y} \cdot 1000 \right\rceil,\; 1000\right), \quad \text{mult} = \text{calcMod}(x) + 1 \in [1, 1001]$$
  - At optimal 50% fill (`x = y`): `mult = 1001` (default per `D24`); empty/full: `mult = 1`; custom integer `1..1001`.
  - **Critical Scaling Rule (`L333–L334`):** `tRecipe.mFluidInputs[0].amount *= mult` and `tRecipe.mFluidOutputs[0].amount *= mult` ONLY. Item inputs/outputs and `recipe.mEUt` are NOT scaled by `mult` (only by standard batch/parallel `final_p`). Marked via `port.vat_scaled = true`.
- **Parallels, Power, Batch Mode & Pollution:** `max_parallel = 1`, standard `Energy` hatch (`allows_laser = false`, `max_amps = 4`), `supportsBatchMode() = true` (`L799`), pollution = `0`.

---

## 5. PCB Factory (`gt_pcb_factory`, extends `gt_multiblock`) — `D25`

- **Source:** `gregtech/common/tileentities/machines/multi/pcb/MTEPCBFactory.java`.
- **Structure Tier (`L424–L425`):** `pcb_tier` in `1..3`, requires `pcb_tier >= recipe.min_pcb_tier` (`PCBFactoryTierKey`).
- **Nanite Parallels (`L390–L412, L744`):**
  - T2 & T3 add Nanite Containment Bus (`nanite_count` `1..1626`, default `1`):
    $$P_{\max} = \begin{cases} \operatorname{clamp}(\lceil n^{0.75} \rceil, 1, 256) & \text{if } \text{pcb\_tier} \ge 2 \land \text{recipe.uses\_nanite\_bus} \\ 1 & \text{otherwise} \end{cases}$$
- **Cooling Upgrade & Overclocking (`L109, L446–L459, L478–L485, L499–L520`):**
  - `COOLANT_CONSUMED_PER_SEC = 10` L/s.
  - `none`: `noOverclock = true`, `0` coolant.
  - `distilled_water`: standard `2×` OC (`durationDecreasePerOC = 2.0`), consumes `10 L/s` `fluid-distilled-water`.
  - `super_coolant`: `4×` Perfect OC (`durationDecreasePerOC = 4.0`), consumes `10 L/s` `fluid-super-coolant`.
- **Biochamber & Structure EU Multiplier (`L414–L423, L433–L474`):**
  - `structures = 1 + (pcb_cooling != 'none' ? 1 : 0) + (biochamber ? 1 : 0)` (`1, 2, or 3`).
  - `eu_mod = sqrt(structures)` (`1.0`, `1.4142`, `1.7321`).
  - Bio-PCB recipes (`recipe.requires_biochamber == true`) require `biochamber == true`.
- **Trace Size / Roughness (`L473, L487–L489, L649–L653`):**
  - `trace_size` in `50..200` µm (default `100` µm).
  - `roughness = 100 / trace_size` (`2.0` at `50 µm`, `1.0` at `100 µm`, `0.5` at `200 µm`).
  - `dur_mod = roughness ^ 2` (`4.0×` at `50 µm`, `0.25×` at `200 µm`).
  - Output chance multiplier (`L473`): `setChanceMultiplier(roughness)` -> scales expected output linearly by `roughness` (in GT5u `ParallelHelper`, >100% chance yields guaranteed bonus stacks + remainder chance).
- **Power, Batch Mode & Pollution:** Accepts `Energy.or(ExoticEnergy)` (`L211, L232`, `allows_laser = true`), `supportsBatchMode() = true` (`L1087`), pollution = `0`.

---

## 6. Nano Forge (`gt_nanoforge`, extends `gt_multiblock`) — `D26`

- **Source:** `gregtech/common/tileentities/machines/multi/MTENanoForge.java`.
- **Tiers (`L507, L610–L640`):** `nanoforge_tier` in `1..4` (T1 Carbon, T2 Neutronium, T3 Cosmic Neutronium, T4 Eternity), requires `nanoforge_tier >= recipe.min_nanoforge_tier` (`recipe.mSpecialValue`).
- **T4 Magmatter Parallel Mechanic (`L433–L506, L529`):**
  - Available only at `nanoforge_tier == 4` (`magmatter_parallels >= 1`, default `1`).
  - When `magmatter_parallels > 1`:
    - Consumes `magmatter_per_p = 288 / (2 ^ (4 - recipe.min_nanoforge_tier))` L of Molten Magmatter (`fluid-molten-magmatter`) per parallel (`36` L T1, `72` L T2, `144` L T3, `288` L T4) -> `magmatter_per_p * final_p` L per craft (`L505–L506`).
    - Consumes `1` sacrificial output nanite (`recipe.mOutputs[0]`, `L500–L501`) per craft start, netting `max(0, port.amount * port.chance * final_p - 1)` on `port.index == 0`.
  - Duration bonus at T4 (`L529`): `dur_mod = 0.9999 ^ p_cap` (when `nanoforge_tier >= 4`, else `1.0`).
- **Overclocking (`L520–L530`):**
  - `oc_dur_div = 4.0` (Perfect OC) if `((tier < 4 || recipe_tier < 3) && tier > recipe_tier) || (recipe_tier == 3 && p_cap > 1)`, else `2.0`!
    - Note: A T4 Nano Forge running a T3 recipe gets `2×` OC at `1` parallel and `4×` Perfect OC when Magmatter parallels (`> 1`) are active.
- **Power, Batch Mode & Pollution:** `setAvailableVoltage(getMaxInputEu())`, `setAvailableAmperage(1)`, `setAmperageOC(false)`, `setUnlimitedTierSkips()` (`L535–L540`, `allows_laser = true`), `supportsBatchMode() = true` (`L846`), pollution = `0`.

---

## 7. Component Assembly Line (`gt_coal`, extends `gt_multiblock`) — `Round 4–5`

- **Source:** `goodgenerator/blocks/tileEntity/MTEComponentAssemblyLine.java`.
- **Casing Tier (`L145–L151, L262, L293–L304`):** `casingTier` `0..13` -> effective tier `casingTier + 1` in `1..14` (`LV..MAX`).
  - Gate: `coal_casing_tier >= recipe.min_casing_tier` (`recipe.mSpecialValue`, `L293`).
  - Speed bonus (`L302–L303`): `dur_mod = 2 ^ -(coal_casing_tier - recipe.min_casing_tier)` (`2×` speed per casing tier above recipe tier).
- **Power, Parallels, Batch Mode & Pollution:** `setAvailableVoltage(getMaxInputEu())`, `setAvailableAmperage(1)`, `setUnlimitedTierSkips()` (`L309–L313`, `allows_laser = true`), `max_parallel = 1`, `supportsBatchMode() = true` (`L359`), pollution = `0`.

---

## 8. Draconic Evolution Fusion Crafter (`gt_defc`, extends `gt_multiblock`) — `Round 4–5`

- **Source:** `kubatech/tileentity/gregtech/multiblock/MTEDEFusionCrafter.java`.
- **Casing Tier (`L121–L124, L228–L231`):** `defc_casing_tier` (`mTierCasing`) in `1..5` (T1 Wyvern, T2 Draconic, T3 Chaotic, T4 Awakened/Cosmic, T5 Transcendent). Gate: `defc_casing_tier >= recipe.min_casing_tier` (`DEFC_CASING_TIER`).
- **Over-Tier Perfect Overclocks (`L237–L244`):**
  - Sets `machineHeat = 1800 * (mTierCasing - recipetier)` (`recipeHeat = 0`), `setHeatOC(true)`, `setHeatDiscount(false)`.
  - Upgrades up to `heat_oc_cap = max(0, defc_casing_tier - recipe.min_casing_tier)` overclocks to `4×` Perfect OC with NO heat EU discount.
- **Power, Parallels, Batch Mode & Pollution:** Standard `Energy` hatch only (`L112`, `allows_laser = false`, `max_amps = 4`), `max_parallel = 1`, `supportsBatchMode() = true` (`L270`), pollution = `0`.

---

## 9. Space Elevator Modules (`gt_space_assembler`, `gt_space_miner`, `gt_space_pump`) — `Round 4–5`

- **Source:** `gtnhintergalactic/tile/multi/elevatormodules/TileEntityModuleAssembler.java`, `TileEntityModuleMiner.java`, `TileEntityModulePump.java`.
- **Space Assembler (`gt_space_assembler`, `TileEntityModuleAssembler.java:L157–L191, L301–L471`):**
  - Mk-I (`tier 1`, `UHV V[9]`, `4` P, `1.0×` speed), Mk-II (`tier 2`, `UIV V[11]`, `16` P, `1.5×` speed -> `dur_mod = 2/3`), Mk-III (`tier 3`, `UXV V[13]`, `64` P, `2.0×` speed -> `dur_mod = 0.5`).
  - Power: fixed `V[tTier]` at `amps = maxParallels` (`4, 16, 64`), `amperageOC = true`, `supportsBatchMode = true`.
- **Space Mining Module (`gt_space_miner`, `TileEntityModuleMiner.java:L89–L107, L534–L619, L680–L715, L789–L795, L963–L1155`):**
  - Mk-I (`tier 1`, `UV V[8]`, `2` P), Mk-II (`tier 2`, `UHV V[9]`, `4` P), Mk-III (`tier 3`, `UEV V[10]`, `8` P).
  - No overclocking: `eff_p = min(p_cap, floor(V[tTier] / recipe.eut))`; `eu_in = recipe.eut * eff_p`; `computation = ceil(recipe.computation * eff_p)` CWU/s (`L613–L615`).
  - Plasma tiers (`1..5`): `1` Helium (`825 L`), `2` Bismuth (`550 L`), `3` Radon (`375 L`), `4` Technetium (`250 L`), `5` Plutonium-241 (`150 L`) per parallel per craft (`L99–L107, L600, L681–L685`).
  - Overdrive (`1.0..2.0`, default `1.0`):
    - `dur_ticks = max(1, floor(recipe.time_raw * if(plasma > 0, max((1 - 0.1 * (plasma - 1)) / overdrive, 0.5), 1)))` (`L92, L789–L795`).
    - `bonus_chance = if(plasma > 0, min(floor(((plasma / 6) ^ 3) * 10000 * (2 - overdrive)), 7500) / 10000, 0)` (`L89, L695–L710`).
    - Expected stacks rolled per parallel (`L578–L579`): `recipe.min_size + (recipe.max_size - recipe.min_size) * bonus_chance`.
- **Space Pumping Module (`gt_space_pump`, `TileEntityModulePump.java:L60, L214–L268, L405–L638`):**
  - Mk-I (`tier 1`, `UHV`, `4` P, `1` recipe), Mk-II (`tier 2`, `UEV`, `4` P, `4` recipes), Mk-III (`tier 3`, `UXV`, `64` P, `4` recipes).
  - Fixed `ENERGY_CONSUMPTION = VP[9] = 1,966,080` EU/t per parallel (`L60, L256`), `mMaxProgresstime = 20 * batchSize` (`L266`), output `fluid.amount * parallels * batchSize` -> steady-state rate is invariant to `batchSize`: `20` ticks (`1 s`) cycle, `eu_in = 1,966,080 * eff_p`, `output_amount = port.amount * eff_p`.

---

## 10. Advanced Assembly Line (`gt_aal`) & Research Station (`gt_research_station`) — `D28`

- **Advanced Assembly Line (`ggfab/mte/MTEAdvAssLine.java`):**
  - `inputVoltage = min(hatch.maxEUInput)`, `inputEUt = sum(hatch.maxEUInput * hatch.maxWorkingAmperesIn)` (`L510–L514`, accepts `Energy` & `ExoticEnergy` / Laser).
  - Recipe has `S = recipe.aal_slices` (`recipe.mInputs.length`, `1..16`) item slices. Requires `recipe.eut <= inputVoltage` (`L714`) and `S * recipe.eut <= inputEUt` (`L720`).
  - Per-slice OverclockCalculator (`L728–L737`; `OverclockCalculator.java:L387, L447`):
    - `slice_eut = floor(inputEUt / S)`
    - `max_reg_oc = getTier(inputVoltage) - getTier(recipe.eut)`
    - Uses exact Laser OC (`4.0 + 0.3 * k` penalty, `L734`)!
    - `durationUnderOneTickSupplier` sets the base duration of `OverclockCalculator` directly to `dur_slice_raw = recipe.time_raw / S` (`L731`, `OverclockCalculator.java:L387, L447`), so `dur_slice = max(1, floor(dur_slice_raw / 2^oc))` and `subtick_mult = ceil(2^oc / dur_slice_raw)` when sub-1-tick (`L737`).
    - Batch mode (`L740, L788–L796`): when `dur_slice < 128`, `batch_mult = floor(128 / dur_slice)`, `final_p = subtick_mult * batch_mult`, `dur_slice_final = dur_slice * batch_mult`, `mMaxProgresstime = dur_slice_final * S`.
  - **Steady-State Pipeline Throughput (`L568–L596, L992–L1028`):**
    - With `W = active_slices` (`0` = Auto = `S`, or user-specified `1..16` capped to `S`; note `D28` initially cited `1..4`, expanded to `0..16` with `0 = Auto = recipe.aal_slices` to match `MTEAdvAssLine.java:L731, L796` across all 4–16 slice recipes!), `W` slices work concurrently drawing `eu_in = W * slice_base_eut` (`L595`) and completing `final_p` crafts every `dur_slice_final * S / W` ticks (at full pipeline `W = S`: `1` batch every `dur_slice_final` ticks at `S * slice_base_eut` EU/t!).
  - Standard `MTEAssemblyLine` (`MTEAssemblyLine.java:L212–L335`) uses `gt_multiblock` (`max_parallel = 1`, `allows_laser = false`, `max_amps = 4`, `max_tier_skip = 1`).
- **Research Station (`tectech/thing/metaTileEntity/multi/MTEResearchStation.java`, `tectech/recipe/ResearchStationFrontend.java`):**
  - Consumes `eAvailableData` (`computation_per_s`, default `2000` CWU/s per `D28`) every tick against `computationRequired` (`L420–L435`).
  - **Research Station recipes (`!recipe.is_scanner_research`, `L596–L602`, `ResearchStationFrontend.java:L50–L65`):**
    - `total_computation_ticks = recipe.computation * 20` (where `recipe.computation = mDuration` from `tt.recipe.research`).
    - Requires `computation_per_s >= recipe.min_computation_per_s`.
    - `eu_in = recipe.eut * recipe.amperage`.
  - **Scanner recipes in Research Station (`recipe.is_scanner_research == true`, `L529–L564`):**
    - `total_computation_ticks = recipe.time_raw * (2 ^ max(0, vtier_r - 1))` (`L557`).
    - `eu_in = max(recipe.eut, 491520)` (`TierEU.RECIPE_UV`, `L563`), `min_computation_per_s = 1`.
  - `dur_ticks = max(1, ceil(total_computation_ticks / computation_per_s))`; `metrics.computation` enabled with `per_machine = computation_per_s`.

---

## 11. Fusion Reactor (`gt_fusion`) & Compact Fusion Reactor (`gt_compact_fusion`) — `D29`

- **Source:** `gregtech/common/tileentities/machines/multi/MTEFusionComputer.java`, `MTEFusionComputer1..3.java`, `gtPlusPlus/.../MTEAdvFusionMk4..5.java`, `goodgenerator/blocks/tileEntity/base/MTELargeFusionComputer.java`, `MTELargeFusionComputer1..5.java`, `gregtech/api/objects/overclockdescriber/FusionOverclockDescriber.java`, `gregtech/api/util/AdvancedFusionOverclockDescriber.java`, `gregtech/nei/formatter/FusionSpecialValueFormatter.java`, `gregtech/api/util/OverclockCalculator.java:L395–L437, L524–L536`.
- **Tier Table:**
  | Mk | Voltage Tier (`tier()`) | `V[tier]` (EU/t) | Startup Cap (EU) | OC (`EU / Dur`) | Compact `extraPara(start)` | Compact `avail_amps` |
  |---|---|---|---|---|---|---|
  | Mk I | `6` (LuV) | `32,768` | `160,000,000` | `2× / 2×` | `1` | `64` |
  | Mk II | `7` (ZPM) | `131,072` | `320,000,000` | `2× / 2×` | `<160M ? 2 : 1` | `128` |
  | Mk III | `8` (UV) | `524,288` | `640,000,000` | `2× / 2×` | `<160M ? 3 : (<320M ? 2 : 1)` | `192` |
  | Mk IV | `9` (UHV) | `2,097,152` | `5,120,000,000` | `4× / 4×` | `<160M ? 4 : ... : 1` | `256` |
  | Mk V | `10` (UEV) | `8,388,608` | `20,480,000,000` | `4× / 4×` | `<160M ? 5 : ... (<5.12B ? 2 : 1)` | `320` |
- **Recipe Mk (`FusionSpecialValueFormatter.java:L34–L60`):**
  - `recipe_mk = max(t_startup, t_volt)` using inclusive `<=` thresholds (`160M, 320M, 640M, 5.12B` and `V[6..9]`).
  - Note strict `<` in `extraPara(startEnergy)` (`MTELargeFusionComputer2..5.java:L87, L115–L121`): e.g. `160M` on Mk II gives `extraPara = 1`, whereas `150M` gives `extraPara = 2`.
- **Standard Fusion (`gt_fusion`):** `max_parallel = 1`, `supportsBatchMode = false`, `amperageOC = false`, `max_oc = max(0, mk - recipe_mk)`, `tiers_above = floor(log_4(V[tier] / max(recipe.eut, 32)))`, `oc = max(0, min(max_oc, min(tiers_above, tier - vtier_r)))`, `eu_in = ceil(recipe.eut * (oc_mult ^ oc))`, `dur_ticks = max(1, floor(recipe.time_raw / (oc_mult ^ oc)))` (`oc_mult = if(mk >= 4, 4, 2)`).
- **Compact Fusion (`gt_compact_fusion`):** `max_p_machine = 64 * extra_para` (`L266, L508`), `avail_eut = V[tier] * 64 * mk` (`L418, L531–L532`), `amperageOC = true`, `max_oc = max(0, mk - recipe_mk)`, sub-tick parallel scaling, `supportsBatchMode() = true` (`L621`), `parallel_limit` (`0 = Auto`).

---

## 12. Dimensionally Transcendent Plasma Forge (`gt_dtpf`, extends `gt_coil_multi`) — `D30`

- **Source:** `gregtech/common/tileentities/machines/multi/MTEPlasmaForge.java`.
- **Heat (`L714–L734, L822`):** `mHeatingCapacity = coil.heat` (NO voltage heat bonus, NO heat OC, NO heat EU discount — strictly temperature gate `coil.heat >= recipe.coil_heat`).
- **Catalyst Fuel Discount (`L104, L751, L881–L887`):** `discount = 1 - dtpf_discount_pct / 100` (`dtpf_discount_pct` `0..50`, default `50%` -> `discount = 0.5`).
- **Convergence (`L113–L137, L718–L720, L746–L782, L833–L835, L893–L933`):**
  - Active iff `dtpf_convergence && dtpf_discount_pct == 50` (`L834`).
  - Enables `4×/4×` Perfect OC (`L719`) and consumes extra Excited Catalyst proportional to the energy saved between regular and perfect OC:
    - `oc_conv = max(0, floor(log_4(avail_eut / recipe.eut)))` (`L897`)
    - `extra_power = ((2 ^ oc_conv) - 1) * (recipe.eut * 4 ^ oc_conv) * (recipe.time_raw / 4 ^ oc_conv) = ((2 ^ oc_conv) - 1) * recipe.eut * recipe.time_raw` (`L898–L901` — note `4^oc` cancels algebraically, computed via `floor` in Java).
    - `extra_cat = floor(extra_power / fuel_energy_per_l)` (`L902–L903`).
    - **Excited Catalyst Energy & Residue Table (`L113–L137`):**
      - `1` Crude (`ExcitedDTCC`): `14,514,983` EU/L, DTR ratio `0.125`
      - `2` Prosaic (`ExcitedDTPC`): `66,768,460` EU/L, DTR ratio `0.25`
      - `3` Resplendent (`ExcitedDTRC`): `269,326,451` EU/L, DTR ratio `0.5`
      - `4` Exotic (`ExcitedDTEC`): `1,073,007,393` EU/L, DTR ratio `1.0`
      - `5` Stellar (`ExcitedDTSC`): `4,276,767,521` EU/L, DTR ratio `2.0`
    - On recipes with a built-in catalyst port (`port.is_dtpf_catalyst == true`): input amount = `round((port.amount + extra_cat) * discount) * final_p`; on DTR output port (`port.is_dtpf_residue == true`): output amount = `(port.amount + floor(extra_cat * dtr_ratio)) * final_p` (`L751, L924–L932`).
    - On catalyst-free recipes (`recipe.dtpf_catalyst_tier == 0`) with Convergence active (`L757–L781`): adds `floor(extra_cat / 2) * final_p` L of selected catalyst (`dtpf_fallback_catalyst`) and `floor(extra_cat * dtr_ratio) * final_p` L of `fluid-dtr` via `extra_ports`.
- **Power, Batch Mode & Pollution:** `setUnlimitedTierSkips()` (`L735`), allows laser (`L798`), `max_parallel = 1`, `supportsBatchMode() = true` (`L1062`), pollution = `0`.

---

## 13. Quantum Force Transformer (`gt_qft`, extends `gt_multiblock`) — `D31`

- **Source:** `gtPlusPlus/xmod/gregtech/common/tileentities/machines/multi/production/MTEQuantumForceTransformer.java`.
- **Tiers & Catalysts (`L275–L328, L349, L367–L376`):** `qft_tier` in `1..4` (`allowed_if: "option.t >= recipe.min_qft_tier"`), `qft_catalysts` (`1..6`, default `1`, sets `max_p_machine = qft_catalysts`).
- **Output Chances (`L558–L618`):**
  - Let `N = recipe.output_count`, `base = floor(10000 / N)`, `diff = qft_tier - recipe.min_qft_tier` (`0..3`), `do_nep = (qft_focus_slot >= 0 && qft_focus_slot < N)`, `is_focused = (port.qft_out_index == qft_focus_slot)`.
  - Step 1 (Neptunium Plasma focus):
    - `diff == 0`: focused `base + floor(base / 2) * (N - 1)`, other `floor(base / 2)`.
    - `diff == 1`: focused `base + floor(base * 3 / 4) * (N - 1)`, other `floor(base / 4)`.
    - `diff >= 2`: focused `10000`, other `0`.
  - Step 2 (Fermium Plasma boost, if `qft_fermium_boost`):
    - `diff == 0`: `c += floor((10000 - c) / 4)`
    - `diff == 1`: `c += floor((10000 - c) / 3)`
    - `diff >= 2`: `c += floor((10000 - c) / 2)`
  - Expected output = `port.amount * (c / 10000) * final_p`.
- **Plasma Consumption (`L99, L505–L535`):** `PLASMA_PER_FOCUS_TIER = 4`. Every second: `floor(qft_tier * 4 * sqrt(calc_p))` L/s of `fluid-plasma-neptunium` (when `do_nep`) and/or `fluid-plasma-fermium` (when `qft_fermium_boost`).
- **Power, Batch Mode & Pollution:** `setUnlimitedTierSkips()` (`L494`), `allows_laser = true`, `supportsBatchMode() = true` (`L821`), pollution = `0`.

---

## 14. Purification Plant / Waterline (`gt_waterline`, extends `gt_base`) — `D32`

- **Source:** `gregtech/common/tileentities/machines/multi/purification/MTEPurificationPlant.java`, `MTEPurificationUnitBase.java`, and all 8 `MTEPurificationUnit*.java` classes.
- **Cycle Time (`MTEPurificationPlant.java:L80`):** Fixed `CYCLE_TIME_TICKS = 120 * 20 = 2400` ticks (`120 s`).
- **Water Boost Correction vs `D32` Note (`MTEPurificationUnitBase.java:L59–L65, L262–L270, L291–L296`):**
  - Exact GTNH 2.9.2 constants: **`WATER_BOOST_NEEDED_FLUID = 0.1f` (`10%` of Grade *N* output water)** grants **`WATER_BOOST_BONUS_CHANCE = 0.15f` (`+15%` additive success chance, capped at `100%`)**! (Note: `D32` had `15%` boost fluid mentally swapped with `+15%` chance; the template implements the exact Java constants `10%` fluid / `+15%` chance.)
- **Parallel Scaling (`L115, L234, L314–L323, L354–L362, L473–L475`):**
  - `waterline_parallels` (`int`, `1..64`, default `1`): scales primary water input (`port.is_water_io == true`), all fluid outputs (`port.kind == 'fluid'`), and power (`base_eut * parallels`). Non-water reagents/catalysts do NOT scale with parallels (`L318–L320`).
  - Net Grade *N* output water (`port.is_water_out == true`): `max(0, port.amount * parallels * eff_chance - if(water_boost, round(port.amount * 0.1 * parallels), 0))` (steady-state netting avoids a solver self-loop on Grade *N* water while matching exact net production).
- **Base Power per Parallel (Grades 1–8):**
  - G1 Clarifier (`MTEPurificationUnitClarifier.java:L126–L133`): `30,720` EU/t (LuV)
  - G2 Ozonation (`MTEPurificationUnitOzonation.java:L240–L256`): `30,720` EU/t (LuV)
  - G3 Flocculation (`MTEPurificationUnitFlocculation.java:L371–L378`): `122,880` EU/t (ZPM)
  - G4 pH Adjustment (`MTEPurificationUnitPhAdjustment.java:L456–L463`): `122,880` EU/t (ZPM)
  - G5 Plasma Heater (`MTEPurificationUnitPlasmaHeater.java:L444–L451`): `491,520` EU/t (UV)
  - G6 UV Treatment (`MTEPurificationUnitUVTreatment.java:L345–L352`): `491,520` EU/t (UV)
  - G7 Degasser (`MTEPurificationUnitDegasser.java:L526–L533`): `1,966,080` EU/t (UHV)
  - G8 Baryonic Perfection (`MTEPurificationUnitBaryonicPerfection.java:L497–L504`): `7,864,320` EU/t (UEV)

---

## 15. Forge of the Gods / Godforge (`gt_godforge`, extends `gt_base`) — `D33`

- **Source:** `tectech/thing/metaTileEntity/multi/godforge/util/GodforgeMath.java`, `ForgeOfGodsData.java`, `MTEForgeOfGods.java`, `MTEBaseModule.java`, `MTESmeltingModule.java`, `MTEMoltenModule.java`, `MTEPlasmaModule.java`, `MTEExoticModule.java`, `ForgeOfGodsUpgrade.java`.
- **4 Module Types (`machine.godforge_module`):**
  - `smelting` (base `1024` P, heat OC & discount), `molten` (base `512` P, heat OC & discount), `plasma` (base `512` P, no heat OC, gated by `fog_plasma_tier` `0..2` & `fog_multistep`), `exotic` (base `64` P, no heat OC, square-root bonuses only with `PA` upgrade).
- **Exact Module Formulas (`GodforgeMath.java:L21–L300`, `MTEBaseModule.java:L208–L210, L278–L280, L344–L346`):**
  - Effective fuel factor (`L67–L73`): `eff_f = if(F <= 43, F, 43 + floor((F - 43) ^ 0.4))`.
  - Heat (`L79–L114`):
    - `recipe_heat = 12601 + floor(log(F) / log(log_base) * 1000)` where `log_base = if(has_sefcp, if(is_smelting, 1.12, 1.18), 1.5)`.
    - `oc_heat`: with `NDPE`, `if(recipe_heat > 30000, floor(30000 + (recipe_heat - 30000) ^ if(is_smelting, 0.85, 0.8)), recipe_heat)`; else with `CNTI`, `min(recipe_heat, 30000)`; else `min(recipe_heat, 15000)`.
  - Max parallels (`L146–L217`):
    - `is_ms = (is_molten || (is_smelting && has_dop))`
    - `node53 = if(has_ctcdd, 2, 1)`
    - `f_mult = if(has_sa, (1 + eff_f / 15) * if(has_tct, if(is_ms, 3, 2), 1), 1)`
    - `h_mult = if(has_epec, 1 + recipe_heat / if(is_ms, 15000, 25000), 1)`
    - `u_mult = if(has_pos, 1 + active_upgrades / if(is_ms, 5, 8), 1)`
    - `bonuses = node53 * f_mult * h_mult * u_mult`; on Exotic: `if(has_pa, sqrt(bonuses), 1)`.
    - `max_p = floor(base_p * bonuses)`.
  - Speed bonus (`dur_mod`, `L116–L140`):
    - `dur_mod = if(has_igcc, recipe_heat ^ -0.01, 1) / if(has_dor, max_p ^ if(is_plasma, 0.02, 0.012), 1)` (on Exotic: `if(has_pa, sqrt(dur_mod), 1)`).
  - Energy discount (`eu_mod`, `L219–L248`):
    - `rec_disc = if(has_rec, 1 - (1 - 1.05 ^ (-0.05 * max_batt)) / 20, 1)` (with `max_batt = 100` base -> `0.98917`, maxed -> `0.95`).
    - `imkg_disc = if(has_imkg, if(is_plasma, 0.85, 0.90), 1)` (at optimal 50% fill).
    - `eu_mod = rec_disc * imkg_disc` (on Exotic: `if(has_pa, sqrt(eu_mod), 1)`).
  - Processing voltage (`L254–L267`): `proc_v = (2e9 + if(has_giss, eff_f * 1e8, 0)) * if(has_ngms, 4 ^ rings, 1)`.
  - Overclock duration divisor (`L279–L292`): `oc_dur_div = if(has_ggebe, if(is_plasma, 4 - 25000 / recipe_heat, if(is_exotic, if(has_pa, 2.0225, 2), 2.15)), 2)`.
  - Heat discount base (`MTEBaseModule.java:L208–L210`): `if(has_imkg, 0.92, 0.95)`.
  - Parallels are never power-capped (`setAvailableVoltage(Long.MAX_VALUE)`, `setAvailableAmperage(Integer.MAX_VALUE)`), and each parallel receives `proc_v` for overclocking (`MTESmeltingModule.java:L124, L137–L140`). `supportsBatchMode() = true`.
- **Star Fuel Consumption (`GodforgeMath.java:L21–L35`, `MTEForgeOfGods.java:L270–L276, L374, L498–L506`):**
  - Drained every `5 s` (`5 * calculateFuelConsumption`), so rate per second = `calculateFuelConsumption(data)`:
    - `0` Dimensionally Transcendent Residue (`fluid-dtr`): `F * 300 * (1.15 ^ F) * stem` L/s (`F <= 70` / `72` with STEM)
    - `1` Raw Star Matter (`fluid-raw-star-matter`): `F * 2 * (1.08 ^ F) * stem` L/s (`F <= 181` / `184` with STEM)
    - `2` Molten MHDCSM (`fluid-molten-mhdcsm`): `F / 25 * stem` L/s
    - `stem = if(has_stem, 0.8, 1.0)`.
- **Total Upgrades (`ForgeOfGodsUpgrade.java:L24–L62, L260`):** `31` total upgrades (`3` mutually exclusive split upgrades `SEFCP`, `TCT`, `GGEBE` -> `29` max before `CD` Graviton Shard split unlock, `31` max with `CD`).

---

## 16. Eye of Harmony (`gt_eoh`, extends `gt_base`) — `D33`

- **Source:** `tectech/thing/metaTileEntity/multi/MTEEyeOfHarmony.java`, `tectech/recipe/EyeOfHarmonyRecipe.java`.
- **Field Tiers (`L114–L116, L728–L777`):** 3 tiered fields (`0..8`, Crude..Transcendent):
  - `eoh_spacetime_tier` (`>= recipe.min_spacetime_tier`, `L1160`), `eoh_time_dilation_tier`, `eoh_stabilisation_tier`.
- **Astral Arrays & Parallel Scaling (`L122–L131, L1123–L1132`):**
  - `astral_arrays` in `0..8637` (default `0`).
  - `p_exp = if(astral_arrays > 0, floor(log(8 * min(astral_arrays, 8637)) / log(1.7)), 0)` (`3..21`).
  - `p = if(astral_arrays > 0, 2 ^ p_exp, 1)` (`1` or `8..2,097,152`).
- **Overclock Circuit (`L1104–L1111, L846, L1176`):** `eoh_overclock_circuit` in `0..24` (default `0`): `2 ^ -c` duration, `4 ^ c` startup EU.
- **Process Time (`L118, L833–L848`):**
  - `dur_ticks = max(1, floor(recipe.time_raw * (2 ^ -time_tier) * (0.97 ^ (spacetime_tier - recipe.min_spacetime_tier)) * (2 ^ -circuit)))`.
- **Success Chance & Yield (assuming exact fluid supply, zero overflow penalty, `L119–L121, L804–L831`):**
  - `success_chance = clamp(recipe.eoh_base_chance - 0.0925 * time_tier + 0.05 * stab_tier, 0, 1)`.
  - `yield_mult = clamp(1 - 0.05 * stab_tier, 0, 1)`.
  - Expected outputs (`L1241–L1252`): `port.amount * port.chance * yield_mult * p * success_chance`.
  - Failure Molten Spacetime output (`L107–L108, L1303–L1310`): `success_chance * 14400 * (2 ^ (recipe.eoh_rocket_tier + 1)) * p * (1 - success_chance)` L of `fluid-molten-spacetime` when `0 < success_chance < 1`.
- **Fluid Inputs (`L1097–L1099, L1135–L1152, L1219–L1224`):**
  - When `p == 1` (`astral_arrays == 0`): `recipe.eoh_hydrogen` L `fluid-hydrogen` + `recipe.eoh_helium` L `fluid-helium`.
  - When `p > 1` (`astral_arrays > 0`): `recipe.eoh_helium * (12.4 / 1_000_000) * p` L `fluid-raw-star-matter` (replaces Hydrogen & Helium).
- **Power Balance (`L125–L129, L1166–L1188, L1364`):**
  - `power_mult = if(p > 1, max(1, 2.3 ^ p_exp), 1)`.
  - `out_penalty = (8 - stab_tier) * 0.05`.
  - `eu_out_total = floor(recipe.eoh_eu_output * (1 - out_penalty)) * if(p > 1, power_mult / 20.7, 1)`.
  - `eu_in_total = recipe.eoh_eu_start * (4 ^ circuit) * if(p > 1, power_mult * 1.63 / 20.7, 1)`.
  - Net average EU/t over `dur_ticks`: `net_eut = (eu_in_total - eu_out_total) / dur_ticks`; `eu_in = max(0, net_eut)`, `eu_out = max(0, -net_eut)`.
