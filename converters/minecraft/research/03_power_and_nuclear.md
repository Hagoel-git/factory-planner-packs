# GTNH 2.9.2 Research — Batch 3: Power Generation, Large/XL Turbines, Boilers, Heat Exchangers & Nuclear/Naquadah

All equations, constants, and lookup tables below are verified directly against `raw/minecraft/GTNH-2.9.2/mod-src/GT5-Unofficial-5.09.54.277/` and `raw/minecraft/GTNH-2.9.2/config/GregTech/` (`Pollution.cfg`, `MachineStats.cfg`).

---

## 1. Singleblock Generators (`gt_singleblock_gen`)

- **Base class:** `MTEBasicGenerator.java:L162–L164, L204–L238, L274–L306`
  - Max EU output: `V[mTier]` (1A at tier voltage).
  - Fluid fuel value per operation (`L289`): `floor(mSpecialValue * getEfficiency() * consumedFluidPerOperation / 100)` (`consumedFluidPerOperation = 1` except Steam Turbine).
  - Solid/item fuel value (`L305`): `mSpecialValue * 10 * getEfficiency()` EU per item (`10 = 1000 mB / 100`).
  - Pollution emitted every 10 ticks = `getPollution() / 2` -> `getPollution()` gibbl/s (`L215, L234`).
- **Exact per-family tiers, efficiencies & pollution (`Pollution.cfg`):**
  1. **Combustion Generator (`MTEDieselGenerator.java:L51–L89`, `LoaderMetaTileEntities.java:L9085–L9106`, `goodgenerator/loader/Loaders.java:L355–L366`, `Pollution.cfg:L47, L60–L67`):**
     - Tiers LV–IV (`1..5`): efficiencies `[95, 90, 85, 65, 50]%`.
     - Pollution: `40 * [1.0, 0.9, 0.8, 0.7, 0.6]` = `[40, 36, 32, 28, 24]` gibbl/s.
  2. **Gas Turbine (`MTEGasTurbine.java:L41–L78`, `LoaderMetaTileEntities.java:L9108–L9124`, `Pollution.cfg:L50, L77–L84`):**
     - Tiers LV–IV (`1..5`): efficiencies `[95, 90, 85, 60, 50]%`.
     - Pollution: `40 * [1.0, 0.9, 0.8, 0.7, 0.6]` = `[40, 36, 32, 28, 24]` gibbl/s.
  3. **Steam Turbine (`MTESteamTurbine.java:L80–L99`, `LoaderMetaTileEntities.java:L9126–L9136`):**
     - Tiers LV–HV (`1..3`): `getEfficiency() = 6 + mTier`, `getFuelValue(steam) = 3`, `consumedFluidPerOperation = 6 + mTier` -> exact `3 / (6 + mTier)` EU/L (`LV: 3/7`, `MV: 3/8`, `HV: 1/3` EU/L, i.e. `85.71% / 75% / 66.67%` of 0.5 EU/L). `0` pollution.
  4. **Semi-Fluid Generator (`MTESemiFluidGenerator.java:L33–L61`, `GregtechSemiFluidgenerators.java:L17–L46`, `Pollution.cfg:L26, L294–L301`):**
     - Tiers LV–IV (`1..5`): `getEfficiency() = 100 - 5 * mTier` (`[95, 90, 85, 80, 75]%`).
     - Pollution: `40 * [2, 4, 8, 12, 16]` = `[80, 160, 320, 480, 640]` gibbl/s.
  5. **Rocket Engine (`MTERocketFuelGenerator.java:L37–L39`, `MTERocketFuelGeneratorBase.java:L23–L26, L66–L68`, `GregtechRocketFuelGenerator.java:L49–L66`, `Pollution.cfg:L11, L14, L283–L291`):**
     - Tiers EV–LuV (`4..6`): `getEfficiency() = 80 - 10 * (mTier - 4)` (`[80, 70, 60]%`).
     - Pollution: `randInt(250, 2000) * [1, 2, 3]` -> mean `1125 * [1, 2, 3]` = `[1125, 2250, 3375]` gibbl/s.
  6. **Geothermal Engine (`MTEGeothermalGenerator.java:L50–L52, L133–L136`, `GregtechGeothermalThermalGenerator.java:L24–L41`, `Pollution.cfg:L23, L272–L280`):**
     - Tiers EV–LuV (`4..6`): `getEfficiency() = 100 - 7 * mTier` (`[72, 65, 58]%`).
     - Pollution: `100 * 1.0 = 100` gibbl/s.
  7. **Magic Energy Converter (`MTEMagicEnergyConverter.java:L52–L54`, `LoaderMetaTileEntities.java:L9176–L9195`):**
     - Tiers LV–HV (`1..3`): `getEfficiency() = 100 - 5 * mTier` (`[95, 90, 85]%`). `0` pollution.
  8. **Acid Generator (`MTEAcidGenerator.java:L49–L61`, `bartworks/common/loaders/ItemRegistry.java:L326–L335`):**
     - Tiers LV–IV (`1..5`): efficiencies `[97, 94, 91, 88, 50]%`. `0` pollution.
  9. **Plasma Generator (`MTEPlasmaGenerator.java:L114–L116, L129–L131`, `LoaderMetaTileEntities.java:L9224–L9255`):**
     - Tiers EV–UV (`4..8`): `getEfficiency() = max(10, 10 + min(90, mTier * 10))` (`[50, 60, 70, 80, 90]%`). `0` pollution.
  10. **Naquadah Reactor (`MTENaquadahReactor.java:L73–L95`, `LoaderMetaTileEntities.java:L9138–L9174`):**
      - Tiers EV–UV (`4..8`, Mk I–V, each with its own recipe map): `getEfficiency() = mTier == 4 ? 80 : 100 + 50 * (mTier - 5)` (`[80, 100, 150, 200, 250]%`). `0` pollution.

---

## 2. Multiblock Engines (`gt_engine_multi`, `D35`)

### 2.1 Large Combustion Engine (`MTELargeCombustionEngine.java:L199–L337`, `Pollution.cfg:L102`)
- Nominal output: `2,048` EU/t unboosted (`mMaxEfficiency = 10000`), `6,144` EU/t boosted (`300%`, `mMaxEfficiency = 30000`).
- Fuel consumption per tick (`L246–L265`):
  - Unboosted (`!boostEu`): `floor(2048 / fuelValue)` L/t; fails with `fuel_quality_too_high` if `fuelValue > 2048` (`L272`, e.g. High Octane Gasoline `3000`).
  - Boosted (`boostEu`): `base = floor(4096 / fuelValue)`. Let `boostedFV = floor(fuelValue * 1.5)`. If `boostedFV * 2 > 6144`, adds `+1` L with probability `frac(6144 / boostedFV)` -> expected `base + (6144 / boostedFV - floor(6144 / boostedFV))` L/t.
- Additives:
  - `Lubricant`: `(boostEu ? 2 : 1)` L per 72 ticks (`L277–L278`) = `20/72` L/s (`1,000 L/h`) unboosted, `40/72` L/s (`2,000 L/h`) boosted.
  - `Oxygen`: `2` L/t = `40` L/s when boosted (`L204, L269`).
- Base pollution: `480` gibbl/s × muffler factor (`L336`).

### 2.2 Extreme Combustion Engine (`MTEExtremeCombustionEngine.java:L64–L70, L201–L229, L317–L373`, `Pollution.cfg:L73`)
- Nominal output (`L66, L68, L202, L228`): `10,900` EU/t unboosted (`100%`), `32,700` EU/t boosted (`300%`).
- Fuel consumption per tick (`L332–L351`): identical formula to LCE with `10,900` nominal / `32,700` boosted (`floor(21800 / fuelValue)` + fractional extra when `floor(fuelValue * 1.5) * 2 > 32700`); fails unboosted if `fuelValue > 10,900` (`L358`).
- Additives:
  - `Lubricant`: `(boostEu ? 2 : 1)` L per 72 ticks (`L218, L363–L364`: `getAdditiveFactor() = 1`) = `20/72` L/s unboosted, `40/72` L/s boosted.
  - `Liquid Oxygen`: `2` L/t = `40` L/s when boosted (`L206, L355`).
- Base pollution: `3,840` gibbl/s × muffler factor (`L223`).

### 2.3 Large Semifluid Burner (`MTELargeSemifluidGenerator.java:L131–L185, L297–L304`, `Pollution.cfg:L231`)
- Output (`L160, L298`): unboosted `2,048` EU/t (`100%`), boosted `4,096 * 1.5 = 6,144` EU/t (`150%`).
- Fuel consumption (`L161`): `floor((boostEu ? 4096 : 2048) / fuelValue)` L/t.
- Additives:
  - `Lubricant`: `(boostEu ? 2 : 1)` L per 72 ticks (`L147, L172–L173`) = `20/72` L/s unboosted, `40/72` L/s boosted.
  - `Oxygen`: `4` L/t = `80` L/s when boosted (`L146, L167`).
- Base pollution: `1,280` gibbl/s × muffler factor (`L303`).

### 2.4 Universal Chemical Fuel Engine (`MTEUniversalChemicalFuelEngine.java:L76–L80, L157–L159, L194–L230, L291–L292, L319–L335`)
- Accepts `dieselFuels` (`coeff = 0.04, bonus = 1`), `gasTurbineFuels` (`coeff = 0.04, bonus = 1`), and `rocketFuels` (`coeff = 0.005, bonus = 3`) on a `20`-tick (`1 s`) cycle (`L202–L225`).
- Efficiency (`L334`): `tEff = floor(exp(-coeff * F / P) * 1.5 * 10000)` -> solving for `Combustion Promoter` `P` at target efficiency `eff_frac = target_eff_pct / 100` (`1.00..1.49`):
  - `P = F * coeff / ln(1.5 / eff_frac)` L/s (`F` = fuel L/s).
- Power (`L224, L292`): `powerFlow = floor(F * fuelValue * bonus / 20)`, `eu_out = floor(powerFlow * target_eff_pct / 100)` EU/t.
- Base pollution (`L158`): `floor(sqrt(powerFlow))` gibbl/s × muffler factor.

### 2.5 Large Rocket Engine / Rocketdyne F-1A (`MTELargeRocketEngine.java:L63–L84, L309–L402, L522–L529`)
- Runs a `21`-tick cycle (`1` fuel-consumption tick setting `freeFuelTicks = 20`, followed by `20` free ticks; `L323–L345, L370`).
- Let `F` = fuel L consumed per cycle (`>= 6` L). Unboosted: `amount = F`; LOH-boosted: `amount = F / 3` (`L361, L366`).
- Raw energy per tick (`L363–L364, L377`): `e = floor(3 * fuelValue * amount / 20)`.
- Soft caps (`L378–L391`):
  - If `e <= 30,000`: `eff_e = e`
  - If `30,000 < e < 80,000`: `eff_e = (31.072325 / cbrt(e)) * e`
  - If `e >= 80,000`: `eff_e = (31.072325 / cbrt(e)) * (43.0886938 / cbrt(e)) * e`
  - `euProduction = floor(eff_e) * (boostEu ? 3 : 1)` (`L390–L391`).
- Actual EU/t output (`L331, L523`): `lEUt = V[5] << 1 = 16,384`, `mMaxEfficiency = euProduction` -> `eu_out = floor(16384 * euProduction / 10000)` EU/t (`49,152` at soft cap 1, `94,519` at soft cap 2; `3×` boosted -> `147,456` / `283,557`).
- Additives:
  - `Carbon Dioxide` (`L310, L395`): `(boostEu ? 3 : 1)` L per 72 ticks (`20/72` L/s unboosted, `60/72` L/s boosted).
  - `Liquid Hydrogen` (`L400–L401`, when boosted): `floor(3 * euProduction / 1000)` L per 21-tick cycle.
  - Air intake (`L282`): `floor(euProduction / 100)` L/t (free ambient air via Air Intake Hatch, not a recipe port).
- Base pollution (`L528`): `1500 * floor(euProduction / 10000)` gibbl/s × muffler factor.

---

## 3. Active Large Turbines (`15524–15528`), XL Turbo Turbines (`15519–15523`) & Rotor Lifetime (`gt_turbine`, `D36–D37`)

- **Rotor tool sizes (`ToolTurbineSmall/Normal/Large/Huge.java`):**
  - Small: `speedMult = 1`, `durMult = 1`, `baseDmg = 0.0`
  - Normal: `speedMult = 2`, `durMult = 2`, `baseDmg = 2.5`
  - Large: `speedMult = 3`, `durMult = 3`, `baseDmg = 5.0`
  - Huge: `speedMult = 4`, `durMult = 4`, `baseDmg = 7.5`
- **Rotor stats (`TurbineStatCalculator.java:L36–L135`, `MetaGeneratedTool.java:L270–L271, L695`):**
  - `MaxDamage = 100 * mat.mDurability * durMult`
  - `combatDmg = baseDmg + mat.mToolQuality`
  - `baseEff = 0.5 + (0.5 + combatDmg) * 0.1`
  - `looseEff = -0.2 + round(baseEff * 85) * 0.01`
    - Loose Steam/HP/SC: `looseEff * 0.9` · Loose Gas: `looseEff * 0.95` · Loose Plasma: `looseEff`
  - `optFlowBase = speedMult * mat.mToolSpeed * 50`
    - Tight Steam/HP/SC: `optFlowBase * mat.mSteamMultiplier`
    - Tight Gas: `optFlowBase * mat.mGasMultiplier`
    - Tight Plasma: `optFlowBase * mat.mPlasmaMultiplier * 42`
  - Loose optimal flows (`L90–L103`):
    - Steam/HP/SC: `3 * tightSteam * 1.1^((baseEff - 0.8) * 20)`
    - Gas: `2 * tightGas * 1.05^((baseEff - 0.8) * 20)`
    - Plasma: `2 * tightPlasma * 1.03^((baseEff - 0.8) * 20)`
- **XL Multiplier (`MTEXLTurbineBase.java:L74, L747`):** `TURBINE_SLOTS = 12`, `getSpeedMultiplier() = 16` (`16×` optimal flow across 12 rotors).
- **Turbine power & return fluids at 100% optimal flow:**
  - **Steam (`MTELargeTurbineSteam.java:L115–L168`, `MTEXLTurbineSteam.java:L83–L155`):** `flow_per_t = floor(xlMult * optFlow)`, `eu_out = floor(flow_per_t * 0.5 * eff)`, returns `flow_per_t / 160` L/t Distilled Water (`/ 160.1` for XL Dense Steam).
  - **HP Steam (`MTELargeTurbineHPSteam.java:L106–L163`, `MTEXLTurbineHPSteam.java:L89–L165`):** `eu_out = floor(flow_per_t * eff)`, returns `1:1` Steam (or Dense Steam).
  - **SC Steam (`MTELargeTurbineSCSteam.java:L76–L119`, `MTEXLTurbineSCSteam.java:L90–L151`):** `eu_out = floor(flow_per_t * eff)`, returns `1:1` Superheated Steam (or Dense SH Steam).
  - **Gas (`MTELargeTurbineGas.java:L122–L191`, `MTEXLTurbineGas.java:L214–L311`):** weak-rotor guard if `tightOptGas * effTight < fuelValue` (`1` L/t, `floor(tightOptGas * effTight)` EU/t); otherwise `flow_per_t = max(1, floor(xlMult * optFlow / fuelValue))`, `eu_out = floor(flow_per_t * fuelValue * eff)`. Pollution: Large `300` gibbl/s (`Pollution.cfg:L105`), XL `4,000` gibbl/s (`MTEXLTurbineGas.java:L215`).
  - **Plasma (`MTELargeTurbinePlasma.java:L133–L208`, `MTEXLTurbinePlasma.java:L258–L375`):** runs once every `20` ticks (`1 s`). Large: `flow_per_s = ceil(optFlow * 20 / fuelValue)`; XL: `flow_per_s = max(1, floor(16 * optFlow * 20 / fuelValue))`. Raw EU/t: `floor(floor(fuelValue / 20 * flow_per_s) * eff)`. XL low-fuel cap (`L260, L288–L292`): `euPerTurbine = round(tightOptPlasma * effTight)`, `magicValue = (fuelValue * 0.005)^2`, `eu_out = floor(eu_raw * min(1, magicValue / euPerTurbine))`. Returns `1:1` depowered fluid.
- **Rotor Wear & Expected Lifetime Metric (`MTEMultiBlockBase.java:L1526–L1540`, `MTEXLTurbineBase.java:L534–L569`, `MachineStats.cfg:L58, L61`):**
  - `damageFactorLow = 5`, `damageFactorHigh = 0.6`.
  - Check interval: `1001` ticks (`mRuntime++ > 1000` -> `1001 / 72000` hours/check), `50%` hit probability per check.
  - Effective `aEUt` for damage: Large = `eu_out`; XL = `floor(eu_out / 5)` (applied to each of 12 rotors).
  - Expected `getDamageToComponent`:
    - Large Steam / HP Steam: tight `1`, loose `0.75` (`nextInt(4) == 0 ? 0 : 1`)
    - Large SC Steam (`L123`): tight `2`, loose `0.5` (`nextInt(2) == 0 ? 0 : 1`)
    - Large Gas / Plasma: `1`
    - XL Steam / HP Steam / SC Steam: tight `1`, loose `0.75`
    - XL Gas (`L315`): `0.75` (always) · XL Plasma: `1`
  - `baseHitDmg = floor(min(eutDmg / 5, eutDmg ^ 0.6))`
  - `expDmgPerCheck = 0.5 * expCompDmg * baseHitDmg`
  - **`rotor_lifetime` (hours):** `(MaxDamage / expDmgPerCheck) * (1001 / 72000)`
  - Optional wear consumption (`model_rotor_wear`, default `false`): `(isXL ? 12 : 1) / (rotor_lifetime * 3600) * craft_time` rotors per craft.
- **Verified rotor material stats (`MaterialsInit.java`):**
  - `Bronze` (`L5908`: 192, 2, 6), `Steel` (`L9396`: 512, 3, 6), `Magnalium` (`L6716`: 256, 2, 6), `StainlessSteel` (`L9371`: 480, 4, 7), `Titanium` (`L1825`: 1600, 3, 7), `DamascusSteel` (`L10296`: 1280, 3, 8), `TungstenSteel` (`L11712`: 2560, 4, 8), `TungstenCarbide` (`L11688`: 1280, 4, 14), `VibrantAlloy` (`L12595`: 4048, 4, 18), `HSSG` (`L12123`: 4000, 3, 10), `HSSE` (`L12363`: 10240, 7, 32), `HSSS` (`L12389`: 10240, 8, 32), `Oriharukon` (`L1290`: 10240, 5, 32), `Adamantium` (`L2774`: 8192, 10, 32; turb `1/5/1`), `Duranium` (`L3253`: 40960, 11, 32; turb `16/16/1`), `Draconium` (`L2453`: 32768, 7, 20), `DraconiumAwakened` (`L2478`: 65536, 9, 40), `Neutronium` (`L1183`: 655360, 6, 24), `CosmicNeutronium` (`L13432`: 163840, 12, 96; turb `6/6/3`), `Ichorium` (`L13460`: 850000, 12, 32; turb `6/6/3`), `Infinity` (`L13486`: 2621440, 17, 256), `TranscendentMetal` (`L15875`: 7864320, 22, 290), `SpaceTime` (`L15854`: 10485760, 24, 320).

---

## 4. Active Large Boilers (`15529–15532`), Thermal Boiler (`15557`) & Extreme Heat Exchanger (`D37–D39`)

### 4.1 Large Boilers (`gt_large_boiler`, `MTELargeBoilerBase.java:L85–L115, L390–L490, L591–L600`, `MTELargeBoiler*.java`, `LargeBoilerFuelBackend.java:L160–L174`, `Pollution.cfg:L99, L108, L111, L114`)
- `recipe.time_raw` in `largeBoilerFakeFuels` = Steel Boiler burn duration in ticks (`correctedBurnTime`).
- `superToNormalSteam = 3` (`STEAM_DIVISOR_SUPERHEATED = 3`, `STEAM_PER_WATER = 160`).
- Per boiler machine at 100% steady-state warmup (`burnDecrease = 2`, single fuel):
  - **Large Bronze Boiler (`15529`):** `EUT=480`, `time_mult=2.0`, `960 L/t` (`19,200 L/s`) Steam, `6 L/t` (`120 L/s`) Water, `200` gibbl/s pollution.
  - **Large Steel Boiler (`15530`):** `EUT=1200`, `time_mult=1.0`, `2,400 L/t` (`48,000 L/s`) Steam, `15 L/t` (`300 L/s`) Water, `400` gibbl/s pollution.
  - **Large Titanium Boiler (`15531`):** `EUT=4800`, `superheated=true`, `time_mult=0.3`, `3,200 L/t` (`64,000 L/s`) SH Steam, `20 L/t` (`400 L/s`) Water, `800` gibbl/s pollution.
  - **Large Tungstensteel Boiler (`15532`):** `EUT=19200`, `superheated=true`, `time_mult=0.15`, `12,800 L/t` (`256,000 L/s`) SH Steam, `80 L/t` (`1,600 L/s`) Water, `1,600` gibbl/s pollution.

### 4.2 Thermal Boiler (`gt_thermal_boiler`, `MTEThermalBoiler.java:L76, L140–L250`, `ItemLavaFilter.java:L28, L55`)
- Consumes `ceil(steam_out / 160)` L Water per craft (`L236`), `0` pollution.
- Without Lava Filter, all item outputs except Obsidian are suppressed (`L147–L153, L191–L199`).
- Lava Filter wear: `lavaFilterResilience = 30` (`1/30` chance of `1` damage per craft, `L76, L226`) × `100` durability (`maxDamage = 99`, `maxDurability = 100`, `ItemLavaFilter.java:L28, L55`) = **`1 / 3,000` Lava Filter per craft** (`1/3,000` /s on standard 1 s recipes).

### 4.3 Extreme Heat Exchanger (`gt_ehe`, `MTEExtremeHeatExchanger.java:L67, L267–L334`, `ExtremeHeatExchangerRecipe.java:L36–L58`)
- Cycle duration = `20` ticks (`1 s`, `L288`), `0` pollution.
- `penalty_per_config = 0.015` (`1.5%` efficiency loss per circuit step above `1` for circuits `1..24`, `L67, L278`).
- `getUnitSteamPower`: `steam = 0.5`, `ic2superheatedsteam / supercriticalsteam / densesupercriticalsteam = 1.0` (`L329–L332`).
- **Superheated / Supercritical mode (`ehe_is_superheated = true`):** `flow = ehe_max_consume`, `eff = 1 - 0.015 * (circuit - 1)`, `mEUt = floor(ehe_base_eut * eff)`.
- **Normal Steam mode (`ehe_is_superheated = false`):** `flow = max(1, ehe_threshold - 1)`, `eff = 1.0`, `mEUt = floor(ehe_base_eut * flow / ehe_max_consume)`.
- Per tick (`L302–L315`): `water_per_t = floor(floor(mEUt / unit_steam_power) / 160)`, `steam_per_t = is_plasma ? floor(water_per_t * 160 / 1000) : water_per_t * 160` -> multiplied by `20` per 1 s cycle.

---

## 5. Nuclear & Naquadah Reactors (`gt_lnr`, `gt_lftr`, `gt_thtr`, `gt_htgr`, `gt_ic2_nuke`, `D7`, `D40`)

### 5.1 Large Naquadah Reactor (`gt_lnr`, `MTELargeNaquadahReactor.java:L69–L110, L208–L311`, `GGConfigLoader.java:L14–L19`)
- Mandatory `Liquid Air` consumption: `2,400` L/s (`GGConfigLoader.java:L14`, `L238–L239`).
- Coolants (`L69–L70, L104–L107`, `GGConfigLoader.java:L18`):
  - None: `100%` (0 L/s)
  - IC2 Coolant: `105%` (`1,000` L/s)
  - Super Coolant: `150%` (`1,000` L/s)
  - Gelid Cryotheum: `275%` (`1,000` L/s)
  - Molten Tachyon (`Time`): `500%` (`20` L/s)
- Excited Liquids (`L71–L72, L92–L96`, `GGConfigLoader.java:L19`):
  - None: `1×` (0 L/s)
  - Molten Caesium: `2×` (`180` L/s)
  - Molten Uranium-235: `3×` (`180` L/s)
  - Molten Naquadah: `4×` (`20` L/s)
  - Molten Atomic Separation Catalyst: `16×` (`20` L/s)
  - Molten Spatially Enlarged Fluid (`Space`): `64×` (`20` L/s)
- Fuel & depleted fluid scale by `times`; `eu_out = floor(basicOutput * eff_pct * times / 100)` EU/t (`L213–L250`). `0` pollution.

### 5.2 Liquid Fluoride Thorium Reactor (`gt_lftr`, `MTENuclearReactor.java:L78, L332, L382–L383, L523–L533`, `RecipeLoaderLFTR.java:L70–L106`)
- `eu_out = LFTR_OUTPUT_POWER * 4` EU/t (`T1: 32,768`, `T2: 131,072`, `T3: 524,288` EU/t; `L383`).
- `craft_time = 2,000` ticks (`100 s`).
- Steady-state `Uranium-233` fluid byproduct (`L78, L527–L529`): `1/300` chance per tick of `randInt(1, 10)` L (mean `5.5` L) = `5.5 / 300 L/t = 11 / 30 L/s` (`36.667` L per 100 s cycle).
- Base pollution: `4,000` gibbl/s × muffler factor (`L332`).

### 5.3 Thorium High Temperature Reactor (`gt_thtr`, `MTEThoriumHighTempReactor.java:L79–L85, L263–L336`, `TierEU.java:L30`)
- `MAX_CAPACITY = 675,000`, `MIN_CAPACITY_TO_START = 100,000` (`>= 15%`), `OPERATION_DURATION_TICKS = 648,000` (`32,400 s` = `9 h`), `POWER_USAGE = TierEU.RECIPE_IV / 2 = 3,840` EU/t, `COOLANT_PER_TICK = 4,800` L/t.
- `fuelSupply = floor(675000 * fill_pct / 100)`, `base = (fuelSupply - 100000) / 57500`, `eff = min(base^2 + 1, 100) / 100` (`L264–L265`).
- Fuel consumed per cycle (`L281`): `toReduce = floor(fuelSupply * 0.005 * eff)` (`3,375` at 100% fill -> `52` burned balls + `47` partial dust/balls).
- IC2 Coolant -> Hot Coolant (`L296, L319–L332`): `floor(4800 * eff)` L/t (`4,800 L/t = 96,000 L/s` at 100% fill).

### 5.4 High Temperature Gas-Cooled Reactor (`gt_htgr`, `MTEHighTempGasCooledReactor.java:L168–L195, L573–L750`, `HTGRLoader.java:L184–L247`)
- `MAX_CAPACITY = 10,000`, `MIN_CAPACITY = 100` (`>= 1%`), `HELIUM_NEEDED = 512,000`, `HELIUM_LOST_PER_CYCLE = 0.0005` (`256` L Helium/cycle), `POWER_USAGE = floor(7680 * 0.2) = 1,536` EU/t.
- `CONVERSION_FACTOR = pi - 3 = 0.0014159265358979324` (`L173`).
- `fuelSupply = floor(10000 * fill_pct / 100)`, `eff = 0.1 + (1 - (1 - fuelSupply / 10000)^3) * 0.9` (`L578`).
- `toReduce = fuelSupply * CONVERSION_FACTOR * eff`, `remFuel = max(0, fuelSupply - toReduce)` (`L583, L609`).
- Material properties `(base, mult, exp)` (`L596–L645`): `fMult = 1 + (mult - 1) * (fuelSupply / 10000)`, `fExp = 1 + (exp - 1) * (fuelSupply / 10000)`, `energyMult = base * fMult^fExp`, `timeMult = 1 / fExp^2`.
- `maxProg = floor(timeMult * (2000 + 18000 * eff))` (`L665`).
- `coolant_per_t = floor(energyMult * 0.5 * remFuel)` (IC2 Coolant -> Hot Coolant), `water_per_t = floor(energyMult * 0.1 * remFuel)` (Distilled Water -> `160×` Steam) (`L647–L653, L716, L739`).
- Progress speedup per tick (`L719, L742`): `step = 1 + (htgr_coolant ? floor(maxProg * 0.0035) : 0) + (htgr_water ? floor(maxProg * 0.0015) : 0)` -> effective `dur_ticks = max(1, ceil(maxProg / step))`.

### 5.5 IC2 Nuclear Fuel Rods (`gt_ic2_nuke`, `ItemRadioactiveCellIC.java:L30–L72, L135–L139`, `ItemBreederCell.java:L40–L65`, `LoaderGTBlockFluid.java:L243–L732`)
- Standard fuel rods tick once per reactor second (`20` ticks), depleting after `maxDamage` seconds (`maxDamage * 20` ticks):
  - `Thorium` (1/2/4): `50,000 s` · `Uranium` (1/2/4): `20,000 s` · `MOX` (1/2/4): `10,000 s`
  - `High Density Uranium` (1/2/4): `70,000 s` · `High Density Plutonium` (1/2/4): `70,000 s`
  - `Excited Uranium` (1/2/4): `6,000 s` · `Excited Plutonium` (1/2/4): `10,000 s`
  - `Naquadah` (1/2/4/Core 32): `100,000 s` · `Naquadria` (1/2/4): `100,000 s` · `Tiberium` (1/2/4): `50,000 s`
- Breeder cells (`RodLithium` -> Tritium, `RodGlowstone` -> Sunnarium): require `10,000` neutron pulses (`L249, L261`) -> `ceil(10000 / pulses_per_s)` seconds.
- Manual `reactor_eut` (`0..100,000` EU/t, default `0`, `D7`) represents per-rod EU/t contribution for user reactor layouts.
