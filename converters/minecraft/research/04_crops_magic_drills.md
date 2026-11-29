# GTNH 2.9.2 Research — Batch 4: CropsNH, EIG/TGS, Magic, Vanilla/Early, Drills, Void Miner & EEC

All equations, constants, and lookup tables below are verified directly against `raw/minecraft/GTNH-2.9.2/mod-src/` (`CropsNH-2.0.142`, `GT5-Unofficial-5.09.54.277`, `BloodMagic-1.9.19`, `Botania-1.13.44-GTNH`, `WitcheryExtras-1.4.20`, `NewHorizonsCoreMod-2.9.106`) and `raw/minecraft/GTNH-2.9.2/config/GregTech/Pollution.cfg`.

---

## 1. CropsNH (`CropsNH-2.0.142`)

### 1.1 Crop Stick Growth, Nutrients & Drop Formulas (`TileEntityCropSticks.java`)
- **Tick rate & constants (`L73–L115`):**
  - `TICK_RATE = 256` ticks (`12.8 s` per growth tick).
  - `BASE_GROWTH_SPEED = 6`
  - `BASE_NUTRIENT_VALUE = 5`
  - `MAX_WATER_BONUS_AT = 100`, `MAX_FERTILIZER_BONUS_AT = 100`
  - `SKY_ACCESS_BONUS = 2`
  - `MAX_LIKED_BIOME_TAG_COUNT = 2`, `LIKED_BIOME_BONUS = 14`
  - `LOW_HUMIDITY_THRESHOLD = 0.5f`, `HIGH_HUMIDITY_THRESHOLD = 0.8f`, `HIGH_HUMIDITY_BONUS = 14`
  - `NUTRIENT_POINT_SCALE = 5`, `NUTRIENTS_NEEDED_PER_TIER = 10`
  - `MAX_NUTRIENT_SCORE = 55` unscaled (`275` scaled).
- **Nutrient points per cycle (`getNutrientsPerCycle`, `L883–L902`):**
  - `waterBonus = floor((min(100, waterStorage) + 9) / 10)` (`0..10`)
  - `fertBonus = floor((min(100, fertilizerStorage) + 9) / 10)` (`0..10`)
  - `skyBonus = canSeeSky ? 2 : 0`
  - `humidityBonus = floor(clamp((biomeHumidity - 0.5) / (0.8 - 0.5), 0, 1) * 14)` (`0..14`)
  - `biomeBonus = max(humidityBonus, min(2, likedBiomeTagsCount) * 14)` (`0..28`)
  - `nutrients_unscaled = 5 + waterBonus + fertBonus + skyBonus + biomeBonus` (`5..55`)
  - `nutrients_scaled = nutrients_unscaled * 5` (`25..275`)
- **Growth speed & ticks to mature (`getGrowthRate`, `L912–L925`, `L1255`, `ConfigurationHandler.java:L124–L130`):**
  - `growthMultiplier = 1.0` (default config).
  - `need = tier * 10`, `baseSpeed = 6 + growth`:
    - If `nutrients_scaled >= need`: `growthRate = floor(baseSpeed * (100 + (nutrients_scaled - need)) / 100)`
    - Else: `growthRate = max(0, floor(baseSpeed * (100 - (need - nutrients_scaled) * 4) / 100))`
  - If `growthRate <= 0`, crop cannot grow (falls sick if `resistance < 31`).
  - Growth ticks per harvest: `growthTicks = ceil(growthDuration / growthRate)` (`L1237–L1260`), i.e. `growthTicks * 256` world ticks (`growthTicks * 12.8 s`).
  - Water & fertilizer storage each decrement by `1` per `256`-tick growth tick (`L1316–L1317`).
- **Drop yield formulas (`L550–L557`, `L591–L637`, `CropCard.java:L192–L194`):**
  - `getDropChance()` default on `NHCropCard`/`CropCard`: `0.95^tier` (`recipe.crop_drop_chance`).
  - `avgDropRounds = crop_drop_chance * 1.03^gain` (`L550–L553`), multiplied by `1 + harvestBonus` (`L596`).
  - `avgDropCountIncrease = (gain + 1) / 100.0` (`L555–L557`), matching `nextInt(100) <= gain` (`L617–L620`).
  - Expected output per drop entry per harvest: `(stackSize + (gain + 1) / 100) * entryChance * avgDropRounds * (1 + harvestBonus)`.
- **Weed spreading & Weed-EX (`L932–L960`, `L1300–L1305`, `CropCard.java:L197–L211`, `ConfigurationHandler.java:L230–L253`):**
  - `spreadsWeeds`: true when mature, `resistance < growth`, and `growth > 23` (`growth >= 24`).
  - `weedSpreadChance = 50`; triggers on a growth tick when `nextInt(50) - growth <= 2`, i.e., `p_weed = min(1, (3 + growth) / 50)` per mature tick (once per harvest cycle at mature tick or modeled per cycle / growth tick), draining `5` Weed-EX potency per prevented spread (`L941, L958`).

### 1.2 Potency Registries (`PotencyLoader.java:L24–L68`, `Constants.java:L37`, `ItemWeedEX.java:L22–L25`)
- **Hydration fluids (`HydrationRegistry`, `L35–L39`):** Water `1`, Distilled Water `2` potency/L.
- **Weed-EX (`WeedEXRegistry`, `L44–L45`, `Constants.java:L37`, `ItemWeedEX.java:L25`):** Liquid Weed-EX `1` potency/L (`WEEDEX_CAPACITY = 750` potency per Weed-EX Can -> `75` uses × `10` potency), Weed-EX 9000 `10` potency/L.
- **Fertilizers (`FertilizerRegistry`, `L24, L49–L67`):**
  - Liquid Fertilizer `1` potency/L, Enriched Liquid Fertilizer `10` potency/L (`1` potency/L in Industrial Farm `fertilizerUnitInstance`, `L51`).
  - CropsNH Fertilizer item `100` potency/item (`L24, L60`), Forestry `fertilizerCompound` `25`, `fertilizerBio` `50`, Bonemeal `5` (`maxStorage=30`).

### 1.3 Crop Manager (`MTECropManager.java`, `D41–D44`)
- **Tier & Range (`L194, L268–L270`):** LV–UMV (`1..12`), `horizontalRadius = 3 + 2 * tier` -> max `crops_planted` capacity `(2 * (3 + 2 * tier) + 1)^2` (`121` at LV, `169` MV, `225` HV, ...).
- **Power (`L256–L262, L398, L456–L475`):**
  - Harvest action: `powerUsage = V[tier] / 8` EU per harvest (`1` per crop per harvest cycle).
  - Secondary action (hydration / fertilizer / Weed-EX): `powerUsageSecondary = V[tier] / 32` EU per application (`1` water/fert refill every `20` growth ticks since threshold `180`, cap `200`, `L486–L488, L553–L555`; Weed-EX threshold `75`, cap `150`, cost `10` per `75` potency applied, `L532–L545`).
  - Average EU/t = `crops_planted * (V[tier]/8 + V[tier]/32 * secondary_apps) / (growthTicks * 256)`.
- **Harvest bonus (`L284–L286, L392`):** `dropMultiplier = 1.0 + 0.05 * tier` (`+5% * tier`).
- **Simulated storage in nutrients (`D44`):** `water = 100` when hydration enabled (else `0`), `fertilizer = 100` when fertilizer enabled (else `0`).

### 1.4 Industrial Farm (`MTEIndustrialFarm.java`, `BlockSeedBed.java`, Upgrade Blocks, `D45`)
- **Seed Bed Tiers (`BlockSeedBed.java:L29, L48–L95`):** `MIN_TIER = MV (2)` .. `MAX_TIER = UXV (13)`.
  - `capacity = (2 * (3 + 2 * tier) + 1)^2` (`169` MV .. `3600` UXV).
  - `basePower = VP[tier]` EU/t (`L94`).
  - `harvestRoundBonus_seedbed = 0.2 * tier` (`L29, L90`, starting at `+40%` at MV).
  - `waterConsumption = ceil(capacity * 100 / 256)` potency per `5 s` cycle (`L63–L73`).
  - `fertilizerConsumption = waterConsumption` potency per `5 s` cycle (`L76–L78`).
- **Cycle & Nutrients (`MTEIndustrialFarm.java:L119–L158, L1369–L1456`):**
  - Fixed `CYCLE_DURATION = 100` ticks (`5 s`), `CYCLE_TICK_RATE_SCALAR = 100.0 / 256.0`.
  - `SIMULATED_WATER_STORAGE = 200`, `SIMULATED_CAN_SEE_SKY = true`, `SIMULATED_FERTILIZER_STORAGE = (hasFertilizer || fertUnitCount > 0) ? 200 : 0`.
  - Environmental Enhancement Units (`BlockEnvironmentalEnhancementUnit.java:L20–L22`): `0..2`, `+50%` base power each, adds `+1` liked biome tag each (capped at `MAX_LIKED_BIOME_TAG_COUNT = 2` in `TileEntityCropSticks:L889`).
  - Fertilizer Unit (`BlockFertilizerUnit.java:L21–L25`): `0..1`, `+50%` base power, `+0.5` multiplicative growth speed, `+0.5` additive harvest round bonus; forces `FertilizerRegistry.fertilizerUnitInstance` (`Enriched Liquid Fertilizer` at potency `1`, `MTEIndustrialFarm.java:L1293–L1300`).
  - Advanced Harvesting Units (`BlockAdvancedHarvestingUnit.java:L20–L23`): `0..2`, `+50%` base power each, `+0.2` multiplicative harvest round bonus (`1 + 0.2 * ahu`).
  - Growth Acceleration Units (`BlockGrowthAccelerationUnit.java:L20–L22`): `0..12`, `+125%` base power each, `+1.0` additive growth speed (`1 + gau`). Mutually exclusive with OCGAU (`MTEIndustrialFarm.java:L519`).
  - Overclocked Growth Acceleration Unit (`BlockOverclockedGrowthAccelerationUnit.java:L19–L20`, `MTEIndustrialFarm.java:L525–L581, L1207–L1219, L1424–L1433`): `0..1`, `MIN_TIER = ZPM (7)`, uses `OverclockCalculator` with `recipeEUt = powerUsage` and `maxInputEu` (`4× EU/t`, `2^OC` multiplier to growth speed AND water/fertilizer consumption per cycle!).
- **Progress & Output per `5 s` cycle (`L1441–L1509`):**
  - `growthTicksPerHarvest = ceil(crop_growth_dur / unscaledGrowthSpeed)` (`L1450–L1451`).
  - `growthSpeedMultiplier = (1 + gau) * (1 + 0.5 * fert_unit) * 2^OC` (`L1424–L1433`).
  - `progressPerCycle = (1 / growthTicksPerHarvest) * (100 / 256) * growthSpeedMultiplier` (`L1455`).
  - `harvestRoundMultiplier = (1 + 0.2 * seedBedTier + 0.5 * fert_unit) * (1 + 0.2 * ahu)` (`L1461–L1471`).
  - Output per cycle = `crops_planted * progressPerCycle * (stackSize + (gain + 1)/100) * entryChance * crop_drop_chance * 1.03^gain * harvestRoundMultiplier` (`L1504–L1505`).

---

## 2. Extreme Industrial Greenhouse & Tree Growth Simulator (`GT5-Unofficial-5.09.54.277`)

### 2.1 Extreme Industrial Greenhouse (`MTEExtremeIndustrialGreenhouse.java`, `D47`)
- **Tier & Capacity (`L124, L129–L131, L685–L688`):** `MIN_TIER = EV (4)`. `maxSeedTypes = 2^(tier - 4)`, `maxSeedCount = 64 * maxSeedTypes`.
- **Cycle Time & Power (`L871, L880`):**
  - `mMaxProgresstime = max(20, floor(100 / (tier - 3)))` ticks (`EV=100t`, `IV=50t`, `LuV=33t`, `ZPM=25t`, `UV+=20t`).
  - `lEUt = floor(V[tier] * 0.99)` EU/t (`EV: 2,027`, `IV: 8,110`).
- **Fluid & Fertilizer Consumption (`L125–L133, L824–L825, L854–L867`):**
  - `Water`: `seedCount * 1,000` L per cycle (`L824`).
  - `Weed-EX 9000`: `seedCount >= 1,000 ? seedCount : 0` L per cycle (`L126, L825`).
  - `Fertilizer` (`CropsNH Fertilizer`): `seedCount * 2` items per cycle for full `+400%` bonus (`multiplier = 1.0 + 4.0 = 5.0`, `L125, L132, L866–L867`).

### 2.2 Tree Growth Simulator (`MTETreeFarm.java`, `Pollution.cfg:L246`, `D47`)
- **Fixed cycle & EU/t (`L100, L438, L471–L472`):** `TICKS_PER_OPERATION = 100` ticks (`5 s`), `calculatedEut = VP[tier]` (`tier >= 1`).
- **Yield multiplier (`L384–L405, L453`):**
  - `tierMultiplier(tier) = 2 * tier^2 - 2 * tier + 5` (`LV=5, MV=9, HV=17, EV=29, IV=45`).
  - `modeMultiplier = {LOG: 5, SAPLING: 5, LEAVES: 2, FRUIT: 1}`.
  - Tool multipliers (`L104–L115`): Logs (`Saw=1, Buzzsaw=2, Chainsaw=4`), Saplings (`Branch Cutter=1, Grafter=4`), Leaves (`Shears=1, Wire Cutter=2, Electric Wire Cutter=4`), Fruit (`Knife=1`).
  - Total output per mode = `baseOutput * tierMultiplier * modeMultiplier * toolMultiplier`.
- **Pollution (`Pollution.cfg:L246`):** `100` gibbl/s base pollution (multiplied by muffler factor).

---

## 3. Magic & Vanilla / Early Machines (`D48–D51`)

### 3.1 Large Essentia Smeltery (`MTELargeEssentiaSmeltery.java`, `D48–D49`)
- **Length & Parallels (`L91–L93, L157–L174`):** Configurable body length `len` in `3..7`, Essentia Diffusion Cell `pTier` in `0..3` (`Novice..Grandmaster`), `mParallel = (len + 1) * 2^pTier` (`4..64`).
- **Duration & Overclocking (`L95–L96, L373–L382, L420–L423, L514`):**
  - `RECIPE_EUT = 480`, `RECIPE_DURATION = 32` ticks per Vis/Essentia unit across all `p` parallel items (`mOutputAspects.visSize() = p * aspect_total`).
  - Perditio CV/t boost `nodeIncrease` in `0..100` (`L514`, up to `50%` speedup): `rawDuration = ceil(p * aspect_total * 32 * (1 - nodeIncrease * 0.005))` (`L376`).
  - Ignis/Aqua node power per craft (`L420–L423`): `expectedPower = floor(tier^2 * 1.15)`.
  - `OverclockCalculator` with `.enablePerfectOC()` (`4× EU/t`, `4×` speedup, `L373–L382`).

### 3.2 Blood Altar (`BloodMagic-1.9.19`, `TEAltar.java`, `D50`)
- **Altar Tiers (`L765–L801`):** Tier 1–6 gating via `recipe.min_altar_tier`.
- **LP Drain Rate & Speed Runes (`L531–L540, L802`):**
  - `consumptionMultiplier = 0.25 * speedUpgrades` (`L802` — **`+25%` per Rune of Speed** in GTNH `2.9.2`).
  - Effective LP/t (`L532`): `tier >= 2 ? floor(consumptionRate * (1 + 0.25 * speedUpgrades)) : consumptionRate` (Tier 1 ignores Speed Runes, `L767–L770`).
  - Craft ticks: `ceil(altar_lp / eff_lp_per_t)`.

### 3.3 Botania Mana & Fluxfield (`Botania-1.13.44-GTNH`, `D50`)
- **Endoflame (`SubTileEndoflame.java:L30, L55, L95, L134`):** Consumes furnace fuels (`burnTime = floor(min(32000, furnaceBurnTicks) / 2)` ticks), generating `3` Mana every `2` ticks (`1.5` Mana/t = `30` Mana/s).
- **Kekimurus (`SubTileKekimurus.java:L28–L30`):** Consumes Cake slices for `1,800` Mana every `80` ticks (`10,800` Mana per Cake).
- **Mana Fluxfield (`TileRFGenerator.java:L25, L52`):** `CONVERSION_RATE = 10` RF per Mana, max `160` Mana/t -> `1,600` RF/t = `400` EU/t (`4 RF = 1 EU`).

### 3.4 Coke Oven & Bricked Blast Furnace (`MTECokeOven.java`, `MTEBrickedBlastFurnace.java`, `Pollution.cfg`)
- **Coke Oven (`MTECokeOven.java:L94, L340, L389`, `Pollution.cfg:L29`):** Exact recipe duration `recipe.mDuration`, `0` EU/t, `10` gibbl/s pollution.
- **Bricked Blast Furnace (`MTEBrickedBlastFurnace.java:L326, L482`, `Pollution.cfg:L255`):** Exact recipe duration `recipe.mDuration`, `0` EU/t, `200` gibbl/s pollution.

---

## 4. Synthesized Drills, Void Miner & EEC (`GT5-Unofficial-5.09.54.277`)

### 4.1 Ore Drilling Plant Mk I–IV (`MTEOreDrillingPlantBase.java` + `1..4`, `D52`)
- **Tiers & Base Times (`1..4:L47–L53`):**
  - Mk I: `min_tier = 2 (MV)`, `base_time = 960` ticks, chunk radius `3` (Fortune `4` implied).
  - Mk II: `min_tier = 3 (HV)`, `base_time = 800` ticks, chunk radius `4`.
  - Mk III: `min_tier = 4 (EV)`, `base_time = 640` ticks, chunk radius `6`.
  - Mk IV: `min_tier = 5 (IV)`, `base_time = 480` ticks, chunk radius `9`.
- **Electricity & Cycle Time (`MTEOreDrillingPlantBase.java:L133–L139, L255–L266`):**
  - `maxUsefulTier = ceil(log2(base_time))` (`L256–L261`: `max` tier where `(base_time >> t) > 1`, so `10` for `960/800/640`, `9` for `480`).
  - `eff_tier = min(tier, maxUsefulTier)` (`L262–L264`).
  - `mEUt = 3 * 4^eff_tier` (`L265`: `48` MV, `192` HV, `768` EV, `3072` IV).
  - `dur_ticks = max(1, floor(base_time / 2^eff_tier))` (`L133–L138`: `960/4 = 240t` at MV, `480/32 = 15t` at IV).
- **Drilling Fluid & Macerated Yield (`L774–L781, L954–L956`):**
  - Consumes `2,000 L` Drilling Fluid (`ItemList.sDrillingFluid`) per ore block (`L955`).
  - `getMultipliedStackSize` multiplies output by `random(4) + 1` -> **`2.5×` expected yield** (`L778`).

### 4.2 Fluid Drilling Rig Mk I–IV & Infinite (`MTEOilDrillBase.java` + `1..4`, `MTEOilDrillInfinite.java`, `D53`)
- **Mk I–IV (`1..4:L40–L48`):** `min_tier = [2, 3, 4, 5]`, `range = [1, 2, 4, 8]` chunks.
- **Infinite Oil/Fluid Drilling Rig (`MTEOilDrillInfinite.java:L46, L211–L236`):** `min_tier = 9 (UHV)`, `range = 8`, `parallels = (tier - 9) * 2 + 1` (`L235`), `speed = 0.5 + (tier - 9 + 5) * 0.25` (`L217`).
- **Electricity, Speed & Cycle Time (`MTEOilDrillBase.java:L116–L134, L459–L461, L486`):**
  - `mEUt = 7 * 4^tier` (`L122`: `112` MV, `448` HV, `1792` EV, `7168` IV, `1,835,008` UHV).
  - `dur_ticks = max(1, floor(floor(64 * range^2 / 2^(min_tier - 1)) / 2^tier))` (`L127–L134`, steady-state rate invariant to `batchMultiplier = 128`).
  - Mk I–IV `speed = 0.5 + (tier - min_tier) * 0.25` (`L460`).
  - Output per cycle across `active_chunks`: `base_chunk_yield * active_chunks * speed * parallels` L (`L230, L486–L509`).

### 4.3 Void Miner I–III (`MTEVoidMinerBase.java`, `VoidMinerUtility.java`, `D54`)
- **Tiers & Power (`MTEVoidMinerBase.java:L85–L93, L154–L169`):**
  - `TIER_MULTIPLIER = [1, 2, 3]`, `min_tier = TIER_MULTIPLIER + 5` (`6=LuV, 7=ZPM, 8=UV`).
  - `mEUt = VP[min_tier]` (`30,720 / 122,880 / 491,520` EU/t, `L162`).
  - `RECIPE_DURATION_TICKS = 10` (`0.5 s`, steady-state rate invariant to `batchMultiplier = 16`, `L88, L165`).
- **Noble Gas Boost (`VoidMinerUtility.java:L41–L44`, `MTEVoidMinerBase.java:L228–L262`):**
  - `None`: `1×` (`0 L`), `Neon`: `4×`, `Krypton`: `8×`, `Xenon`: `16×`, `Oganesson`: `64×`.
  - Total stack multiplier: `TIER_MULTIPLIER * gasMultiplier` (`1..192×`).
  - Noble gas consumption: `1 L` per `10` ticks (`2 L/s`, `L248`).

### 4.4 Extreme Entity Crusher (`MTEExtremeEntityCrusher.java`, `MobHandlerLoader.java`, `RitualEffectWellOfSuffering.java`, `D55`)
- **Normal Mode (`MTEExtremeEntityCrusher.java:L144–L152, L666–L750, L778–L794`, `MobHandlerLoader.java:L67, L84–L91, L123–L191`):**
  - Base power `mEUt = 1,920` EU/t (`* 8` = `15,360` EU/t when `alwaysinfernal` or Infernal active, `L151, L667, L188`).
  - Base duration `base_dur = max(55, floor(maxHealth / attackDamage * 10))` (`MobHandlerLoader.java:L85`, `DIAMOND_SPIKES_DAMAGE = 9`, `MOB_SPAWN_INTERVAL = 55`).
  - Overclocking (`calculateMobOverclock`, `L778–L794`):
    - `tiers = max(0, floor(log4(avail_eut / recipe_eut)))`
    - `dur_tiers = min(tiers, max(0, ceil(log4(base_dur / 20))))` (`MIN_RECIPE_TIME = 20` ticks = `1 s`)
    - `dur_ticks = max(20, floor(base_dur / 4^dur_tiers))`
    - `oc_mult = 4^(tiers - dur_tiers)` (scales drops & Liquid XP!)
    - `eu_in = recipe_eut * 4^tiers`
  - Expected drop yield (`MobHandlerLoader.java:L123–L130`): if `port.is_lootable`, effective chance/count scales as `port.amount * (port.chance + looting * 0.5) * oc_mult` (capped looting `0..4`, `L145`).
  - Liquid XP: `120 * oc_mult` L `xpjuice` per op (`L147, L719`).
- **Ritual Mode — Well of Suffering (`L148, L153–L155, L547–L563, L652–L664`, `AlchemicalWizardry.java:L516`, `RitualEffectWellOfSuffering.java:L22–L23`):**
  - `eu_in = 480` EU/t (`1920 / 4`), `dur_ticks = 400` (`20 s`).
  - Outputs `5,000 L` `xpjuice` (`L148, L655`), ritual damage `3`, looting `0` (`L659–L660`), plus `100` mobs × `10` LP/sac × `(400 / 25)` ticks = `16,000 L` `Life Essence` (`L547–L563`).
