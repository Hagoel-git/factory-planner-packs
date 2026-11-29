# Research 01 — Core GT5u Tiers, Overclocking, Parallels, Steam, Heating Coils & Pollution

- **Target Version:** GTNH `2.9.2` (`GT5-Unofficial-5.09.54.277`, `config/GregTech/Pollution.cfg`)
- **Scope:** Batch 1 Foundation (`gt_base`) + `gt_singleblock`, `gt_steam`, `gt_multiblock`, `gt_coil_multi`.
- **Verification Rule:** Every constant, rounding rule, and equation below was read directly from `raw/minecraft/GTNH-2.9.2/`.

---

## 1. Voltage Tiers (`GTValues.java`)

Source: `raw/minecraft/GTNH-2.9.2/mod-src/GT5-Unofficial-5.09.54.277/src/main/java/gregtech/api/enums/GTValues.java` (`L92–L150`) and `gregtech/api/util/GTUtility.java` (`L443–L453`).

- `V[0..14]` (full tier voltage, EU/t):
  - `0: ULV = 8`, `1: LV = 32`, `2: MV = 128`, `3: HV = 512`, `4: EV = 2,048`, `5: IV = 8,192`, `6: LuV = 32,768`, `7: ZPM = 131,072`, `8: UV = 524,288`, `9: UHV = 2,097,152`, `10: UEV = 8,388,608`, `11: UIV = 33,554,432`, `12: UMV = 134,217,728`, `13: UXV = 536,870,912`, `14: MAX = 2,147,483,640` (`Integer.MAX_VALUE - 7`).
- `VP[t] = floor(V[t] * 30 / 32)` (`GTValues.java:L102–L108`):
  - `0: 7`, `1: 30`, `2: 120`, `3: 480`, `4: 1,920`, `5: 7,680`, `6: 30,720`, `7: 122,880`, `8: 491,520`, `9: 1,966,080`, `10: 7,864,320`, `11: 31,457,280`, `12: 125,829,120`, `13: 503,316,480`, `14: 2,013,265,912`.
- `GTUtility.getTier(l)` (`GTUtility.java:L443–L453`):
  - `0` if `l <= 8`; `t` if `V[t - 1] < l <= V[t]`; `15` if `l > V[14]`.
- `GTUtility.log4(long a)` (`GTUtility.java:L3672–L3675`): `0` if `a <= 1`, else `floor(log_4(a))`.
- `GTUtility.log4ceil(long a)` (`GTUtility.java:L3648–L3651, L3680`): `0` if `a <= 1`, else `ceil(log_4(a))`.

---

## 2. Core Overclocking (`OverclockCalculator.java`)

Source: `raw/minecraft/GTNH-2.9.2/mod-src/GT5-Unofficial-5.09.54.277/src/main/java/gregtech/api/util/OverclockCalculator.java` (`L10–L87`, `L289–L536`).

### 2.1 Constants & Defaults
- `eutIncreasePerOC = 4` (`L33`), `durationDecreasePerOC = 2` (imperfect, `L35`) or `4` (`enablePerfectOC()`, `L135–L138`).
- `durationDecreasePerHeatOC = 4` (`L57`).
- `HEAT_DISCOUNT_THRESHOLD = 900` (`L84`), `DEFAULT_HEAT_DISCOUNT_EXPONENT = 0.95` (`L63`).
- `HEAT_OVERCLOCK_THRESHOLD = 1800` (`L86`).
- `maxTierSkip = 1` (`L23`, `ProcessingLogic.java:L53`): `getMaxAllowedRecipeEUt(machineVoltage, maxTierSkip) = floor(machineVoltage * 4^maxTierSkip)` (`L325–L328`), or `Long.MAX_VALUE` when `setUnlimitedTierSkips()` (`L203–L206`, `L326`).

### 2.2 Power Tier Comparison (`getTiersAbove`, `L524–L536`)
- Treats ULV (`< 32`) as LV (`32`):
  - If `power < compareBase`: returns `-1`.
  - Otherwise: `floor(log_4(power / max(compareBase, 32)))` (scaled by `100` in Java to avoid FP drift).

### 2.3 Heat Discount (`L354–L361`)
- `heatSurplus = max(0, machineHeat - recipeHeat)`
- `heatDiscountMultiplier = heatDiscount ? 0.95 ^ floor(heatSurplus / 900) : 1.0`

### 2.4 Standard & Heat Overclock (`calculateOverclock`, `L385–L437`)
- `baseDuration = duration * durationModifier` (`L387–L388`).
- `recipePower = recipeEUt * parallel * eutModifier * heatDiscountMultiplier` (`L394`).
- `machinePower = machineVoltage * (amperageOC ? machineAmperage : min(machineAmperage, parallel))` (`L395`).
- If `noOverclock`:
  - `calculatedConsumption = ceil(recipePower)` (`L400`)
  - `calculatedDuration = ceil(baseDuration)` (`L401`)
- Else (non-laser):
  - `tiersAbove = getTiersAbove(machinePower, recipePower)` (`L396`)
  - `overclocks = min(maxOverclocks, tiersAbove)` (`L416`)
  - If `!amperageOC`:
    - `voltageTierMachine = max(log4ceil(floor(machineVoltage / 8)), 1)` (`L420`)
    - `voltageTierRecipe = max(log4ceil(floor(recipeEUt / 8)), 1)` (`L421`)
    - `overclocks = min(overclocks, voltageTierMachine - voltageTierRecipe)` (`L422`)
  - `overclocks = max(overclocks, 0)` (`L426`)
  - `heatOverclocks = min(heatOC ? floor(heatSurplus / 1800) : 0, overclocks)` (`L429`)
  - `regularOverclocks = overclocks - heatOverclocks` (`L430`)
  - `calculatedConsumption = ceil(recipePower * eutIncreasePerOC ^ overclocks)` (`L433`)
  - `calculatedDuration = max(1, floor(baseDuration / (4 ^ heatOverclocks * durationDecreasePerOC ^ regularOverclocks)))` (`L434–L436`, Java `(int)` truncation).

### 2.5 Laser Overclock (`calculateLaserOCs`, `L363–L383`, `L406–L413`, `L462–L475`)
- Used explicitly when `.setLaserOC(true)` (e.g., `MTEAdvAssLine.java:L734`; standard `MTEMultiBlockBase` with laser hatches uses standard `amperageOC = true`, `laserOC = false`).
- `powForTiers = max(recipePower, 32)` (`L364`).
- `regularOCs = clamp(floor(log_4(machinePower / powForTiers)), 0, maxRegularOverclocks)` (`L366–L367`).
- `eutOverclock = recipePower * 4 ^ regularOCs` (`L372`).
- Each subsequent laser OC `k = 1, 2, ...` multiplies `eutOverclock` by `(eutIncreasePerOC + 0.3 * k)` (`4.3, 4.6, 4.9, 5.2, ...`) while `<= machinePower` (`L375–L380`).
- `overclocks = regularOCs + laserOCs`, `calculatedConsumption = ceil(retEUt)`, `calculatedDuration = max(1, floor(baseDuration / durationDecreasePerOC ^ overclocks))` (`L409–L412`).
- Exact closed-form cumulative ratios for `eutIncreasePerOC = 4.0` (`k = 0..16`):
  `1, 4.3, 19.78, 96.922, 503.9944, 2771.9692, 16077.42136, 98072.270296, 627662.5298944, 4205338.95029248, 29437372.65204736, 214892820.35994572, 1633185434.7355876, 12902164934.411142, 105797752462.17137, 899280895928.4567, 7913671884170.419`.

### 2.6 Sub-Tick Parallel Multiplier (`calculateMultiplierUnderOneTick`, `L442–L514`)
- Evaluated using `originalMaxParallel` (`ParallelHelper.java:L410–L421`).
- If `noOverclock`: returns `1`.
- Computes `speedup = 4 ^ heatOverclocks * durationDecreasePerOC ^ regularOverclocks` (or `durationDecreasePerOC ^ (regularOCs + laserOCs)` for `laserOC`).
- Algebraically equivalent to `OverclockCalculator.java:L465–L513`:
  - If `baseDuration / speedup > 1`: returns `1`.
  - Else (`baseDuration <= speedup`): returns `ceil(speedup / baseDuration)`.
- Proof of equivalence (`L486–L513`):
  - When `heatOverclocks >= neededHeatOverclocks` (`4^heatOC >= dur`): `correction * heatMult * regMult = (4^n / dur) * 4^(h - n) * d^r = (4^h * d^r) / dur`.
  - When `heatOverclocks < neededHeatOverclocks` and `regularOverclocks >= neededRegularOverclocks` (`d^r >= dur / 4^h`): `correction * 1 * regMult = (d^m / (dur / 4^h)) * d^(r - m) = (4^h * d^r) / dur`.
  - Final `Math.ceil(...)` matches identically.

---

## 3. Singleblock Electric Machines & Macerator (`gt_singleblock`)

Sources:
- `gregtech/api/metatileentity/implementations/MTEBasicMachine.java` (`L237`, `L694`, `L733–L753`)
- `gregtech/api/objects/overclockdescriber/EUOverclockDescriber.java` (`L23–L30`)
- `gregtech/loaders/preload/LoaderMetaTileEntities.java` (`L5795–L5965`)

- `EUOverclockDescriber.createCalculator`: `machineVoltage = V[mTier] * mAmperage`, `amperageOC = false`, `parallel = 1`, `noOverclock = false` (or `true` for no-OC machines).
- Singleblocks do **not** call `ParallelHelper` or `calculateMultiplierUnderOneTick()`: duration caps at `1` tick (`0.05 s`) with `1×` I/O (`MTEBasicMachine.java:L694`, `D16`).
- **Macerator output slot limits (`LoaderMetaTileEntities.java:L5796–L5962`):**
  - LV (`t=1`), MV (`t=2`): `setSlotsCount(1, 1)` → `1` output slot (`out:0` only; `out:1..3` gated).
  - HV (`t=3`): `setSlotsCount(1, 2)` → `2` output slots (`out:0..1`).
  - EV (`t=4`): `setSlotsCount(1, 3)` → `3` output slots (`out:0..2`).
  - IV–UMV (`t=5..12`): `setSlotsCount(1, 4)` → `4` output slots (`out:0..3`).
  - Modeled via `port.min_tier` (`0` for `out:0`, `3` for `out:1`, `4` for `out:2`, `5` for `out:3`), enforced when `machine.output_slot_tier_gate == true`.

---

## 4. Steam Singleblocks & Steam Multiblocks (`gt_steam`)

Sources:
- `gregtech/api/metatileentity/implementations/MTEBasicMachineBronze.java` (`L78–L80`, `L155–L160`, `L189–L201`)
- `gregtech/api/metatileentity/implementations/MTEBasicMachineSteel.java` (`L37–L40`)
- `gregtech/api/objects/overclockdescriber/SteamOverclockDescriber.java` (`L17–L64`)
- `gregtech/api/metatileentity/BaseMetaTileEntity.java` (`L1086–L1090`, `L1336–L1344`)
- `gtPlusPlus/xmod/gregtech/api/metatileentity/implementations/base/MTESteamMultiBlockBase.java` (`L172–L183`, `L240–L249`)
- `gregtech/common/tileentities/machines/multi/steam/MTESteamMacerator.java` (`L297–L339`), `MTESteamWasher.java` (`L292–L333`), `MTESteamForgeHammer.java` (`L274–L314`), `MTESteamCompressor.java` (`L346–L354`), `MTESteamAlloySmelter.java` (`L257–L292`), `MTESteamFurnaceMulti.java` (`L334–L411`)

- **Steam Singleblocks (`MTEBasicMachineBronze` / `MTEBasicMachineSteel`):**
  - Recipe voltage cap: `TierEU.LV` (`32 EU/t`, `MTEBasicMachineBronze.java:L192`).
  - `noOverclock = true`, `parallel = 1`, `2 L Steam = 1 EU` (`SteamOverclockDescriber.java:L61–L62`, `MTEBasicMachineBronze.java:L156`).
  - **Bronze (`steam_tier_num = 1`):** `eutDiscount = 1.0`, `durationModifier = 2.0` → `eut = ceil(recipe.eut)`, `steam_L/tick = 2 * eut`, `dur_ticks = max(1, ceil(recipe.time_raw * 2))`.
  - **HP Steel (`steam_tier_num = 2`):** `eutDiscount = 2.0`, `durationModifier = 1.0` → `eut = ceil(recipe.eut * 2)`, `steam_L/tick = 2 * eut = 4 * recipe.eut`, `dur_ticks = max(1, ceil(recipe.time_raw * 1))`.
  - Steam Macerator singleblock has `1` output slot (`output_slot_limit = 1`).
- **Steam Multiblocks (`MTESteamMultiBlockBase`):**
  - Recipe voltage cap: `V[getTierRecipes()]` (`32 EU/t` for standard tier-1 steam multis; `setMaxTierSkips(0)`, `MTESteamMultiBlockBase.java:L178–L182`).
  - Standard Steam Multiblocks (`MTESteamMacerator`, `MTESteamWasher`, `MTESteamForgeHammer`, `MTESteamCompressor`, `MTESteamAlloySmelter`, `MTESteamFurnaceMulti` furnace mode):
    - `parallel = 8`, `noOverclock = true`.
    - `eutDiscount = 1.25 * tierMachine` (`tierMachine = 1` Basic Bronze, `2` High Pressure Steel).
    - `durationModifier = 1.6 / tierMachine`.
    - `MTESteamMultiBlockBase.onRunningTick` (`L240–L248`) at `mEfficiency = 10000`: drains `aSteamVal = (-lEUt * 10000) / 10000 = lEUt` **L/tick** directly (`1 L Steam per 1 calculated EU`, already factoring the `2 L/EU` conversion into the `1.25×` multiplier: `1.25 / 2 = 0.625×` bronze steam cost per item).
    - Thus `lEUt = ceil(recipe.eut * 8 * 1.25 * tierMachine)` L/tick, `dur_ticks = max(1, ceil(recipe.time_raw * 1.6 / tierMachine))`, `steam_per_craft = lEUt * dur_ticks` L.
  - `MTESteamMacerator` (`L307–L309`): `getItemOutputLimit() = 1` (`output_slot_limit = 1`).
- **Unified `gt_steam` equation (exact for both singleblock and multiblock):**
  - `t_steam = param.steam_tier.t` (`1` bronze/basic, `2` steel/HP)
  - `eut_calc = ceil(recipe.eut * machine.max_parallel * machine.steam_eut_mult * t_steam)`
  - `steam_per_tick = eut_calc * machine.steam_per_eu` (`2` for singleblock, `1` for multiblock)
  - `dur_ticks = max(1, ceil(recipe.time_raw * machine.steam_dur_mult / t_steam))` (`steam_dur_mult = 2.0` singleblock, `1.6` multiblock)
  - `steam_per_craft = steam_per_tick * dur_ticks` (`xin:steam`).

---

## 5. Standard Electric Multiblocks, Parallels & Batch Mode (`gt_multiblock`)

Sources:
- `gregtech/api/metatileentity/implementations/MTEMultiBlockBase.java` (`L1161–L1180`, `L1369–L1371`, `L1691–L1712`)
- `gregtech/api/metatileentity/implementations/MTEExtendedPowerMultiBlockBase.java` (`L115–L128`)
- `gregtech/api/logic/ProcessingLogic.java` (`L53`, `L460–L589`)
- `gregtech/api/util/ParallelHelper.java` (`L25`, `L375–L535`)
- `gregtech/common/tileentities/machines/multi/MTEIndustrialMacerator.java` (`L94–L98`, `L408–L424`, `L495–L497`)

- **Hatch Power (`MTEMultiBlockBase.java:L1175–L1180`):**
  - `useSingleAmp = (mEnergyHatches.size() == 1 && mExoticEnergyHatches.isEmpty())` → **1 standard 2A Energy Hatch** provides `availableAmperage = 1` (`1 * V[tier]`, 0 amperage OC).
  - **2 standard 2A Energy Hatches (`4A`)** provide `availableAmperage = 4` (`4 * V[tier]`, `+1` voltage tier via `amperageOC = true`, AND `getMaxInputVoltage() = 2 * V[tier]` whose `GTUtility.getTier()` is `tier + 1`).
  - **Multi-Amp (`16A`, `64A`) & Laser (`256A`..`1,048,576A`)** single exotic hatches provide `availableVoltage = V[tier]`, `availableAmperage = amps`, `getMaxInputVoltage() = V[tier]` (tier `t`), `amperageOC = true`.
- **Parallel & Batch Pipeline (`ParallelHelper.java:L397–L527`, `ProcessingLogic.java:L500–L525`):**
  1. `p_cap = param.parallel_limit > 0 ? min(max_p_machine, param.parallel_limit) : max_p_machine`.
  2. `subtick_mult = calculateMultiplierUnderOneTick(parallel = p_cap)`.
  3. `max_p_pre_batch = p_cap * subtick_mult`.
  4. `t_recipe_eut = ceil(recipe.eut * eu_mod * heat_disc)`.
  5. `curr_p_pre_batch = t_recipe_eut > 0 ? min(max_p_pre_batch, floor(avail_eut / t_recipe_eut)) : max_p_pre_batch`.
  6. Final OC uses `calc_p = min(p_cap, curr_p_pre_batch)` (`OverclockCalculator.java:L292`): produces `eu_t = getConsumption()` and `dur_pre_batch = getDuration()`.
  7. **Batch Mode** (`MAX_BATCH_MODE_TICK_TIME = 128.0`, `getMaxBatchSize() = 128`, `ParallelHelper.java:L25, L511–L527`, `MTEMultiBlockBase.java:L1369–L1371`, `ProcessingLogic.java:L506, L524`):
     - If `batch_mode && machine.supports_batch_mode && dur_pre_batch < 128`:
       - `extra_p = floor(curr_p_pre_batch * min(128 / dur_pre_batch - 1, 127))`
       - `final_p = curr_p_pre_batch + extra_p`
       - `dur_ticks = max(1, floor(dur_pre_batch * (1 + extra_p / curr_p_pre_batch)))`
     - Else: `final_p = curr_p_pre_batch`, `dur_ticks = dur_pre_batch`.
- **Industrial Maceration Stack (`MTEIndustrialMacerator.java:L94–L98, L415–L424, L495–L497`):**
  - T1: `PARALLEL_T1 = 2` → `2 * max(1, eff_tier)` parallels, `SPEED_T1 = 1.6` (`dur_mod = 1 / 1.6 = 0.625`).
  - T2 (upgraded with Maceration Upgrade Chip): `PARALLEL_T2 = 8` → `8 * max(1, eff_tier)` parallels, `SPEED_T2 = 6.4` (`dur_mod = 1 / 6.4 = 0.15625`).
  - All 4 output slots unlocked (`getItemOutputLimit()` not overridden).
  - Pollution: `400 gibbl/s` (`Pollution.cfg:L186`, `MTEIndustrialMacerator.java:L423`).

---

## 6. Heating Coils & Tiered Coil Multiblocks (`gt_coil_multi`)

### 6.1 Heating Coils (`HeatingCoilLevel.java:L7–L42`)
Formula: `heat = 1 + 900 * ordinal`, `tier = ordinal - 2` (`LV/Cupronickel` has `ordinal = 2, tier = 0, heat = 1801`).

| Key | Label | `ordinal` | `coil.tier` (`getTier()`) | `coil.heat` (K) |
|---|---|---|---|---|
| `cupronickel` | Cupronickel | 2 | 0 | 1,801 |
| `kanthal` | Kanthal | 3 | 1 | 2,701 |
| `nichrome` | Nichrome | 4 | 2 | 3,601 |
| `tpv_alloy` | TPV-Alloy | 5 | 3 | 4,501 |
| `hss_g` | HSS-G | 6 | 4 | 5,401 |
| `hss_s` | HSS-S | 7 | 5 | 6,301 |
| `naquadah` | Naquadah | 8 | 6 | 7,201 |
| `naquadah_alloy` | Naquadah Alloy | 9 | 7 | 8,101 |
| `trinium` | Trinium | 10 | 8 | 9,001 |
| `electrum_flux` | Electrum Flux | 11 | 9 | 9,901 |
| `awakened_draconium` | Awakened Draconium | 12 | 10 | 10,801 |
| `infinity` | Infinity | 13 | 11 | 11,701 |
| `hypogen` | Hypogen | 14 | 12 | 12,601 |
| `eternal` | Eternal | 15 | 13 | 13,501 |

### 6.2 Electric Blast Furnace (`MTEElectricBlastFurnace.java:L75–L77, L175–L229, L276–L278`)
- `HEAT_PER_VOLTAGE_TIER = 100`, `BASE_TIER_FOR_HEAT_INCREASE = 2` (`VoltageIndex.MV`).
- `mHeatingCapacity = coil.heat + 100 * (GTUtility.getTier(getMaxInputVoltage()) - 2)` (`L227–L228`).
  - With 2 standard hatches (`4A`), `getMaxInputVoltage() = 2 * V[t]` → `getTier = t + 1` (e.g., 2 LV hatches → tier 2 → `coil.heat + 0`; 1 LV hatch → tier 1 → `coil.heat - 100`!).
- Validates `recipe.coil_heat <= mHeatingCapacity` (`L204`).
- `heatOC = true` (`1800 K` → `4×` perfect OC upgrade), `heatDiscount = true` (`900 K` → `0.95^k` EU multiplier), `parallel = 1`, `supportsBatchMode = true`.
- Pollution: `400 gibbl/s` (`Pollution.cfg:L70`, `MTEElectricBlastFurnace.java:L176`).

### 6.3 Volcanus (`MTEAdvEBF.java:L80, L241–L305`)
- **No voltage heat bonus**: `mHeatingCapacity = coil.heat` (`L247, L257`).
- Validates `recipe.coil_heat <= coil.heat` (`L247`).
- `heatOC = true`, `heatDiscount = true`, `speedBonus = 1 / 2.2` (`dur_mod = 1 / 2.2`), `euModifier = 0.9`, `maxParallel = 8` (`L254–L261, L304`).
- Drains `PYROTHEUM_PER_SECOND = 10` L/s of `pyrotheum` (Blazing Pyrotheum) while running (`L80, L276–L282`) → `xin:pyrotheum` = `10 * craft_time` L/craft.
- Pollution: `500 gibbl/s` (`Pollution.cfg:L135`, `MTEAdvEBF.java:L266`).

### 6.4 Pyrolyse Oven (`MTEPyrolyseOven.java:L58, L157–L198, L231–L233`)
- `SPEED_BONUS_PER_COIL_TIER = 2.0f` (`L58`).
- `durationModifier = 2.0 / (1.0 + coil.tier)` (`L178–L180`): Cupronickel (`0`) → `2.0` (`0.5×` speed); Kanthal (`1`) → `1.0` (`1.0×`); Nichrome (`2`) → `2/3` (`1.5×`); etc.
- `euModifier = 1.0`, `parallel = 1`, `heatOC = false`, `heatDiscount = false`, `supportsBatchMode = true`.
- Pollution: `300 gibbl/s` (`Pollution.cfg:L258`, `MTEPyrolyseOven.java:L197`).

### 6.5 Oil Cracking Unit (`MTEOilCracker.java:L69–L70, L191–L212, L386–L388`)
- `EU_USAGE_REDUCTION_PERCENT = 10`, `MAX_DISCOUNT_PERCENT = 50` (`L69–L70`).
- `euModifier = 1.0 - min(0.10 * (coil.tier + 1), 0.50)` (`L208–L212`): Cupronickel (`0`) → `0.90`; Kanthal (`1`) → `0.80`; Nichrome (`2`) → `0.70`; TPV (`3`) → `0.60`; HSS-G+ (`4+`) → `0.50`.
- `durationModifier = 1.0`, `parallel = 1`, `heatOC = false`, `heatDiscount = false`, `supportsBatchMode = true`.
- Pollution: `0` (no muffler hatch, does not override `getPollutionPerSecond`).

### 6.6 Multi Smelter (`MTEMultiFurnace.java:L68–L69, L160–L273, L293, L350–L352`)
- Hardcoded smelting base: `RECIPE_EUT = 4`, `RECIPE_DURATION = 128` ticks (`L68–L69`).
- `mLevel = 4 << (coil.ordinal() - 1) = 8 * 2 ^ coil.tier` parallels (`L293`, Cupronickel `8`, Kanthal `16`, Nichrome `32`, ...).
- Uses single-hatch rounded voltage: `availableEUt = V[eff_tier]`, `amperage = 1`, `amperageOC = false` (`L174, L184–L187`).
- Caps total parallel (including sub-tick & batch) at `floor(availableEUt / 4)` (`L196`).
- Caps EU/t at `min(VP[eff_tier], calculator.getConsumption())` (`L264`).
- `supportsBatchMode = true` (`L351`, `getMaxBatchSize() = 128`).
- Pollution: `400 gibbl/s` (`Pollution.cfg:L117`, `MTEMultiFurnace.java:L161`).

---

## 7. Pollution & Muffler Hatches (`Pollution.cfg`, `MTEHatchMuffler.java`)

Sources:
- `raw/minecraft/GTNH-2.9.2/config/GregTech/Pollution.cfg` (`L5`, `L70`, `L117`, `L135`, `L186`, `L258`)
- `gregtech/api/metatileentity/implementations/MTEMultiBlockBase.java` (`L908–L955`, `L1412–L1426`)
- `gregtech/api/metatileentity/implementations/MTEHatchMuffler.java` (`L186–L209`)

- `B:"Activate Pollution"=true` (`Pollution.cfg:L5`).
- `MTEMultiBlockBase` accumulates `getPollutionPerSecond(stack) / 20` per tick and vents chunks of `10,000` through muffler hatch(es).
- `MTEHatchMuffler.calculatePollutionReduction(aPollution)` (`L186–L191`):
  - If `mTier < 2` (`LV`): `100%` (`1.0`).
  - If `mTier >= 2`: `(int)(aPollution * ((100 - 12.5 * (mTier - 1)) / 100))`, clamped at `>= 0` (`UHV` `mTier = 9` → `0%`).
  - Exact multiplier table: `LV = 1.0`, `MV = 0.875`, `HV = 0.75`, `EV = 0.625`, `IV = 0.5`, `LuV = 0.375`, `ZPM = 0.25`, `UV = 0.125`, `UHV+ = 0.0`.
- Steady-state emitted pollution rate: `base_pollution_per_s * max(0, 1 - 0.125 * max(0, muffler_tier - 1))` gibbl/s.
