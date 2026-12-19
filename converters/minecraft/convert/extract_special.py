"""Extract synthesized GTNH 2.9.2 subsystems:
- Ore Drilling Plant veins from OreMixes.java (D52)
- Fluid Drilling Rig & Infinite Oil/Fluid Drilling Rig veins from UndergroundFluidNames.java (D53)
- Extreme Entity Crusher (EEC) mob drops from NESQL MOB_INFO (D55)
- Thaumcraft 69 Essentia, 6 Primal Vis, 63 Essentia Centrifuge, curated Essentia Smelting,
  and aspectrecipeindex -> essentia/vis mapping for all 2,116 Crucible/Infusion/Arcane recipes (D48-D49)
- Complete Botania (14 individual Generating Flora, Black Lotus, Mana Fluxfield, Mana Pool Infusion/Alchemy/Conjuration,
  Pure Daisy, Petal Apothecary, Runic Altar, Terrestrial Agglomeration Plate, Portal to Alfheim)
- Blood Magic & Blood Arsenal (Blood Altar, Alchemic Chemistry Set, Ritual of Binding)
- WitcheryExtras Witches' Oven (OvenRecipes.java)
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from .filters import merge_duplicate_ports
from .ids import ResourceRegistry, clean_display_name, short_hash, slugify
from .nesql import NESQLData

# GT5u custom aspects registered in GTThaumcraftCompat.java:L115-L144
_GT_CUSTOM_ASPECT_ALIAS: dict[str, str] = {
    "custom1": "aequalitas",
    "custom2": "vesania",
    "custom3": "primordium",
    "custom4": "astrum",
    "custom5": "gloria",
}

_MOD_ENUM_MAP: dict[str, str] = {
    "Minecraft.ID": "minecraft",
    "BloodMagic.ID": "AWWayofTime",
    "BloodArsenal.ID": "BloodArsenal",
    "Thaumcraft.ID": "Thaumcraft",
    "Botania.ID": "Botania",
    "IndustrialCraft2.ID": "IC2",
    "GregTech.ID": "gregtech",
    "NewHorizonsCoreMod.ID": "dreamcraft",
    "ForbiddenMagic.ID": "ForbiddenMagic",
    "Witchery.ID": "witchery",
    "AppliedEnergistics2.ID": "appliedenergistics2",
    "EnderIO.ID": "EnderIO",
    "BiomesOPlenty.ID": "BiomesOPlenty",
    "Natura.ID": "Natura",
    "TwilightForest.ID": "TwilightForest",
    "TinkerConstruct.ID": "TConstruct",
    "ExtraUtilities.ID": "ExtraUtilities",
    "Forestry.ID": "Forestry",
    "Railcraft.ID": "Railcraft",
    "PamsHarvestCraft.ID": "harvestcraft",
    "HardcoreEnderExpansion.ID": "HardcoreEnderExpansion",
    "Automagy.ID": "Automagy",
    "ThaumicTinkerer.ID": "ThaumicTinkerer",
    "ThaumicBases.ID": "thaumicbases",
    "ThaumicHorizons.ID": "ThaumicHorizons",
    "WitchingGadgets.ID": "WitchingGadgets",
    "GalacticraftCore.ID": "GalacticraftCore",
    "GalacticraftMars.ID": "GalacticraftMars",
    "Avaritia.ID": "Avaritia",
    "BartWorks.ID": "bartworks",
    "GTPlusPlus.ID": "miscutils",
    "GoodGenerator.ID": "GoodGenerator",
    "TecTech.ID": "tectech",
    "EtFuturumRequiem.ID": "etfuturum",
    "RandomThings.ID": "RandomThings",
    "OpenBlocks.ID": "OpenBlocks",
    "Chisel.ID": "chisel",
    "MagicBees.ID": "MagicBees",
    "ProjectRedCore.ID": "ProjRed|Core",
    "ProjectRedExploration.ID": "ProjRed|Exploration",
}


def extract_ore_drilling_recipes(
    gt5_root: Path,
    nesql: NESQLData,
    registry: ResourceRegistry,
) -> list[dict[str, Any]]:
    """Extract OreMixes.java veins as Ore Drilling Plant recipes (D52)."""
    ore_mixes_path = gt5_root / "src/main/java/gregtech/api/enums/OreMixes.java"
    if not ore_mixes_path.exists():
        return []
    txt = ore_mixes_path.read_text(encoding="utf-8", errors="replace")

    entries = re.split(r"\n\s*([A-Za-z0-9_]+)\s*\(\s*new\s+OreMixBuilder\s*\(", txt)
    recipes: list[dict[str, Any]] = []
    for i in range(1, len(entries) - 1, 2):
        vein_name = entries[i]
        body = entries[i + 1]
        roles = [
            ("primary", 0.45),
            ("secondary", 0.25),
            ("inBetween", 0.15),
            ("sporadic", 0.15),
        ]
        outs: list[dict[str, Any]] = []
        seen_res: set[str] = set()
        for role, weight in roles:
            m = re.search(rf"\.{role}\s*\(\s*([A-Za-z0-9_.]+)\s*\)", body)
            if not m:
                continue
            mat = m.group(1).split(".")[-1]
            iid = None
            for prefix in ("crushed", "ore", "dust"):
                ig = nesql.oredict_by_name.get(f"{prefix}{mat}")
                if ig and nesql.item_group_stacks.get(ig):
                    iid = nesql.item_group_stacks[ig][0][0]
                    break
            if iid:
                rid = registry.get_or_register_item(iid)
                if rid and rid not in seen_res:
                    seen_res.add(rid)
                    outs.append({"resource": rid, "amount": 1, "chance": weight})
        if not outs:
            continue
        pretty = re.sub(r"([a-z])([A-Z])", r"\1 \2", vein_name).replace("_", " ").strip()
        recipes.append({
            "id": f"ore-drill-{slugify(vein_name)}-{short_hash(vein_name, 6)}",
            "name": f"Ore Vein: {pretty}",
            "category": "ore-drilling",
            "machines": ["ore-drilling-plant"],
            "time": 960,
            "in": [],
            "out": outs,
            "attrs": {"min_tier": 2},
        })
    return recipes


def extract_fluid_drilling_recipes(
    gt5_root: Path,
    nesql: NESQLData,
    registry: ResourceRegistry,
) -> list[dict[str, Any]]:
    """Extract UndergroundFluidNames.java fluids as Fluid Drilling Rig recipes (D53)."""
    uf_path = gt5_root / "src/main/java/gregtech/api/enums/UndergroundFluidNames.java"
    if not uf_path.exists():
        return []
    txt = uf_path.read_text(encoding="utf-8", errors="replace")

    by_iname: dict[str, str] = {}
    for fid, row in nesql.fluids.items():
        iname = row[1].lower()
        if iname not in by_iname or row[3] in ("gregtech", "IC2", "minecraft"):
            by_iname[iname] = fid

    recipes: list[dict[str, Any]] = []
    for m in re.finditer(r'([A-Za-z0-9_]+)\s*\(\s*"([^"]+)"', txt):
        enum_name, fluid_iname = m.group(1), m.group(2)
        fid = by_iname.get(fluid_iname.lower())
        if not fid:
            continue
        rid = registry.get_or_register_fluid(fid)
        if not rid:
            continue
        fname = registry.resources[rid]["name"]
        recipes.append({
            "id": f"fluid-drill-{slugify(enum_name)}-{short_hash(fluid_iname, 6)}",
            "name": f"Drill: {fname}",
            "category": "fluid-drilling",
            "machines": ["fluid-drilling-rig", "infinite-fluid-drilling-rig"],
            "time": 160,
            "in": [],
            "out": [{"resource": rid, "amount": 1, "chance": 1.0}],
            "attrs": {"min_tier": 2},
        })
    return recipes


def extract_space_pumping_recipes(
    gt5_root: Path,
    nesql: NESQLData,
    registry: ResourceRegistry,
) -> list[dict[str, Any]]:
    """Extract all Space Elevator Pumping Module recipes from SpacePumpingRecipes.java
    (TileEntityModulePump.java:L60, L214-L268: 1,966,080 EU/t per parallel, 20 ticks).
    """
    sp_path = gt5_root / "src/main/java/gtnhintergalactic/recipe/SpacePumpingRecipes.java"
    if not sp_path.exists():
        return []
    txt = sp_path.read_text(encoding="utf-8", errors="replace")

    by_iname: dict[str, str] = {}
    for fid, row in nesql.fluids.items():
        iname = row[1].lower()
        if iname not in by_iname or row[3] in ("gregtech", "IC2", "minecraft", "bartworks", "miscutils"):
            by_iname[iname] = fid

    _MAT_FLUID_ALIASES: dict[str, list[str]] = {
        "chlorobenzene": ["chlorobenzene"],
        "oilextraheavy": ["liquid_extra_heavy_oil", "oil_extra_heavy"],
        "lava": ["lava"],
        "naturalgas": ["gas_natural_gas", "naturalgas"],
        "sulfuricacid": ["sulfuricacid"],
        "oil": ["oil"],
        "oilheavy": ["liquid_heavy_oil", "oil_heavy"],
        "oilmedium": ["liquid_medium_oil", "oil_medium"],
        "oillight": ["liquid_light_oil", "oil_light"],
        "carbonmonoxide": ["carbonmonoxide"],
        "helium3": ["helium-3", "helium_3", "helium3"],
        "saltwater": ["saltwater"],
        "helium": ["helium"],
        "liquidoxygen": ["liquid_oxygen", "liquidoxygen"],
        "neon": ["neon"],
        "argon": ["argon"],
        "krypton": ["krypton"],
        "methane": ["methane"],
        "hydricsulfide": ["liquid_hydricsulfur", "hydrogensulfide", "hydricsulfide"],
        "ethane": ["ethane"],
        "deuterium": ["deuterium"],
        "tritium": ["tritium"],
        "ammonia": ["ammonia"],
        "xenon": ["xenon"],
        "ethylene": ["ethylene"],
        "hydrofluoricacid": ["hydrofluoricacid_gt5u", "hydrofluoricacid"],
        "fluorine": ["fluorine"],
        "nitrogen": ["nitrogen"],
        "oxygen": ["oxygen"],
        "hydrogen": ["hydrogen"],
        "liquidair": ["liquid_air", "liquidair"],
        "radon": ["radon"],
    }

    def _resolve_fluid(expr: str) -> tuple[str | None, int]:
        m = re.search(r'FluidRegistry\.getFluidStack\s*\(\s*"([^"]+)"\s*,\s*([0-9_]+)\s*\)', expr)
        if m:
            return by_iname.get(m.group(1).lower()), int(m.group(2).replace("_", ""))
        m = re.search(r'GTModHandler\.getDistilledWater\s*\(\s*([0-9_]+)\s*\)', expr)
        if m:
            return by_iname.get("ic2distilledwater"), int(m.group(1).replace("_", ""))
        m = re.search(r'(?:Materials|WerkstoffLoader)\.([A-Za-z0-9_]+)\.get(Fluid|Gas|Molten|FluidOrGas)\s*\(\s*([0-9_]+)\s*\)', expr)
        if m:
            mat, kind, amt = m.group(1).lower(), m.group(2), int(m.group(3).replace("_", ""))
            cands: list[str] = []
            if kind == "Molten":
                cands.extend([f"molten.{mat}", f"{mat}.molten"])
            else:
                cands.extend(_MAT_FLUID_ALIASES.get(mat, []))
                cands.extend([mat, f"gas_{mat}", f"liquid_{mat}"])
            for c in cands:
                if c in by_iname:
                    return by_iname[c], amt
        return None, 0

    recipes: list[dict[str, Any]] = []
    for m in re.finditer(r"RECIPES\.put\s*\(\s*Pair\.of\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)\s*,\s*([^;]+)\)\s*;", txt):
        planet_t, gas_id, expr = int(m.group(1)), int(m.group(2)), m.group(3).strip()
        fid, amt = _resolve_fluid(expr)
        if not fid or amt <= 0:
            continue
        rid = registry.get_or_register_fluid(fid)
        if not rid:
            continue
        fname = registry.resources[rid]["name"]
        recipes.append({
            "id": f"space-pump-t{planet_t}-g{gas_id}-{short_hash(f'{planet_t}:{gas_id}:{fid}', 6)}",
            "name": f"Space Pump (T{planet_t} #{gas_id}): {fname}",
            "category": "gt-spacepumping",
            "machines": ["space-pump"],
            "time": 20,
            "in": [],
            "out": [{"resource": rid, "amount": amt, "chance": 1.0}],
            "attrs": {
                "min_tier": 9,
                "eut": 1966080,
                "min_module_tier": 1,
            },
        })
    return recipes


def extract_thtr_recipes(
    nesql: NESQLData,
    registry: ResourceRegistry,
) -> list[dict[str, Any]]:
    """Synthesize the Thorium High Temperature Reactor (THTR) TRISO pebble burn recipe
    (MTEThoriumHighTempReactor.java:L79-L85, L248-L336).
    """
    fuel_iid = "i~bartworks~bw.THTRMaterials~4"
    burned_ball_iid = "i~bartworks~bw.THTRMaterials~5"
    burned_pebble_iid = "i~bartworks~bw.THTRMaterials~6"
    if not all(k in nesql.items for k in (fuel_iid, burned_ball_iid, burned_pebble_iid)):
        return []
    r_fuel = registry.get_or_register_item(fuel_iid)
    r_ball = registry.get_or_register_item(burned_ball_iid)
    r_pebble = registry.get_or_register_item(burned_pebble_iid)
    if not (r_fuel and r_ball and r_pebble):
        return []
    return [{
        "id": "gt-thtr-triso-pebble",
        "name": "THTR: TRISO Pebble Burn",
        "category": "gt-thtr",
        "machines": ["thtr"],
        "time": 648000,
        "in": [{"resource": r_fuel, "amount": 1, "attrs": {"is_fuel_in": True}}],
        "out": [
            {"resource": r_ball, "amount": 1, "attrs": {"is_thtr_burned_balls": True}},
            {"resource": r_pebble, "amount": 1, "attrs": {"is_thtr_burned_dust": True}},
        ],
        "attrs": {
            "min_tier": 5,
            "eut": 3840,
        },
    }]


def _merge_eec_ports(ports: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge any duplicate-resource EEC output ports cleanly so V-W-3 never triggers.

    Combines exact expected yields per operation:
      - If both are lootable (same formula `amount * (chance + 0.5 * L)`):
        amount = a1 + a2, chance = (a1*p1 + a2*p2) / (a1 + a2).
      - If both are non-lootable static chances:
        expected = a1*p1 + a2*p2 -> (1, expected) if <= 1 else (round(expected, 4), 1.0).
      - If mixed (one lootable + one non-lootable rare drop of the same item):
        keep lootable flag and fold the non-lootable expected yield into `chance`
        (`chance = (a1*p1 + a2*p2) / a1`) or scale `amount` if `chance > 1`.
    """
    by_res: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for p in ports:
        rid = p["resource"]
        if rid not in by_res:
            by_res[rid] = dict(p)
            order.append(rid)
            continue
        cur = by_res[rid]
        a1 = float(cur["amount"])
        p1 = float(cur.get("chance", 1.0))
        a2 = float(p["amount"])
        p2 = float(p.get("chance", 1.0))
        c_attrs = dict(cur.get("attrs") or {})
        p_attrs = dict(p.get("attrs") or {})
        l1 = bool(c_attrs.get("is_lootable"))
        l2 = bool(p_attrs.get("is_lootable"))
        lpl1 = float(c_attrs.get("looting_chance_per_level", 0.0))
        lpl2 = float(p_attrs.get("looting_chance_per_level", 0.0))

        if lpl1 > 0 or lpl2 > 0:
            c_attrs["looting_chance_per_level"] = round(lpl1 * a1 + lpl2 * a2, 5)
            cur["amount"] = 1
            cur.pop("chance", None)
            cur["attrs"] = c_attrs
        elif l1 and l2:
            tot_a = a1 + a2
            avg_p = (a1 * p1 + a2 * p2) / tot_a
            cur["amount"] = int(tot_a) if tot_a == int(tot_a) else round(tot_a, 4)
            if avg_p >= 1.0:
                cur["amount"] = round(a1 * p1 + a2 * p2, 4)
                cur.pop("chance", None)
            else:
                cur["chance"] = round(avg_p, 5)
        elif not l1 and not l2:
            exp = a1 * p1 + a2 * p2
            if exp <= 1.0:
                cur["amount"] = 1
                cur["chance"] = round(exp, 5)
            else:
                cur["amount"] = round(exp, 4)
                cur.pop("chance", None)
        else:
            # Mixed lootable + non-lootable: preserve lootable roll count
            la, lp = (a1, p1) if l1 else (a2, p2)
            na, np = (a2, p2) if l1 else (a1, p1)
            eff_p = lp + (na * np) / la
            c_attrs["is_lootable"] = True
            cur["attrs"] = c_attrs
            if eff_p <= 1.0:
                cur["amount"] = int(la) if la == int(la) else round(la, 4)
                cur["chance"] = round(eff_p, 5)
            else:
                cur["amount"] = round(la * eff_p, 4)
                cur.pop("chance", None)
    return [by_res[r] for r in order]


def extract_eec_recipes(
    nesql: NESQLData,
    registry: ResourceRegistry,
    mobsinfo_dir: Path | None = None,
    eec_dump_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Extract Extreme Entity Crusher (EEC) mob drop recipes (D55).

    Prefers the authoritative runtime dump `eec_mob_drops.json` (exported directly from
    `kubatech.loaders.MobHandlerLoader.recipeMap` in GTNH 2.9.2, capturing all Mobs-Info
    `ExtraLoader` / `LivingDropsEvent` drops, `infernalityAllowed`, `alwaysInfernal`,
    `playerOnly`, `lootable`, and `chanceModifiers`). Falls back to NESQL `MOB_INFO` if
    `eec_mob_drops.json` is absent. Applies `mobsinfo.cfg` `MobBlacklist` and KubaTech's
    `playerOnlyDropsModifier = 0.1` (`MobHandlerLoader.java:L118-L121`).
    """
    blacklist: set[str] = set()
    if mobsinfo_dir is not None:
        cfg_path = mobsinfo_dir / "mobsinfo.cfg"
        if cfg_path.exists():
            m_bl = re.search(r"S:MobBlacklist <(.*?)>", cfg_path.read_text(encoding="utf-8", errors="replace"), re.S)
            if m_bl:
                blacklist = {line.strip() for line in m_bl.group(1).splitlines() if line.strip()}

    recipes: list[dict[str, Any]] = []

    if eec_dump_path is not None and eec_dump_path.exists():
        # Build fast NESQL lookup: (modid:internal_name.lower(), meta) -> [(item_id, nbt)]
        nesql_by_key: dict[tuple[str, int], list[tuple[str, str]]] = {}
        for iid, (_img, name, dmg, _loc, mod_id, nbt, _unloc) in nesql.items.items():
            nesql_by_key.setdefault((f"{mod_id}:{name}".lower(), int(dmg)), []).append((iid, nbt or ""))

        def _resolve_drop_item(item_name: str, meta: int, nbt: str | None) -> str | None:
            cands = nesql_by_key.get((item_name.lower(), int(meta)))
            if not cands:
                return None
            nbt_s = (nbt or "").strip()
            # 1. Exact NBT match when drop specifies meaningful NBT (e.g. Thaumcraft Wisp Essence aspect)
            if nbt_s and nbt_s != "{}":
                for iid, cand_nbt in cands:
                    if cand_nbt == nbt_s:
                        return registry.get_or_register_item(iid)
            # 2. Prefer non-NBT base item (avoids registering cosmetic/damaged equipment NBT duplicates)
            for iid, cand_nbt in cands:
                if not cand_nbt:
                    return registry.get_or_register_item(iid)
            return registry.get_or_register_item(cands[0][0])

        raw_mobs = json.loads(eec_dump_path.read_text(encoding="utf-8"))
        for m in sorted(raw_mobs, key=lambda x: x.get("mobKey", "")):
            if not m.get("isUsableInVial", True):
                continue
            mob_key = str(m.get("mobKey", "")).strip()
            if not mob_key or mob_key in blacklist:
                continue
            loc_name = str(m.get("localizedName") or mob_key)
            health = float(m.get("maxHealth", 20.0) or 20.0)
            always_infernal = bool(m.get("alwaysInfernal", False))
            infernality_allowed = bool(m.get("infernalityAllowed", True))

            outs: list[dict[str, Any]] = []
            for d in m.get("mOutputs") or []:
                item_name = str(d.get("item") or "")
                meta = int(d.get("meta", 0) or 0)
                stack_size = int(d.get("stackSize", 1) or 1)
                if not item_name or stack_size <= 0:
                    continue
                raw_chance = int(d.get("chance", 0) or 0)
                player_only = bool(d.get("playerOnly", False))
                lootable = bool(d.get("lootable", False))
                cm_text = " || ".join(d.get("chanceModifiers") or [])

                if raw_chance > 0:
                    # KubaTech MobHandlerLoader.java:L118-L120:
                    # if (o.playerOnly) { chance = max(1, (int)(chance * 0.1)); }
                    eff_chance = max(1, int(raw_chance * 0.1)) if player_only else raw_chance
                    prob = round(min(1.0, eff_chance / 10000.0), 5)
                    rid = _resolve_drop_item(item_name, meta, d.get("nbt"))
                    if not rid:
                        continue
                    port: dict[str, Any] = {"resource": rid, "amount": stack_size}
                    if prob < 1.0:
                        port["chance"] = prob
                    if lootable:
                        port["attrs"] = {"is_lootable": True}
                    outs.append(port)
                elif "Each level of Looting gives 5.0%" in cm_text:
                    # ForbiddenMagic Greed Shard: 0% base + 5% per Looting level (active in EEC)
                    rid = _resolve_drop_item(item_name, meta, d.get("nbt"))
                    if not rid:
                        continue
                    outs.append({
                        "resource": rid,
                        "amount": stack_size,
                        "attrs": {"looting_chance_per_level": 0.05},
                    })
                elif item_name == "ThaumicTinkerer:kamiResource":
                    # KAMI Nether Shard (6.25% in Nether) & Ender Shard (3.12% in The End)
                    kami_prob = 0.0625 if "Nether dimension" in cm_text else (0.0312 if "The End dimension" in cm_text else 0.0)
                    if kami_prob > 0:
                        rid = _resolve_drop_item(item_name, meta, d.get("nbt"))
                        if rid:
                            outs.append({"resource": rid, "amount": stack_size, "chance": kami_prob})

            outs = _merge_eec_ports(outs)
            if not outs:
                continue
            pretty = clean_display_name(loc_name, mob_key)
            recipes.append({
                "id": f"eec-{slugify(mob_key)}-{short_hash(mob_key, 6)}",
                "name": f"EEC: {pretty}",
                "category": "eec",
                "machines": ["extreme-entity-crusher"],
                "time": 20,
                "in": [],
                "out": outs,
                "attrs": {
                    "min_tier": 4,
                    "eut": 1920,
                    "mob_max_health": max(1.0, health),
                    "always_infernal": always_infernal,
                    "infernality_allowed": infernality_allowed,
                },
            })
        return recipes

    # Fallback: NESQL MOB_INFO_DROPS (when eec_mob_drops.json is unavailable)
    for mi_id, (mob_id, soul_vial_usable, always_infernal) in sorted(nesql.mob_infos.items()):
        if not soul_vial_usable:
            continue
        parts = mob_id.split("~")
        if len(parts) >= 3:
            mob_key = parts[2] if parts[1] == "minecraft" else f"{parts[1]}.{parts[2]}"
            if mob_key in blacklist:
                continue
        mob = nesql.mobs.get(mob_id)
        if mob is None:
            continue
        loc_name, _mod_id, _img, health = mob
        drops = nesql.mob_drops.get(mi_id, [])
        if not drops:
            continue
        outs = []
        for item_id, lootable, player_only, prob, stack_size, _dtype in drops:
            if prob <= 0 or stack_size <= 0:
                continue
            rid = registry.get_or_register_item(item_id)
            if not rid:
                continue
            eff_prob = max(0.0001, prob * 0.1) if player_only else prob
            port = {
                "resource": rid,
                "amount": stack_size,
                "chance": round(min(1.0, eff_prob), 5),
            }
            if lootable:
                port["attrs"] = {"is_lootable": True}
            outs.append(port)
        outs = _merge_eec_ports(outs)
        if not outs:
            continue
        pretty = clean_display_name(loc_name, mob_id)
        recipes.append({
            "id": f"eec-{slugify(mob_id)}-{short_hash(mi_id, 6)}",
            "name": f"EEC: {pretty}",
            "category": "eec",
            "machines": ["extreme-entity-crusher"],
            "time": 20,
            "in": [],
            "out": outs,
            "attrs": {
                "min_tier": 4,
                "eut": 1920,
                "mob_max_health": max(1.0, float(health)),
                "always_infernal": bool(always_infernal),
                "infernality_allowed": True,
            },
        })
    return recipes


def extract_bee_recipes(
    nesql: NESQLData,
    registry: ResourceRegistry,
    bees_dump_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Extract steady-state Forestry / ExtraBees / MagicBees / GT5u / GT++ bee comb & specialty
    production recipes from `raw/minecraft/GTNH-2.9.2/bees_dump.json` (exported from
    `BeeManager.beeRoot.getIndividualTemplates()`).

    Each species emits 1 recipe shared across:
      `["industrial-apiary", "mega-apiary", "alveary", "apiary"]`
    with exact base product chances (normal products roll primary `c` + secondary `c/2` for a
    pure-bred queen; specialty ports have `is_specialty: true` and roll primary `c` when jubilant).
    """
    if bees_dump_path is None or not bees_dump_path.exists():
        return []

    nesql_by_key: dict[tuple[str, int], list[tuple[str, str]]] = {}
    for iid, (_img, name, dmg, _loc, mod_id, nbt, _unloc) in nesql.items.items():
        nesql_by_key.setdefault((f"{mod_id}:{name}".lower(), int(dmg)), []).append((iid, nbt or ""))

    def _resolve_item(item_name: str, meta: int, nbt: str | None) -> str | None:
        cands = nesql_by_key.get((item_name.lower(), int(meta)))
        if not cands:
            return None
        nbt_s = (nbt or "").strip()
        if nbt_s and nbt_s != "{}":
            for iid, cand_nbt in cands:
                if cand_nbt == nbt_s:
                    return registry.get_or_register_item(iid)
        for iid, cand_nbt in cands:
            if not cand_nbt:
                return registry.get_or_register_item(iid)
        return registry.get_or_register_item(cands[0][0])

    raw_bees = json.loads(bees_dump_path.read_text(encoding="utf-8"))
    # Detect display-name collisions across bee mods (e.g. Forestry vs ExtraBees vs GT)
    name_counts: dict[str, int] = defaultdict(int)
    for b in raw_bees:
        nm = str(b.get("name") or "").strip()
        if nm:
            name_counts[nm.lower()] += 1

    recipes: list[dict[str, Any]] = []
    for b in sorted(raw_bees, key=lambda x: str(x.get("uid", ""))):
        uid = str(b.get("uid") or "").strip()
        if not uid:
            continue
        raw_name = str(b.get("name") or uid).strip()
        default_speed = max(0.3, float(b.get("defaultSpeed", 0.3) or 0.3))

        outs: list[dict[str, Any]] = []
        seen_rids: set[str] = set()
        for entry in b.get("products") or []:
            item_name = str(entry.get("item") or "")
            meta = int(entry.get("meta", 0) or 0)
            stack_size = int(entry.get("stackSize", 1) or 1)
            chance = float(entry.get("chance", 0.0) or 0.0)
            if not item_name or stack_size <= 0 or chance <= 0:
                continue
            rid = _resolve_item(item_name, meta, entry.get("nbt"))
            if not rid or rid in seen_rids:
                continue
            seen_rids.add(rid)
            port: dict[str, Any] = {"resource": rid, "amount": stack_size}
            if chance < 1.0:
                port["chance"] = round(min(1.0, chance), 5)
            outs.append(port)

        for entry in b.get("specialties") or []:
            item_name = str(entry.get("item") or "")
            meta = int(entry.get("meta", 0) or 0)
            stack_size = int(entry.get("stackSize", 1) or 1)
            chance = float(entry.get("chance", 0.0) or 0.0)
            if not item_name or stack_size <= 0 or chance <= 0:
                continue
            rid = _resolve_item(item_name, meta, entry.get("nbt"))
            if not rid or rid in seen_rids:
                continue
            seen_rids.add(rid)
            port = {
                "resource": rid,
                "amount": stack_size,
                "attrs": {"is_specialty": True},
            }
            if chance < 1.0:
                port["chance"] = round(min(1.0, chance), 5)
            outs.append(port)

        if not outs:
            continue

        pretty = clean_display_name(raw_name, uid)
        if name_counts[raw_name.lower()] > 1:
            mod_prefix = uid.split(".", 1)[0].capitalize()
            pretty = f"{pretty} ({mod_prefix})"

        recipes.append({
            "id": f"bee-{slugify(uid)}-{short_hash(uid, 6)}",
            "name": f"Bee: {pretty}",
            "category": "apiary",
            "machines": ["industrial-apiary", "mega-apiary", "alveary", "apiary"],
            "time": 550,
            "in": [],
            "out": outs,
            "attrs": {
                "min_tier": 0,
                "eut": 0,
                "bee_default_speed": round(default_speed, 4),
            },
        })
    return recipes


def extract_thaumcraft_aspects_and_smelting(
    nesql: NESQLData,
    registry: ResourceRegistry,
) -> tuple[list[dict[str, Any]], dict[str, str], dict[str, str], dict[str, str], dict[str, int]]:
    """Register 69 Essentia + 6 Primal Vis resources, build aspectrecipeindex -> essentia/vis
    substitution maps for all Thaumcraft Crucible/Infusion/Arcane recipes, and emit 63 Essentia
    Centrifuge recipes. (Essentia Smelting is emitted via extract_essentia_smelting_recipes
    once active pack resources are known so every reachable GTNH item with aspects is covered.)
    """
    aspect_to_essentia_id: dict[str, str] = {}
    aspect_name_to_essentia_id: dict[str, str] = {}
    aspect_name_to_vis_id: dict[str, str] = {}

    for aid, (aname, _desc, primal, _icon_id) in sorted(nesql.aspects.items()):
        eid = f"essentia-{slugify(aname)}"
        registry.register_synthetic({
            "id": eid,
            "name": f"{aname} Essentia",
            "kind": "essentia",
            "tags": ["thaumcraft", "essentia"],
            "_aspect_name": aname,
            "_mod": "Thaumcraft",
        })
        aspect_to_essentia_id[aid] = eid
        aspect_name_to_essentia_id[aname.lower()] = eid
        if primal:
            vid = f"vis-{slugify(aname)}"
            registry.register_synthetic({
                "id": vid,
                "name": f"{aname} Vis",
                "kind": "vis",
                "tags": ["thaumcraft", "vis"],
                "_aspect_name": aname,
                "_mod": "Thaumcraft",
            })
            aspect_name_to_vis_id[aname.lower()] = vid

    # Map all 69 NESQL aspectrecipeindex:aspect items -> essentia-* & vis-* (including GT custom1..5)
    aspect_item_to_essentia: dict[str, str] = {}
    aspect_item_to_vis: dict[str, str] = {}
    for iid, rec in nesql.items.items():
        if rec[4].lower() != "aspectrecipeindex":
            continue
        nbt = rec[5] or ""
        m = re.search(r'Aspect:"([^"]+)"', nbt, re.I)
        raw_name = (m.group(1) if m else rec[3]).strip().lower()
        canon_name = _GT_CUSTOM_ASPECT_ALIAS.get(raw_name, raw_name)
        if canon_name in aspect_name_to_essentia_id:
            aspect_item_to_essentia[iid] = aspect_name_to_essentia_id[canon_name]
        if canon_name in aspect_name_to_vis_id:
            aspect_item_to_vis[iid] = aspect_name_to_vis_id[canon_name]

    recipes: list[dict[str, Any]] = []
    stats = {"centrifuge": 0, "essentia_smelting": 0, "mapped_aspect_items": len(aspect_item_to_essentia)}

    # 63 Essentia Centrifuge recipes (compound aspect -> 2 component aspects, 50% each)
    for aid, comps in sorted(nesql.aspect_components.items()):
        if len(comps) < 2:
            continue
        eid_in = aspect_to_essentia_id.get(aid)
        if not eid_in:
            continue
        outs: list[dict[str, Any]] = []
        for c_aid in sorted(comps):
            c_eid = aspect_to_essentia_id.get(c_aid)
            if c_eid:
                outs.append({"resource": c_eid, "amount": 1, "chance": 0.5})
        if not outs:
            continue
        aname = nesql.aspects[aid][0]
        recipes.append({
            "id": f"tc-centrifuge-{slugify(aname)}",
            "name": f"Centrifuge: {aname}",
            "category": "thaumcraft-essentia",
            "machines": ["essentia-centrifuge"],
            "time": 100,
            "in": [{"resource": eid_in, "amount": 1}],
            "out": outs,
            "attrs": {"min_tier": 1, "is_magic": True},
        })
        stats["centrifuge"] += 1

    return recipes, aspect_to_essentia_id, aspect_item_to_essentia, aspect_item_to_vis, stats


def extract_essentia_smelting_recipes(
    nesql: NESQLData,
    registry: ResourceRegistry,
    aspect_to_essentia_id: dict[str, str],
    allowed_rids: set[str],
) -> list[dict[str, Any]]:
    """Emit Essentia Smelting recipes for all clean non-NBT ASPECT_ENTRY items reachable in the pack
    (plus all Forestry/ExtraBees/MagicBees combs and vanilla items), gated behind show_essentia_smelting (D48-D49).
    """
    item_aspects: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for iid, aid, amt in nesql.aspect_entries:
        if amt > 0 and aid in aspect_to_essentia_id and iid in nesql.items:
            item_aspects[iid].append((aid, amt))

    excluded_mods = {
        "TConstruct", "Ztones", "chisel", "ForgeMicroblock", "aspectrecipeindex",
        "BiblioWoodsBoP", "BiblioWoodsForestry", "BiblioWoodsNatura", "ArchitectureCraft",
    }
    always_include_mods = {"minecraft", "Forestry", "ExtraBees", "MagicBees"}

    recipes: list[dict[str, Any]] = []
    seen_input_rids: set[str] = set()
    for iid in sorted(item_aspects):
        row = nesql.items[iid]
        _img, iname, _dmg, _loc, mod_id, nbt, _unloc = row
        if nbt:
            continue
        if "metatool" in iname or mod_id in excluded_mods:
            continue
        rid = registry.get_or_register_item(iid)
        if not rid or rid in seen_input_rids:
            continue
        if rid not in allowed_rids and mod_id not in always_include_mods:
            continue
        seen_input_rids.add(rid)
        alist = sorted(item_aspects[iid], key=lambda x: x[0])
        total_amt = sum(a for _, a in alist)
        outs = [
            {"resource": aspect_to_essentia_id[aid], "amount": amt}
            for aid, amt in alist
            if aid in aspect_to_essentia_id
        ]
        if not outs:
            continue
        iname_disp = registry.resources[rid]["name"]
        recipes.append({
            "id": f"essentia-smelt-{short_hash(iid, 10)}",
            "name": f"Smelt Essentia: {iname_disp}",
            "category": "thaumcraft-essentia-smelting",
            "machines": ["large-essentia-smeltery", "advanced-alchemical-furnace", "alchemical-furnace"],
            "time": max(20, total_amt * 32),
            "in": [{"resource": rid, "amount": 1}],
            "out": outs,
            "attrs": {
                "min_tier": 1,
                "eut": 480,
                "is_magic": True,
                "is_essentia_smelting": True,
                "aspect_total": total_amt,
            },
        })
    return recipes


def _split_java_args(arg_str: str) -> list[str]:
    """Split a Java argument list at top-level commas (respecting parens, braces, quotes)."""
    args: list[str] = []
    buf: list[str] = []
    depth = 0
    in_str: str | None = None
    esc = False
    for ch in arg_str:
        if esc:
            buf.append(ch)
            esc = False
            continue
        if in_str:
            buf.append(ch)
            if ch == "\\":
                esc = True
            elif ch == in_str:
                in_str = None
            continue
        if ch in ('"', "'"):
            in_str = ch
            buf.append(ch)
        elif ch in "([{":
            depth += 1
            buf.append(ch)
        elif ch in ")]}":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            s = "".join(buf).strip()
            if s:
                args.append(s)
            buf = []
        else:
            buf.append(ch)
    s = "".join(buf).strip()
    if s:
        args.append(s)
    return args


def _find_call_args(txt: str, call_prefix: str) -> list[str]:
    """Return every top-level parenthesized argument string for calls starting with call_prefix."""
    out: list[str] = []
    start = 0
    needle = call_prefix + "("
    n = len(txt)
    while True:
        idx = txt.find(needle, start)
        if idx == -1:
            break
        i = idx + len(needle)
        depth = 1
        in_str: str | None = None
        esc = False
        while i < n and depth > 0:
            ch = txt[i]
            if esc:
                esc = False
            elif in_str:
                if ch == "\\":
                    esc = True
                elif ch == in_str:
                    in_str = None
            else:
                if ch in ('"', "'"):
                    in_str = ch
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
            i += 1
        if depth == 0:
            out.append(txt[idx + len(needle) : i - 1])
        start = i
    return out


def _extract_botania_recipes(
    bot_root: Path,
    nesql: NESQLData,
    registry: ResourceRegistry,
    mana_id: str,
    find_item: Any,
    find_fluid: Any,
    find_special_flower: Any,
    find_oredict: Any,
) -> list[dict[str, Any]]:
    """Extract complete Botania generating flora, mana sources, and workstation recipes."""
    recipes: list[dict[str, Any]] = []
    seen_sigs: set[str] = set()

    def _add(rec: dict[str, Any]) -> None:
        ins = merge_duplicate_ports(rec.get("in", []))
        outs = merge_duplicate_ports(rec.get("out", []))
        if not outs:
            return
        rec["in"] = ins
        rec["out"] = outs
        sig = (
            tuple(rec["machines"]),
            tuple((p["resource"], p["amount"]) for p in ins),
            tuple((p["resource"], p["amount"]) for p in outs),
            tuple(rec.get("setup", [])),
        )
        if str(sig) in seen_sigs:
            return
        seen_sigs.add(str(sig))
        recipes.append(rec)

    # --- A. All 14 Botania Generating Flora (verified against Botania-1.13.44-GTNH SubTile*.java) ---
    # 1. Endoflame (SubTileEndoflame.java:L55, L95, L134: burn=min(32000, itemBurn)/2, 3 Mana / 2t)
    endoflame_seen: set[str] = set()

    def _add_endoflame(rid: str, label: str, raw_burn: int, fixed_id: str | None = None) -> None:
        if not rid or rid in endoflame_seen or raw_burn < 4:
            return
        endoflame_seen.add(rid)
        burn_ticks = max(2, min(32000, int(raw_burn)) // 2)
        mana_out = max(1, (burn_ticks // 2) * 3)
        rec_id = fixed_id or f"botania-endoflame-{slugify(label)}-{short_hash(rid, 6)}"
        _add({
            "id": rec_id,
            "name": f"Endoflame ({label})",
            "category": "botania",
            "machines": ["botania-endoflame"],
            "time": burn_ticks,
            "in": [{"resource": rid, "amount": 1}],
            "out": [{"resource": mana_id, "amount": mana_out}],
            "attrs": {"min_tier": 1, "is_magic": True},
        })

    # Core pinned IDs (keep existing case IDs stable) + vanilla/modded solid fuels
    core_endoflame_fuels = [
        ("Coal", ("minecraft", "coal", 0), 1600, "botania-endoflame-coal"),
        ("Charcoal", ("minecraft", "coal", 1), 1600, "botania-endoflame-charcoal"),
        ("Coal Coke", ("Railcraft", "fuel.coke", 0), 3200, "botania-endoflame-coal-coke"),
        ("Block of Coal Coke", ("Railcraft", "cube", 0), 32000, "botania-endoflame-block-of-coal-coke"),
        ("Block of Coal", ("minecraft", "coal_block", 0), 16000, "botania-endoflame-block-of-coal"),
        ("Block of Charcoal", ("gregtech", "gt.blockgem3", 4), 16000, "botania-endoflame-block-of-charcoal"),
        ("Blaze Rod", ("minecraft", "blaze_rod", 0), 2400, "botania-endoflame-blaze-rod"),
        ("Peat", ("Forestry", "peat", 0), 2000, "botania-endoflame-peat"),
        ("Bituminous Peat", ("Forestry", "bituminousPeat", 0), 4200, "botania-endoflame-bituminous-peat"),
        ("Alumentum", ("Thaumcraft", "ItemResource", 0), 8000, "botania-endoflame-alumentum"),
        ("Oak Wood", ("minecraft", "log", 0), 300, "botania-endoflame-oak-wood"),
        ("Spruce Wood", ("minecraft", "log", 1), 300, None),
        ("Birch Wood", ("minecraft", "log", 2), 300, None),
        ("Jungle Wood", ("minecraft", "log", 3), 300, None),
        ("Acacia Wood", ("minecraft", "log2", 0), 300, None),
        ("Dark Oak Wood", ("minecraft", "log2", 1), 300, None),
        ("Oak Wood Planks", ("minecraft", "planks", 0), 300, "botania-endoflame-oak-wood-planks"),
        ("Spruce Wood Planks", ("minecraft", "planks", 1), 300, None),
        ("Birch Wood Planks", ("minecraft", "planks", 2), 300, None),
        ("Jungle Wood Planks", ("minecraft", "planks", 3), 300, None),
        ("Acacia Wood Planks", ("minecraft", "planks", 4), 300, None),
        ("Dark Oak Wood Planks", ("minecraft", "planks", 5), 300, None),
        ("Oak Wood Slab", ("minecraft", "wooden_slab", 0), 150, None),
        ("Stick", ("minecraft", "stick", 0), 100, None),
        ("Oak Sapling", ("minecraft", "sapling", 0), 100, None),
        ("Scaffold", ("IC2", "blockScaffold", 0), 300, None),
        ("Scaffolding", ("OpenBlocks", "scaffolding", 0), 300, None),
        ("Catwalk Scaffold", ("catwalks", "scaffold", 0), 300, None),
        ("Bamboo", ("BiomesOPlenty", "bamboo", 0), 100, None),
        ("Coal Ball", ("IC2", "itemPartCoalBall", 0), 1600, None),
        ("Compressed Coal Ball", ("IC2", "itemPartCoalBlock", 0), 16000, None),
        ("Compressed Coal (GalaxySpace)", ("GalaxySpace", "item.CompressedCoal", 0), 16000, None),
        # NewHorizonsCoreMod compressed Charcoal / Coal / Coal Coke blocks (burn capped at FUEL_CAP=32000 in Endoflame)
        ("Block of Charcoal (DreamCraft)", ("dreamcraft", "Charcoal", 0), 16000, None),
        ("Block of Compressed Charcoal", ("dreamcraft", "CompressedCharcoal", 0), 32000, None),
        ("Block of Double Compressed Charcoal", ("dreamcraft", "DoubleCompressedCharcoal", 0), 32000, None),
        ("Block of Triple Compressed Charcoal", ("dreamcraft", "TripleCompressedCharcoal", 0), 32000, None),
        ("Block of Quadruple Compressed Charcoal", ("dreamcraft", "QuadrupleCompressedCharcoal", 0), 32000, None),
        ("Block of Quintuple Compressed Charcoal", ("dreamcraft", "QuintupleCompressedCharcoal", 0), 32000, None),
        ("Block of Compressed Coal", ("dreamcraft", "CompressedCoal", 0), 32000, None),
        ("Block of Double Compressed Coal", ("dreamcraft", "DoubleCompressedCoal", 0), 32000, None),
        ("Block of Triple Compressed Coal", ("dreamcraft", "TripleCompressedCoal", 0), 32000, None),
        ("Block of Quadruple Compressed Coal", ("dreamcraft", "QuadrupleCompressedCoal", 0), 32000, None),
        ("Block of Quintuple Compressed Coal", ("dreamcraft", "QuintupleCompressedCoal", 0), 32000, None),
        ("Block of Compressed Coal Coke", ("dreamcraft", "CompressedCoalCoke", 0), 32000, None),
        ("Block of Double Compressed Coal Coke", ("dreamcraft", "DoubleCompressedCoalCoke", 0), 32000, None),
        ("Block of Triple Compressed Coal Coke", ("dreamcraft", "TripleCompressedCoalCoke", 0), 32000, None),
        ("Block of Quadruple Compressed Coal Coke", ("dreamcraft", "QuadrupleCompressedCoalCoke", 0), 32000, None),
        ("Block of Quintuple Compressed Coal Coke", ("dreamcraft", "QuintupleCompressedCoalCoke", 0), 32000, None),
        # GTProxy.java:L1361-L1366 & vanilla wooden burnables
        ("Wooden Button", ("minecraft", "wooden_button", 0), 150, None),
        ("Ladder", ("minecraft", "ladder", 0), 100, None),
        ("Sign", ("minecraft", "sign", 0), 600, None),
        ("Wooden Door", ("minecraft", "wooden_door", 0), 600, None),
        ("Chest", ("minecraft", "chest", 0), 300, None),
        ("Trapped Chest", ("minecraft", "trapped_chest", 0), 300, None),
        ("Crafting Table", ("minecraft", "crafting_table", 0), 300, None),
        ("Fence", ("minecraft", "fence", 0), 300, None),
        ("Fence Gate", ("minecraft", "fence_gate", 0), 300, None),
        ("Bookshelf", ("minecraft", "bookshelf", 0), 300, None),
        ("Jukebox", ("minecraft", "jukebox", 0), 300, None),
        ("Note Block", ("minecraft", "noteblock", 0), 300, None),
        ("Trapdoor", ("minecraft", "trapdoor", 0), 300, None),
        ("Daylight Sensor", ("minecraft", "daylight_detector", 0), 300, None),
        ("Wooden Pressure Plate", ("minecraft", "wooden_pressure_plate", 0), 300, None),
        ("Oak Wood Stairs", ("minecraft", "oak_stairs", 0), 300, None),
        ("Spruce Wood Stairs", ("minecraft", "spruce_stairs", 0), 300, None),
        ("Birch Wood Stairs", ("minecraft", "birch_stairs", 0), 300, None),
        ("Jungle Wood Stairs", ("minecraft", "jungle_stairs", 0), 300, None),
        ("Acacia Wood Stairs", ("minecraft", "acacia_stairs", 0), 300, None),
        ("Dark Oak Wood Stairs", ("minecraft", "dark_oak_stairs", 0), 300, None),
        ("Bow", ("minecraft", "bow", 0), 300, None),
        ("Fishing Rod", ("minecraft", "fishing_rod", 0), 300, None),
    ]
    for label, spec, raw_burn, fixed_id in core_endoflame_fuels:
        rid = find_item(*spec)
        if rid:
            _add_endoflame(rid, label, raw_burn, fixed_id)

    # ExtraUtilities Colored Blocks of Coal (0..15, 16,000t each)
    for meta in range(16):
        cb_rid = find_item("ExtraUtilities", "color_blockCoal", meta)
        if cb_rid:
            _add_endoflame(cb_rid, registry.resources[cb_rid]["name"], 16000)

    # Auto-extract all GTNH solid fuels from gt.recipe.largeboilerfakefuels (Steel Boiler 1.0 s == 1,600 burn ticks)
    for rid_key, rt in sorted(nesql.recipes.items()):
        if "largeboilerfakefuels" not in rt:
            continue
        gtr = nesql.gt_recipes.get(rid_key)
        igs = nesql.recipe_item_groups.get(rid_key, [])
        if not gtr or not igs:
            continue
        m_bt = re.search(r"Steel Boiler:\s*([0-9.]+)", gtr[1])
        if not m_bt:
            continue
        raw_burn = int(round(float(m_bt.group(1)) * 1600))
        for stack_iid, _sz in nesql.item_group_stacks.get(igs[0][1], [])[:1]:
            rec = nesql.items.get(stack_iid)
            if not rec or rec[5]:
                continue
            r_id = registry.get_or_register_item(stack_iid)
            if r_id:
                _add_endoflame(r_id, registry.resources[r_id]["name"], raw_burn)

    # All GTProxy.java:L375-L424 oreDictBurnTimes + vanilla/modded OreDict wood/coal/coke burnables
    oredict_burn_times: list[tuple[str, int]] = [
        ("dustTinyWood", 11), ("dustTinySodium", 44), ("dustSmallWood", 25), ("dustSmallSodium", 100),
        ("dustWood", 100), ("pulpWood", 100), ("dustTinyCoal", 177), ("dustTinyCharcoal", 177),
        ("dustTinyLignite", 166), ("plateWood", 300), ("dustSmallLignite", 375), ("dustSodium", 400),
        ("dustSmallCoal", 400), ("dustSmallCharcoal", 400), ("dustTinyLithium", 666), ("dustTinyCaesium", 888),
        ("gemLignite", 1200), ("crushedLignite", 1200), ("dustImpureLignite", 1200), ("dustLignite", 1200),
        ("dustSulfur", 1600), ("gemCoal", 1600), ("crushedCoal", 1600), ("dustImpureCoal", 1600),
        ("dustCoal", 1600), ("gemCharcoal", 1600), ("crushedCharcoal", 1600), ("dustImpureCharcoal", 1600),
        ("dustCharcoal", 1600), ("dustSmallLithium", 1500), ("dustSmallCaesium", 2000),
        ("gemSodium", 4000), ("crushedSodium", 4000), ("dustImpureSodium", 4000),
        ("gemLithium", 6000), ("crushedLithium", 6000), ("dustImpureLithium", 6000), ("dustLithium", 6000),
        ("gemCaesium", 6000), ("crushedCaesium", 6000), ("dustImpureCaesium", 6000), ("dustCaesium", 6000),
        ("blockLignite", 12000), ("blockCharcoal", 16000), ("blockCoal", 16000), ("fuelCoke", 3200),
        ("dustTinyDiamond", 11378), ("dustSmallDiamond", 25600), ("gemDiamond", 32000),
        ("blockDiamond", 32000), ("crushedDiamond", 32000), ("dustImpureDiamond", 32000), ("dustDiamond", 32000),
        ("logWood", 300), ("plankWood", 300), ("slabWood", 150), ("stickWood", 100), ("treeSapling", 100),
    ]
    fuel_bloat_mods = {
        "chisel", "Ztones", "ForgeMicroblock", "TConstruct",
        "BiblioWoodsBoP", "BiblioWoodsForestry", "BiblioWoodsNatura", "ArchitectureCraft",
    }
    for od_name, raw_burn in oredict_burn_times:
        ig = nesql.oredict_by_name.get(od_name)
        if not ig:
            continue
        for stack_iid, _sz in nesql.item_group_stacks.get(ig, []):
            rec = nesql.items.get(stack_iid)
            if not rec or rec[5] or rec[4] in fuel_bloat_mods or "metatool" in rec[1]:
                continue
            r_id = registry.get_or_register_item(stack_iid)
            if r_id:
                _add_endoflame(r_id, registry.resources[r_id]["name"], raw_burn)

    # 2. Hydroangeas (SubTileHydroangeas.java:L114-L183: 40t burn per water source, 1 Mana / 2t = 20 Mana)
    water_rid = find_fluid("water")
    if water_rid:
        _add({
            "id": "botania-hydroangeas-water",
            "name": "Hydroangeas (Water)",
            "category": "botania",
            "machines": ["botania-hydroangeas"],
            "time": 40,
            "in": [{"resource": water_rid, "amount": 1000}],
            "out": [{"resource": mana_id, "amount": 20}],
            "attrs": {"min_tier": 1, "is_magic": True},
        })

    # 3. Thermalily (SubTileThermalily.java:L51-L72: 900t burn @ 20 Mana/t = 18,000 Mana + 6,000t cooldown = 6,900t)
    lava_rid = find_fluid("lava")
    if lava_rid:
        _add({
            "id": "botania-thermalily-lava",
            "name": "Thermalily (Lava)",
            "category": "botania",
            "machines": ["botania-thermalily"],
            "time": 6900,
            "in": [{"resource": lava_rid, "amount": 1000}],
            "out": [{"resource": mana_id, "amount": 18000}],
            "attrs": {"min_tier": 1, "is_magic": True},
        })

    # 4. Gourmaryllis (SubTileGourmaryllis.java:L165-L167: mana = min(8000, val*val*64), cooldown = val*10 ticks)
    #    Extract ALL clean non-NBT GTNH foods from ITEM_TOOLTIP using HungerOverhaul tier -> hunger value
    def _food_tier_to_hunger(tier_str: str) -> int:
        t = tier_str.lower()
        if "feast" in t:
            return 11 if ("wholesome" in t or "hearty" in t) else 10
        if "large meal" in t:
            return 8
        if "light meal" in t:
            return 3
        if "meal" in t:
            return 5
        if "snack" in t:
            return 2
        return 1  # morsel / fallback

    gourm_seen: set[str] = set()
    for iid in sorted(nesql.food_items):
        rec = nesql.items.get(iid)
        if not rec or rec[5]:
            continue
        rid = registry.get_or_register_item(iid)
        if not rid or rid in gourm_seen:
            continue
        gourm_seen.add(rid)
        tier_lbl = nesql.food_tier_labels.get(iid, "morsel")
        hunger = _food_tier_to_hunger(tier_lbl)
        mana_out = min(8000, hunger * hunger * 64)
        disp = registry.resources[rid]["name"]
        _add({
            "id": f"botania-gourmaryllis-{slugify(disp)}-{short_hash(rid, 6)}",
            "name": f"Gourmaryllis ({disp})",
            "category": "botania",
            "machines": ["botania-gourmaryllis"],
            "time": hunger * 10,
            "in": [{"resource": rid, "amount": 1}],
            "out": [{"resource": mana_id, "amount": mana_out}],
            "attrs": {"min_tier": 2, "is_magic": True},
        })

    # 5. Kekimurus (SubTileKekimurus.java:L356-L374: 1,800 Mana/slice * 6 slices = 10,800 Mana in 480t)
    cake_rid = find_item("minecraft", "cake", 0)
    if cake_rid:
        _add({
            "id": "botania-kekimurus-cake",
            "name": "Kekimurus (Cake)",
            "category": "botania",
            "machines": ["botania-kekimurus"],
            "time": 480,
            "in": [{"resource": cake_rid, "amount": 1}],
            "out": [{"resource": mana_id, "amount": 10800}],
            "attrs": {"min_tier": 2, "is_magic": True},
        })

    # 6. Entropinnyum (SubTileEntropinnyum.java:L38-L60: 6,500 Mana per TNT)
    tnt_rid = find_item("minecraft", "tnt", 0)
    if tnt_rid:
        _add({
            "id": "botania-entropinnyum-tnt",
            "name": "Entropinnyum (TNT)",
            "category": "botania",
            "machines": ["botania-entropinnyum"],
            "time": 20,
            "in": [{"resource": tnt_rid, "amount": 1}],
            "out": [{"resource": mana_id, "amount": 6500}],
            "attrs": {"min_tier": 2, "is_magic": True},
        })

    # 7. Munchdew (SubTileMunchdew.java:L295-L338: 160 Mana per leaf block every 4t)
    munchdew_seen: set[str] = set()
    leaf_specs: list[tuple[str, str, int]] = [
        ("minecraft", "leaves", 0), ("minecraft", "leaves", 1),
        ("minecraft", "leaves", 2), ("minecraft", "leaves", 3),
        ("minecraft", "leaves2", 0), ("minecraft", "leaves2", 1),
    ]
    for mod, iname, dmg in leaf_specs:
        leaf_rid = find_item(mod, iname, dmg)
        if leaf_rid and leaf_rid not in munchdew_seen:
            munchdew_seen.add(leaf_rid)
            disp = registry.resources[leaf_rid]["name"]
            _add({
                "id": f"botania-munchdew-{slugify(disp)}-{short_hash(leaf_rid, 6)}",
                "name": f"Munchdew ({disp})",
                "category": "botania",
                "machines": ["botania-munchdew"],
                "time": 4,
                "in": [{"resource": leaf_rid, "amount": 1}],
                "out": [{"resource": mana_id, "amount": 160}],
                "attrs": {"min_tier": 2, "is_magic": True},
            })
    leaves_ig = nesql.oredict_by_name.get("treeLeaves")
    if leaves_ig:
        for stack_iid, _sz in nesql.item_group_stacks.get(leaves_ig, []):
            rec = nesql.items.get(stack_iid)
            if not rec or rec[5] or rec[4] in ("chisel", "Ztones", "ForgeMicroblock"):
                continue
            leaf_rid = registry.get_or_register_item(stack_iid)
            if leaf_rid and leaf_rid not in munchdew_seen:
                munchdew_seen.add(leaf_rid)
                disp = registry.resources[leaf_rid]["name"]
                _add({
                    "id": f"botania-munchdew-{slugify(disp)}-{short_hash(leaf_rid, 6)}",
                    "name": f"Munchdew ({disp})",
                    "category": "botania",
                    "machines": ["botania-munchdew"],
                    "time": 4,
                    "in": [{"resource": leaf_rid, "amount": 1}],
                    "out": [{"resource": mana_id, "amount": 160}],
                    "attrs": {"min_tier": 2, "is_magic": True},
                })

    # 8. Rosa Arcana (SubTileArcaneRose.java:L34-L59: 50 Mana/XP; 1 XP = 20 L Liquid XP -> 1,000 L = 2,500 Mana in 50t)
    xp_rid = find_fluid("xpjuice")
    if xp_rid:
        _add({
            "id": "botania-rosa-arcana-xp",
            "name": "Rosa Arcana (Liquid XP)",
            "category": "botania",
            "machines": ["botania-rosa-arcana"],
            "time": 50,
            "in": [{"resource": xp_rid, "amount": 1000}],
            "out": [{"resource": mana_id, "amount": 2500}],
            "attrs": {"min_tier": 2, "is_magic": True},
        })

    # 9. Narslimmus (SubTileNarslimmus.java:L551-L553: 820 * 2^size Mana from natural slime-chunk slimes)
    for label, sz, dur in [("Small Slime", 1, 200), ("Medium Slime", 2, 400), ("Large Slime", 3, 800)]:
        _add({
            "id": f"botania-narslimmus-{slugify(label)}",
            "name": f"Narslimmus ({label})",
            "category": "botania",
            "machines": ["botania-narslimmus"],
            "time": dur,
            "in": [],
            "out": [{"resource": mana_id, "amount": 820 * (2 ** sz)}],
            "attrs": {"min_tier": 2, "is_magic": True},
        })

    # 10. Spectrolus (SubTileSpectrolus.java:L424-L425: 300 Mana per cycling Wool color across all 16 colors)
    wool_rids: list[str] = []
    for meta in range(16):
        wr = find_item("minecraft", "wool", meta)
        if wr:
            wool_rids.append(wr)
            disp = registry.resources[wr]["name"]
            _add({
                "id": f"botania-spectrolus-{slugify(disp)}" if meta > 0 else "botania-spectrolus-wool",
                "name": f"Spectrolus ({disp})",
                "category": "botania",
                "machines": ["botania-spectrolus"],
                "time": 20,
                "in": [{"resource": wr, "amount": 1}],
                "out": [{"resource": mana_id, "amount": 300}],
                "attrs": {"min_tier": 2, "is_magic": True},
            })
    if len(wool_rids) == 16:
        _add({
            "id": "botania-spectrolus-full-16-color-cycle",
            "name": "Spectrolus (Full 16-Color Wool Cycle)",
            "category": "botania",
            "machines": ["botania-spectrolus"],
            "time": 320,
            "in": [{"resource": wr, "amount": 1} for wr in wool_rids],
            "out": [{"resource": mana_id, "amount": 4800}],
            "attrs": {"min_tier": 2, "is_magic": True},
        })

    # 11. Rafflowsia (SubTileRafflowsia.java:L482-L508: 2,100 Mana per passive flower every 40t)
    for ftype, flabel in [("daybloom", "Daybloom"), ("nightshade", "Nightshade"), ("hydroangeas", "Hydroangeas")]:
        fl_rid = find_special_flower(ftype)
        if fl_rid:
            _add({
                "id": f"botania-rafflowsia-{ftype}",
                "name": f"Rafflowsia ({flabel})",
                "category": "botania",
                "machines": ["botania-rafflowsia"],
                "time": 40,
                "in": [{"resource": fl_rid, "amount": 1}],
                "out": [{"resource": mana_id, "amount": 2100}],
                "attrs": {"min_tier": 3, "is_magic": True},
            })

    # 12. Dandelifeon (SubTileDandelifeon.java:L615: 150 Mana * generation; 4 Cellular Blocks @ max 60 gen = 36,000 Mana in 600t)
    cell_rid = find_item("Botania", "cellBlock", 0)
    if cell_rid:
        _add({
            "id": "botania-dandelifeon-cells",
            "name": "Dandelifeon (Cellular Blocks, 60 Gen)",
            "category": "botania",
            "machines": ["botania-dandelifeon"],
            "time": 600,
            "in": [{"resource": cell_rid, "amount": 4}],
            "out": [{"resource": mana_id, "amount": 36000}],
            "attrs": {"min_tier": 3, "is_magic": True},
        })

    # 13 & 14. Daybloom & Nightshade (SubTileDaybloom.java:L69, SubTileNightshade.java:L21: 1 Mana / 12t)
    _add({
        "id": "botania-daybloom-solar",
        "name": "Daybloom (Passive Solar)",
        "category": "botania",
        "machines": ["botania-daybloom"],
        "time": 1200,
        "in": [],
        "out": [{"resource": mana_id, "amount": 100}],
        "attrs": {"min_tier": 1, "is_magic": True},
    })
    _add({
        "id": "botania-nightshade-lunar",
        "name": "Nightshade (Passive Lunar)",
        "category": "botania",
        "machines": ["botania-nightshade"],
        "time": 1200,
        "in": [],
        "out": [{"resource": mana_id, "amount": 100}],
        "attrs": {"min_tier": 1, "is_magic": True},
    })

    # --- B. Other Mana Sources (Black Lotus / Blacker Lotus) & Mana Fluxfield ---
    for label, dmg, mana_amt in [("Black Lotus", 0, 8000), ("Blacker Lotus", 1, 100000)]:
        lotus_rid = find_item("Botania", "blackLotus", dmg)
        if lotus_rid:
            _add({
                "id": f"botania-mana-{slugify(label)}",
                "name": f"Mana Pool ({label})",
                "category": "botania",
                "machines": ["botania-mana-pool"],
                "time": 20,
                "in": [{"resource": lotus_rid, "amount": 1}],
                "out": [{"resource": mana_id, "amount": mana_amt}],
                "attrs": {"min_tier": 1, "is_magic": True},
            })

    _add({
        "id": "botania-mana-fluxfield",
        "name": "Mana Fluxfield (Mana to EU)",
        "category": "botania",
        "machines": ["botania-mana-fluxfield"],
        "time": 20,
        "in": [{"resource": mana_id, "amount": 3200}],
        "out": [{"resource": "eu", "amount": 400, "attrs": {"is_power_out": True}}],
        "attrs": {"min_tier": 2, "is_magic": True, "eut": 400},
    })

    # --- C. Terrestrial Agglomeration Plate (TileTerraPlate.java: 500,000 Mana -> Terrasteel Ingot) ---
    ms = find_item("Botania", "manaResource", 0)
    mp = find_item("Botania", "manaResource", 1)
    md = find_item("Botania", "manaResource", 2)
    ts = find_item("Botania", "manaResource", 4)
    if ms and mp and md and ts:
        _add({
            "id": "botania-terra-plate-terrasteel",
            "name": "Terrestrial Agglomeration: Terrasteel Ingot",
            "category": "botania",
            "machines": ["botania-terra-plate"],
            "time": 100,
            "in": [
                {"resource": ms, "amount": 1},
                {"resource": mp, "amount": 1},
                {"resource": md, "amount": 1},
                {"resource": mana_id, "amount": 500000},
            ],
            "out": [{"resource": ts, "amount": 1}],
            "attrs": {"min_tier": 2, "is_magic": True},
        })

    # --- D. Parse Botania-1.13.44-GTNH/src/main/java/vazkii/botania/common/crafting/Mod*.java ---
    craft_dir = bot_root / "src/main/java/vazkii/botania/common/crafting"
    if not craft_dir.exists():
        return recipes

    # Parse LibOreDict, LibBlockNames, LibItemNames constants + ModBlocks/ModItems field maps
    lib_oredict: dict[str, str] = {}
    lib_od_path = bot_root / "src/main/java/vazkii/botania/common/lib/LibOreDict.java"
    if lib_od_path.exists():
        od_txt = lib_od_path.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'public\s+static\s+final\s+String\s+([A-Z0-9_]+)\s*=\s*"([^"]+)"', od_txt):
            lib_oredict[m.group(1)] = m.group(2)

    # Known LibOreDict arrays (PETAL[0..15], RUNE[0..15], FLOWER[0..15], QUARTZ[0..6])
    petal_names = [f"petal{c}" for c in [
        "White", "Orange", "Magenta", "LightBlue", "Yellow", "Lime", "Pink", "Gray",
        "LightGray", "Cyan", "Purple", "Blue", "Brown", "Green", "Red", "Black",
    ]]
    rune_names = [
        "runeWaterB", "runeFireB", "runeEarthB", "runeAirB",
        "runeSpringB", "runeSummerB", "runeAutumnB", "runeWinterB",
        "runeManaB", "runeLustB", "runeGluttonyB", "runeGreedB",
        "runeSlothB", "runeWrathB", "runeEnvyB", "runePrideB",
    ]

    # Map Botania ModBlocks/ModItems field names -> actual registered block/item names in NESQL
    bot_item_fields: dict[str, tuple[str, str]] = {
        "ModItems.manaResource": ("Botania", "manaResource"),
        "ModItems.manaCookie": ("Botania", "manaCookie"),
        "ModItems.grassSeeds": ("Botania", "grassSeeds"),
        "ModItems.quartz": ("Botania", "quartz"),
        "ModItems.manaInkwell": ("Botania", "manaInkwell"),
        "ModItems.rune": ("Botania", "rune"),
        "ModItems.petal": ("Botania", "petal"),
        "ModItems.dye": ("Botania", "dye"),
        "ModItems.manaBottle": ("Botania", "manaBottle"),
        "ModItems.blackLotus": ("Botania", "blackLotus"),
        "ModItems.fertilizer": ("Botania", "fertilizer"),
        "ModItems.overgrowthSeed": ("Botania", "overgrowthSeed"),
        "ModBlocks.storage": ("Botania", "storage"),
        "ModBlocks.pistonRelay": ("Botania", "pistonRelay"),
        "ModBlocks.tinyPotato": ("Botania", "tinyPotato"),
        "ModBlocks.manaGlass": ("Botania", "manaGlass"),
        "ModBlocks.elfGlass": ("Botania", "elfGlass"),
        "ModBlocks.livingrock": ("Botania", "livingrock"),
        "ModBlocks.livingwood": ("Botania", "livingwood"),
        "ModBlocks.dreamwood": ("Botania", "dreamwood"),
        "ModBlocks.flower": ("Botania", "flower"),
        "ModBlocks.shinyFlower": ("Botania", "shinyFlower"),
        "ModBlocks.alchemyCatalyst": ("Botania", "alchemyCatalyst"),
        "ModBlocks.conjurationCatalyst": ("Botania", "conjurationCatalyst"),
        "ModBlocks.blazeBlock": ("Botania", "blazeBlock"),
        "ModBlocks.shimmerrock": ("Botania", "shimmerrock"),
        "ModBlocks.shimmerwoodPlanks": ("Botania", "shimmerwoodPlanks"),
        "ModBlocks.biomeStoneA": ("Botania", "biomeStoneA"),
        "ModBlocks.biomeStoneB": ("Botania", "biomeStoneB"),
        "ModBlocks.customBrick": ("Botania", "customBrick"),
        "ModBlocks.prismarine": ("Botania", "prismarine"),
        "ModBlocks.seaLamp": ("Botania", "seaLamp"),
        "ModBlocks.reedBlock": ("Botania", "reedBlock"),
        "ModBlocks.thatch": ("Botania", "thatch"),
        "ModBlocks.endStoneBrick": ("Botania", "endStoneBrick"),
        "ModBlocks.forestEye": ("Botania", "forestEye"),
        "ModBlocks.openCrate": ("Botania", "openCrate"),
        "ModBlocks.turntable": ("Botania", "turntable"),
        "ModBlocks.bifrostPerm": ("Botania", "bifrostPerm"),
    }

    mc_name_fix = {
        "Blocks.tallgrass": ("minecraft", "tallgrass"),
        "Blocks.deadbush": ("minecraft", "deadbush"),
        "Blocks.red_mushroom": ("minecraft", "red_mushroom"),
        "Blocks.brown_mushroom": ("minecraft", "brown_mushroom"),
        "Blocks.stonebrick": ("minecraft", "stonebrick"),
        "Blocks.waterlily": ("minecraft", "waterlily"),
        "Blocks.sapling": ("minecraft", "sapling"),
        "Blocks.log": ("minecraft", "log"),
        "Blocks.log2": ("minecraft", "log2"),
        "Blocks.leaves": ("minecraft", "leaves"),
        "Blocks.leaves2": ("minecraft", "leaves2"),
        "Blocks.double_plant": ("minecraft", "double_plant"),
        "Blocks.yellow_flower": ("minecraft", "yellow_flower"),
        "Blocks.red_flower": ("minecraft", "red_flower"),
        "Blocks.sand": ("minecraft", "sand"),
        "Blocks.soul_sand": ("minecraft", "soul_sand"),
        "Blocks.cobblestone": ("minecraft", "cobblestone"),
        "Blocks.mossy_cobblestone": ("minecraft", "mossy_cobblestone"),
        "Blocks.netherrack": ("minecraft", "netherrack"),
        "Blocks.obsidian": ("minecraft", "obsidian"),
        "Blocks.packed_ice": ("minecraft", "packed_ice"),
        "Blocks.ice": ("minecraft", "ice"),
        "Blocks.snow": ("minecraft", "snow"),
        "Blocks.gravel": ("minecraft", "gravel"),
        "Blocks.clay": ("minecraft", "clay"),
        "Blocks.sandstone": ("minecraft", "sandstone"),
        "Blocks.cactus": ("minecraft", "cactus"),
        "Blocks.vine": ("minecraft", "vine"),
        "Blocks.web": ("minecraft", "web"),
        "Blocks.glowstone": ("minecraft", "glowstone"),
        "Blocks.glass": ("minecraft", "glass"),
        "Blocks.piston": ("minecraft", "piston"),
        "Blocks.iron_block": ("minecraft", "iron_block"),
        "Blocks.diamond_block": ("minecraft", "diamond_block"),
        "Blocks.gold_block": ("minecraft", "gold_block"),
        "Blocks.lapis_block": ("minecraft", "lapis_block"),
        "Blocks.redstone_block": ("minecraft", "redstone_block"),
        "Blocks.quartz_block": ("minecraft", "quartz_block"),
        "Blocks.wool": ("minecraft", "wool"),
        "Blocks.carpet": ("minecraft", "carpet"),
        "Blocks.dirt": ("minecraft", "dirt"),
        "Blocks.stone": ("minecraft", "stone"),
        "Blocks.pumpkin": ("minecraft", "pumpkin"),
        "Blocks.melon_block": ("minecraft", "melon_block"),
        "Blocks.hay_block": ("minecraft", "hay_block"),
        "Blocks.mycelium": ("minecraft", "mycelium"),
        "Blocks.water": ("minecraft", "water_bucket"),
        "Blocks.planks": ("minecraft", "planks"),
        "Blocks.nether_brick": ("minecraft", "nether_brick"),
        "Blocks.end_stone": ("minecraft", "end_stone"),
        "Blocks.brick_block": ("minecraft", "brick_block"),
        "Items.iron_ingot": ("minecraft", "iron_ingot"),
        "Items.gold_ingot": ("minecraft", "gold_ingot"),
        "Items.diamond": ("minecraft", "diamond"),
        "Items.emerald": ("minecraft", "emerald"),
        "Items.ender_pearl": ("minecraft", "ender_pearl"),
        "Items.redstone": ("minecraft", "redstone"),
        "Items.glowstone_dust": ("minecraft", "glowstone_dust"),
        "Items.gunpowder": ("minecraft", "gunpowder"),
        "Items.sugar": ("minecraft", "sugar"),
        "Items.quartz": ("minecraft", "quartz"),
        "Items.cookie": ("minecraft", "cookie"),
        "Items.potato": ("minecraft", "potato"),
        "Items.string": ("minecraft", "string"),
        "Items.reeds": ("minecraft", "reeds"),
        "Items.leather": ("minecraft", "leather"),
        "Items.rotten_flesh": ("minecraft", "rotten_flesh"),
        "Items.coal": ("minecraft", "coal"),
        "Items.snowball": ("minecraft", "snowball"),
        "Items.flint": ("minecraft", "flint"),
        "Items.name_tag": ("minecraft", "name_tag"),
        "Items.slime_ball": ("minecraft", "slime_ball"),
        "Items.blaze_rod": ("minecraft", "blaze_rod"),
        "Items.blaze_powder": ("minecraft", "blaze_powder"),
        "Items.ghast_tear": ("minecraft", "ghast_tear"),
        "Items.nether_wart": ("minecraft", "nether_wart"),
        "Items.wheat_seeds": ("minecraft", "wheat_seeds"),
        "Items.melon_seeds": ("minecraft", "melon_seeds"),
        "Items.pumpkin_seeds": ("minecraft", "pumpkin_seeds"),
        "Items.carrot": ("minecraft", "carrot"),
        "Items.apple": ("minecraft", "apple"),
        "Items.fish": ("minecraft", "fish"),
        "Items.dye": ("minecraft", "dye"),
        "Items.bone": ("minecraft", "bone"),
        "Items.feather": ("minecraft", "feather"),
        "Items.spider_eye": ("minecraft", "spider_eye"),
        "Items.fermented_spider_eye": ("minecraft", "fermented_spider_eye"),
        "Items.clay_ball": ("minecraft", "clay_ball"),
        "Items.brick": ("minecraft", "brick"),
        "Items.netherbrick": ("minecraft", "netherbrick"),
        "Items.ender_eye": ("minecraft", "ender_eye"),
        "Items.wheat": ("minecraft", "wheat"),
        "Items.water_bucket": ("minecraft", "water_bucket"),
        "Items.lava_bucket": ("minecraft", "lava_bucket"),
        "Items.milk_bucket": ("minecraft", "milk_bucket"),
        "Items.fishing_rod": ("minecraft", "fishing_rod"),
        "Items.cake": ("minecraft", "cake"),
        "Items.melon": ("minecraft", "melon"),
        "Items.beef": ("minecraft", "beef"),
        "Items.porkchop": ("minecraft", "porkchop"),
        "Items.chicken": ("minecraft", "chicken"),
        "Items.egg": ("minecraft", "egg"),
        "Items.bread": ("minecraft", "bread"),
        "Items.book": ("minecraft", "book"),
        "Items.paper": ("minecraft", "paper"),
        "Items.stick": ("minecraft", "stick"),
        "Items.bow": ("minecraft", "bow"),
        "Items.arrow": ("minecraft", "arrow"),
        "Items.prismarine_shard": ("minecraft", "prismarine_shard"),
        "Items.magma_cream": ("minecraft", "magma_cream"),
        "Items.golden_apple": ("minecraft", "golden_apple"),
    }

    petal_var_map = {
        "white": petal_names[0], "orange": petal_names[1], "magenta": petal_names[2],
        "lightBlue": petal_names[3], "yellow": petal_names[4], "lime": petal_names[5],
        "pink": petal_names[6], "gray": petal_names[7], "lightGray": petal_names[8],
        "cyan": petal_names[9], "purple": petal_names[10], "blue": petal_names[11],
        "brown": petal_names[12], "green": petal_names[13], "red": petal_names[14],
        "black": petal_names[15],
        "runeWater": rune_names[0], "runeFire": rune_names[1], "runeEarth": rune_names[2],
        "runeAir": rune_names[3], "runeSpring": rune_names[4], "runeSummer": rune_names[5],
        "runeAutumn": rune_names[6], "runeWinter": rune_names[7], "runeMana": rune_names[8],
        "runeLust": rune_names[9], "runeGluttony": rune_names[10], "runeGreed": rune_names[11],
        "runeSloth": rune_names[12], "runeWrath": rune_names[13], "runeEnvy": rune_names[14],
        "runePride": rune_names[15],
        "redstoneRoot": lib_oredict.get("REDSTONE_ROOT", "redstoneRoot"),
        "pixieDust": lib_oredict.get("PIXIE_DUST", "elvenPixieDust"),
        "gaiaSpirit": lib_oredict.get("LIFE_ESSENCE", "eternalLifeEssence"),
        "manaPowder": lib_oredict.get("MANA_POWDER", "powderMana"),
        "manaDiamond": lib_oredict.get("MANA_DIAMOND", "manaDiamond"),
        "manaPearl": lib_oredict.get("MANA_PEARL", "manaPearl"),
    }

    # Resolve flower subtile constant names from LibBlockNames.java
    lib_block_names: dict[str, str] = {}
    lib_bn_path = bot_root / "src/main/java/vazkii/botania/common/lib/LibBlockNames.java"
    if lib_bn_path.exists():
        for m in re.finditer(r'public\s+static\s+final\s+String\s+([A-Z0-9_]+)\s*=\s*"([^"]+)"', lib_bn_path.read_text()):
            lib_block_names[m.group(1)] = m.group(2)

    def _eval_int(expr: str, loop_i: int = 0) -> int | None:
        e = expr.strip()
        if e == "i":
            return loop_i
        if e == "i + 1":
            return loop_i + 1
        if e == "i == 3 ? 0 : i + 1":
            return 0 if loop_i == 3 else loop_i + 1
        if e == "i == 5 ? 0 : i + 1":
            return 0 if loop_i == 5 else loop_i + 1
        if e == "i == 1 ? 0 : 1":
            return 0 if loop_i == 1 else 1
        if e == "costTier1":
            return 5200
        if e == "costTier2":
            return 8000
        if e == "costTier3":
            return 12000
        if e.isdigit():
            return int(e)
        return None

    def _resolve_bot_expr(expr: str, loop_i: int = 0) -> tuple[str | None, int]:
        e = expr.strip()
        # Quoted OreDict string
        if len(e) >= 2 and e[0] == '"' and e[-1] == '"':
            od = e[1:-1]
            return find_oredict(od), 1
        # ModPetalRecipes local variables
        if e in petal_var_map:
            return find_oredict(petal_var_map[e]), 1
        # LibOreDict.PETAL[k] / RUNE[k] / CONST
        m = re.match(r"LibOreDict\.PETAL\[(\d+|i)\]$", e)
        if m:
            idx = _eval_int(m.group(1), loop_i)
            if idx is not None and 0 <= idx < 16:
                return find_item("Botania", "petal", idx), 1
        m = re.match(r"LibOreDict\.RUNE\[(\d+|i)\]$", e)
        if m:
            idx = _eval_int(m.group(1), loop_i)
            if idx is not None and 0 <= idx < 16:
                return find_item("Botania", "rune", idx), 1
        m = re.match(r"LibOreDict\.([A-Z0-9_]+)$", e)
        if m and m.group(1) in lib_oredict:
            return find_oredict(lib_oredict[m.group(1)]), 1
        # ItemBlockSpecialFlower.ofType(LibBlockNames.SUBTILE_...)
        m = re.match(r"ItemBlockSpecialFlower\.ofType\((.+)\)$", e)
        if m:
            inner = m.group(1).strip()
            ftype = None
            if inner.startswith('"') and inner.endswith('"'):
                ftype = inner[1:-1]
            elif inner.startswith("LibBlockNames."):
                ftype = lib_block_names.get(inner.split(".", 1)[1])
            if ftype:
                return find_special_flower(ftype), 1
        # new ItemStack(target [, count [, dmg]])
        m = re.match(r"new\s+ItemStack\s*\((.+)\)$", e, re.DOTALL)
        if m:
            parts = _split_java_args(m.group(1))
            if not parts:
                return None, 1
            target = parts[0].strip()
            cnt = (_eval_int(parts[1], loop_i) if len(parts) >= 2 else 1) or 1
            dmg = (_eval_int(parts[2], loop_i) if len(parts) >= 3 else 0)
            if dmg is None:
                dmg = 0
            # Block.getBlockFromName("gravel")
            mb = re.match(r'Block\.getBlockFromName\("([^"]+)"\)', target)
            if mb:
                return find_item("minecraft", mb.group(1), dmg), cnt
            if target in bot_item_fields:
                mod, iname = bot_item_fields[target]
                return find_item(mod, iname, dmg), cnt
            if target in mc_name_fix:
                mod, iname = mc_name_fix[target]
                return find_item(mod, iname, dmg), cnt
            if target.startswith("Blocks.") or target.startswith("Items."):
                return find_item("minecraft", target.split(".", 1)[1], dmg), cnt
            return None, cnt
        # Bare Blocks.* / ModBlocks.*
        if e in bot_item_fields:
            mod, iname = bot_item_fields[e]
            return find_item(mod, iname, 0), 1
        if e in mc_name_fix:
            mod, iname = mc_name_fix[e]
            return find_item(mod, iname, 0), 1
        if e.startswith("Blocks.") or e.startswith("Items."):
            return find_item("minecraft", e.split(".", 1)[1], 0), 1
        return None, 1

    # Helper to iterate calls including simple `for(int i = 0; i < N; i++)` blocks
    def _iter_calls_with_loops(txt: str, call_name: str) -> list[tuple[str, int]]:
        results: list[tuple[str, int]] = []
        # Find simple for-loops and record their character spans
        loop_spans: list[tuple[int, int, int]] = []
        for lm in re.finditer(r"for\s*\(\s*int\s+i\s*=\s*0\s*;\s*i\s*<\s*(\d+)\s*;\s*i\+\+\s*\)", txt):
            limit = int(lm.group(1))
            body_start = lm.end()
            while body_start < len(txt) and txt[body_start].isspace():
                body_start += 1
            if body_start < len(txt) and txt[body_start] == "{":
                depth = 1
                j = body_start + 1
                while j < len(txt) and depth > 0:
                    if txt[j] == "{":
                        depth += 1
                    elif txt[j] == "}":
                        depth -= 1
                    j += 1
                loop_spans.append((body_start, j, limit))
            else:
                semi = txt.find(";", body_start)
                if semi != -1:
                    loop_spans.append((body_start, semi + 1, limit))

        needle = call_name + "("
        pos = 0
        while True:
            idx = txt.find(needle, pos)
            if idx == -1:
                break
            i = idx + len(needle)
            depth = 1
            in_str: str | None = None
            esc = False
            while i < len(txt) and depth > 0:
                ch = txt[i]
                if esc:
                    esc = False
                elif in_str:
                    if ch == "\\":
                        esc = True
                    elif ch == in_str:
                        in_str = None
                else:
                    if ch in ('"', "'"):
                        in_str = ch
                    elif ch == "(":
                        depth += 1
                    elif ch == ")":
                        depth -= 1
                i += 1
            if depth == 0:
                raw_args = txt[idx + len(needle) : i - 1]
                # Check if inside a loop span
                loop_lim = None
                for ls, le, lim in loop_spans:
                    if ls <= idx < le:
                        loop_lim = lim
                        break
                if loop_lim is not None and re.search(r"\bi\b", raw_args):
                    for lv in range(loop_lim):
                        results.append((raw_args, lv))
                else:
                    results.append((raw_args, 0))
            pos = i
        return results

    # 1. Mana Pool: Infusion, Alchemy (+ Alchemy Catalyst setup), Conjuration (+ Conjuration Catalyst setup)
    alch_cat = find_item("Botania", "alchemyCatalyst", 0)
    conj_cat = find_item("Botania", "conjurationCatalyst", 0)
    pool_specs = [
        ("ModManaInfusionRecipes.java", "BotaniaAPI.registerManaInfusionRecipe", "Mana Infusion", None),
        ("ModManaAlchemyRecipes.java", "BotaniaAPI.registerManaAlchemyRecipe", "Mana Alchemy", alch_cat),
        ("ModManaConjurationRecipes.java", "BotaniaAPI.registerManaConjurationRecipe", "Mana Conjuration", conj_cat),
    ]
    for fn, call_name, prefix_lbl, catalyst_rid in pool_specs:
        fpath = craft_dir / fn
        if not fpath.exists():
            continue
        txt = fpath.read_text(encoding="utf-8", errors="replace")
        for raw_args, lv in _iter_calls_with_loops(txt, call_name):
            args = _split_java_args(raw_args)
            if len(args) < 3:
                continue
            out_r, out_amt = _resolve_bot_expr(args[0], lv)
            in_r, in_amt = _resolve_bot_expr(args[1], lv)
            mana_cost = _eval_int(args[2], lv)
            if not out_r or not in_r or not mana_cost or mana_cost <= 0:
                continue
            if out_r == in_r and out_amt <= in_amt:
                continue
            out_disp = registry.resources[out_r]["name"]
            sig_key = f"{prefix_lbl}:{in_r}:{in_amt}->{out_r}:{out_amt}:{mana_cost}"
            rec: dict[str, Any] = {
                "id": f"botania-{slugify(prefix_lbl)}-{short_hash(sig_key, 8)}",
                "name": f"{prefix_lbl}: {out_disp}",
                "category": "botania",
                "machines": ["botania-mana-pool"],
                "time": 20,
                "in": [
                    {"resource": in_r, "amount": in_amt},
                    {"resource": mana_id, "amount": mana_cost},
                ],
                "out": [{"resource": out_r, "amount": out_amt}],
                "attrs": {"min_tier": 1, "is_magic": True},
            }
            if catalyst_rid:
                rec["setup"] = [catalyst_rid]
            _add(rec)

    # 2. Pure Daisy (ModPureDaisyRecipes.java)
    pd_path = craft_dir / "ModPureDaisyRecipes.java"
    if pd_path.exists():
        txt = pd_path.read_text(encoding="utf-8", errors="replace")
        for raw_args, lv in _iter_calls_with_loops(txt, "BotaniaAPI.registerPureDaisyRecipe"):
            args = _split_java_args(raw_args)
            if len(args) < 3:
                continue
            in_r, _ = _resolve_bot_expr(args[0], lv)
            out_r, _ = _resolve_bot_expr(args[1], lv)
            if not in_r or not out_r or in_r == out_r:
                continue
            out_disp = registry.resources[out_r]["name"]
            _add({
                "id": f"botania-daisy-{slugify(out_disp)}-{short_hash(in_r + out_r, 6)}",
                "name": f"Pure Daisy: {out_disp}",
                "category": "botania",
                "machines": ["botania-pure-daisy"],
                "time": 1200,
                "in": [{"resource": in_r, "amount": 1}],
                "out": [{"resource": out_r, "amount": 1}],
                "attrs": {"min_tier": 1, "is_magic": True},
            })

    # 3. Runic Altar (ModRuneRecipes.java)
    rune_path = craft_dir / "ModRuneRecipes.java"
    if rune_path.exists():
        txt = rune_path.read_text(encoding="utf-8", errors="replace")
        livingrock_r = find_item("Botania", "livingrock", 0)
        for raw_args, lv in _iter_calls_with_loops(txt, "BotaniaAPI.registerRuneAltarRecipe"):
            args = _split_java_args(raw_args)
            if len(args) < 3:
                continue
            out_r, out_amt = _resolve_bot_expr(args[0], lv)
            mana_cost = _eval_int(args[1], lv)
            if not out_r or not mana_cost or mana_cost <= 0:
                continue
            ins: list[dict[str, Any]] = []
            ok = True
            for a in args[2:]:
                ir, iamt = _resolve_bot_expr(a, lv)
                if not ir:
                    ok = False
                    break
                ins.append({"resource": ir, "amount": iamt})
            if not ok or not ins:
                continue
            if livingrock_r:
                ins.append({"resource": livingrock_r, "amount": 1})
            ins.append({"resource": mana_id, "amount": mana_cost})
            out_disp = registry.resources[out_r]["name"]
            sig_key = f"rune:{out_r}:{[(x['resource'], x['amount']) for x in ins]}"
            _add({
                "id": f"botania-rune-{slugify(out_disp)}-{short_hash(sig_key, 6)}",
                "name": f"Runic Altar: {out_disp}",
                "category": "botania",
                "machines": ["botania-runic-altar"],
                "time": 100,
                "in": ins,
                "out": [{"resource": out_r, "amount": out_amt}],
                "attrs": {"min_tier": 2, "is_magic": True},
            })

    # 4. Petal Apothecary (ModPetalRecipes.java)
    petal_path = craft_dir / "ModPetalRecipes.java"
    if petal_path.exists():
        txt = petal_path.read_text(encoding="utf-8", errors="replace")
        seeds_r = find_item("minecraft", "wheat_seeds", 0)
        for raw_args, lv in _iter_calls_with_loops(txt, "BotaniaAPI.registerPetalRecipe"):
            args = _split_java_args(raw_args)
            if len(args) < 2:
                continue
            out_r, out_amt = _resolve_bot_expr(args[0], lv)
            if not out_r:
                continue
            ins = []
            ok = True
            for a in args[1:]:
                ir, iamt = _resolve_bot_expr(a, lv)
                if not ir:
                    ok = False
                    break
                ins.append({"resource": ir, "amount": iamt})
            if not ok or not ins:
                continue
            if seeds_r:
                ins.append({"resource": seeds_r, "amount": 1})
            if water_rid:
                ins.append({"resource": water_rid, "amount": 1000})
            out_disp = registry.resources[out_r]["name"]
            _add({
                "id": f"botania-petal-{slugify(out_disp)}-{short_hash(out_r, 6)}",
                "name": f"Petal Apothecary: {out_disp}",
                "category": "botania",
                "machines": ["botania-petal-apothecary"],
                "time": 40,
                "in": ins,
                "out": [{"resource": out_r, "amount": out_amt}],
                "attrs": {"min_tier": 1, "is_magic": True},
            })

    # 5. Portal to Alfheim (ModElvenTradeRecipes.java)
    elven_path = craft_dir / "ModElvenTradeRecipes.java"
    if elven_path.exists():
        txt = elven_path.read_text(encoding="utf-8", errors="replace")
        for raw_args, lv in _iter_calls_with_loops(txt, "BotaniaAPI.registerElvenTradeRecipe"):
            args = _split_java_args(raw_args)
            if len(args) < 2:
                continue
            out_r, out_amt = _resolve_bot_expr(args[0], lv)
            if not out_r:
                continue
            ins = []
            ok = True
            for a in args[1:]:
                ir, iamt = _resolve_bot_expr(a, lv)
                if not ir:
                    ok = False
                    break
                ins.append({"resource": ir, "amount": iamt})
            if not ok or not ins:
                continue
            # Skip identity self-trades (e.g. iron -> iron Easter egg)
            if len(ins) == 1 and ins[0]["resource"] == out_r and ins[0]["amount"] == out_amt:
                continue
            ins.append({"resource": mana_id, "amount": 500})
            out_disp = registry.resources[out_r]["name"]
            sig_key = f"elven:{out_r}:{[(x['resource'], x['amount']) for x in ins]}"
            _add({
                "id": f"botania-elven-{slugify(out_disp)}-{short_hash(sig_key, 6)}",
                "name": f"Elven Trade: {out_disp}",
                "category": "botania",
                "machines": ["botania-elven-portal"],
                "time": 40,
                "in": ins,
                "out": [{"resource": out_r, "amount": out_amt}],
                "attrs": {"min_tier": 3, "is_magic": True},
            })

    return recipes


def _extract_blood_magic_recipes(
    mod_src_root: Path,
    nesql: NESQLData,
    registry: ResourceRegistry,
    find_item: Any,
    find_oredict: Any,
) -> list[dict[str, Any]]:
    """Extract Blood Altar, Alchemic Chemistry Set, and Ritual of Binding from GTNH scripts."""
    recipes: list[dict[str, Any]] = []
    life_ess = registry.get_or_register_fluid("f~AWWayofTime~lifeessence")
    if not life_ess:
        return recipes

    def _resolve_nh_item(expr: str) -> tuple[str | None, int]:
        e = expr.strip()
        # getModItem(Mod.ID, "name", amount [, meta [, nbt]])
        m = re.match(
            r'getModItem\s*\(\s*([A-Za-z0-9_.]+)\s*,\s*"([^"]+)"\s*,\s*(\d+)(?:\s*,\s*(\d+))?',
            e,
        )
        if m:
            mod = _MOD_ENUM_MAP.get(m.group(1), m.group(1).replace(".ID", ""))
            iname, amt, dmg = m.group(2), int(m.group(3)), int(m.group(4) or 0)
            return find_item(mod, iname, dmg), max(1, amt)
        # GTOreDictUnificator.get(OrePrefixes.dust, Materials.X, 1L)
        m = re.match(
            r"GTOreDictUnificator\.get\s*\(\s*OrePrefixes\.([A-Za-z0-9_]+)\s*,\s*Materials\.([A-Za-z0-9_]+)\s*,\s*(\d+)L?\s*\)",
            e,
        )
        if m:
            od = f"{m.group(1)}{m.group(2)}"
            return find_oredict(od), max(1, int(m.group(3)))
        # CustomItemList.X.get(1) or ItemList.X.get(1) -> try OreDict/item name
        m = re.match(r'"([^"]+)"$', e)
        if m:
            return find_oredict(m.group(1)), 1
        return None, 1

    seen_sigs: set[str] = set()
    nh_scripts = [
        mod_src_root / "NewHorizonsCoreMod-2.9.106/src/main/java/com/dreammaster/scripts/ScriptBloodMagic.java",
        mod_src_root / "NewHorizonsCoreMod-2.9.106/src/main/java/com/dreammaster/scripts/ScriptBloodArsenal.java",
    ]

    for script_path in nh_scripts:
        if not script_path.exists():
            continue
        txt = script_path.read_text(encoding="utf-8", errors="replace")

        # 1. Blood Altar recipes
        for call_name in ("AltarRecipeRegistry.registerAltarRecipe", "BloodMagicHelper.addAltarRecipe"):
            for raw_args in _find_call_args(txt, call_name):
                args = _split_java_args(raw_args)
                if len(args) < 5:
                    continue
                out_r, out_amt = _resolve_nh_item(args[0])
                in_r, in_amt = _resolve_nh_item(args[1])
                if not out_r or not in_r:
                    continue
                try:
                    tier = int(args[2].strip())
                    lp = int(args[3].strip())
                    rate = max(1, int(args[4].strip()))
                except ValueError:
                    continue
                sig = f"altar:{in_r}:{in_amt}->{out_r}:{out_amt}@{tier}:{lp}"
                if sig in seen_sigs:
                    continue
                seen_sigs.add(sig)
                out_disp = registry.resources[out_r]["name"]
                recipes.append({
                    "id": f"blood-altar-{slugify(out_disp)}-{short_hash(sig, 6)}",
                    "name": f"Blood Altar: {out_disp}",
                    "category": "blood-magic",
                    "machines": ["blood-altar"],
                    "time": max(1, int((lp + rate - 1) // rate)),
                    "in": [
                        {"resource": in_r, "amount": in_amt},
                        {"resource": life_ess, "amount": lp},
                    ],
                    "out": [{"resource": out_r, "amount": out_amt}],
                    "attrs": {
                        "min_tier": 1,
                        "is_magic": True,
                        "min_altar_tier": max(1, min(6, tier)),
                        "altar_lp": lp,
                        "altar_consumption_rate": rate,
                    },
                })

        # 2. Alchemic Chemistry Set (TEWritingTable.java:L254, L558-L569: 100 ticks, total LP = amountNeeded * 100)
        for raw_args in _find_call_args(txt, "AlchemyRecipeRegistry.registerRecipe"):
            args = _split_java_args(raw_args)
            if len(args) < 3:
                continue
            out_r, out_amt = _resolve_nh_item(args[0])
            if not out_r:
                continue
            try:
                lp_per_tick = int(args[1].strip())
            except ValueError:
                continue
            m_arr = re.search(r"new\s+ItemStack\s*\[\s*\]\s*\{(.*)\}", args[2], re.DOTALL)
            if not m_arr:
                continue
            item_exprs = _split_java_args(m_arr.group(1))
            ins: list[dict[str, Any]] = []
            ok = True
            for ie in item_exprs:
                ir, iamt = _resolve_nh_item(ie)
                if not ir:
                    ok = False
                    break
                ins.append({"resource": ir, "amount": iamt})
            if not ok or not ins:
                continue
            total_lp = max(100, lp_per_tick * 100)
            ins.append({"resource": life_ess, "amount": total_lp})
            ins = merge_duplicate_ports(ins)
            sig = f"alch:{out_r}:{out_amt}:{[(p['resource'], p['amount']) for p in ins]}"
            if sig in seen_sigs:
                continue
            seen_sigs.add(sig)
            out_disp = registry.resources[out_r]["name"]
            recipes.append({
                "id": f"blood-alchemy-{slugify(out_disp)}-{short_hash(sig, 6)}",
                "name": f"Alchemy: {out_disp}",
                "category": "blood-magic",
                "machines": ["alchemic-chemistry-set"],
                "time": 100,
                "in": ins,
                "out": [{"resource": out_r, "amount": out_amt}],
                "attrs": {"min_tier": 1, "is_magic": True},
            })

        # 3. Ritual of Binding (RitualEffectBinding.java: 5,000 LP nominal, 100t)
        for raw_args in _find_call_args(txt, "BindingRegistry.registerRecipe"):
            args = _split_java_args(raw_args)
            if len(args) < 2:
                continue
            out_r, out_amt = _resolve_nh_item(args[0])
            in_r, in_amt = _resolve_nh_item(args[1])
            if not out_r or not in_r:
                continue
            sig = f"bind:{in_r}:{in_amt}->{out_r}:{out_amt}"
            if sig in seen_sigs:
                continue
            seen_sigs.add(sig)
            out_disp = registry.resources[out_r]["name"]
            recipes.append({
                "id": f"blood-binding-{slugify(out_disp)}-{short_hash(sig, 6)}",
                "name": f"Ritual of Binding: {out_disp}",
                "category": "blood-magic",
                "machines": ["blood-binding-ritual"],
                "time": 100,
                "in": [
                    {"resource": in_r, "amount": in_amt},
                    {"resource": life_ess, "amount": 5000},
                ],
                "out": [{"resource": out_r, "amount": out_amt}],
                "attrs": {"min_tier": 2, "is_magic": True},
            })

    # Standard Blood Magic slates fallback if not already emitted from script
    slates = [
        ("Blank Slate", ("minecraft", "stone", 0), ("AWWayofTime", "blankSlate", 0), 1, 1000, 5),
        ("Reinforced Slate", ("AWWayofTime", "blankSlate", 0), ("AWWayofTime", "reinforcedSlate", 0), 2, 2000, 5),
        ("Imbued Slate", ("AWWayofTime", "reinforcedSlate", 0), ("AWWayofTime", "imbuedSlate", 0), 3, 5000, 15),
        ("Demonic Slate", ("AWWayofTime", "imbuedSlate", 0), ("AWWayofTime", "demonicSlate", 0), 4, 15000, 20),
        ("Ethereal Slate", ("AWWayofTime", "demonicSlate", 0), ("AWWayofTime", "etherealSlate", 0), 5, 30000, 30),
    ]
    existing_altar_outs = {r["out"][0]["resource"] for r in recipes if "blood-altar" in r["machines"]}
    for label, inp_spec, out_spec, tier, lp, rate in slates:
        out_r = find_item(*out_spec)
        in_r = find_item(*inp_spec)
        if out_r and in_r and out_r not in existing_altar_outs:
            recipes.append({
                "id": f"blood-altar-{slugify(label)}",
                "name": f"Blood Altar: {label}",
                "category": "blood-magic",
                "machines": ["blood-altar"],
                "time": max(1, int((lp + rate - 1) // rate)),
                "in": [{"resource": in_r, "amount": 1}, {"resource": life_ess, "amount": lp}],
                "out": [{"resource": out_r, "amount": 1}],
                "attrs": {
                    "min_tier": 1,
                    "is_magic": True,
                    "min_altar_tier": tier,
                    "altar_lp": lp,
                    "altar_consumption_rate": rate,
                },
            })

    return recipes


def _extract_witchery_oven_recipes(
    mod_src_root: Path,
    registry: ResourceRegistry,
    find_item: Any,
    find_by_loc: Any,
) -> list[dict[str, Any]]:
    """Extract WitcheryExtras Witches' Oven recipes from OvenRecipes.java."""
    oven_path = mod_src_root / "WitcheryExtras-1.4.20/src/main/java/alkalus/main/core/crafting/OvenRecipes.java"
    if not oven_path.exists():
        return []
    txt = oven_path.read_text(encoding="utf-8", errors="replace")

    # Map Witchery.Items.GENERIC.<field> -> localized name in NESQL
    generic_loc = {
        "itemAshWood": "wood ash",
        "itemEmptyClayJar": "clay jar",
        "itemExhaleOfTheHornedOne": "exhale of the horned one",
        "itemHintOfRebirth": "hint of rebirth",
        "itemBreathOfTheGoddess": "breath of the goddess",
        "itemFoulFume": "foul fume",
        "itemOdourOfPurity": "odour of purity",
        "itemReekOfMisfortune": "reek of misfortune",
        "itemWhiffOfMagic": "whiff of magic",
        "itemCreeperHeart": "creeper heart",
        "itemRedstoneSoup": "redstone soup",
    }

    jar_rid = find_by_loc("witchery", "clay jar")
    recipes: list[dict[str, Any]] = []
    seen_sigs: set[str] = set()

    def _resolve_oven_stack(expr: str) -> tuple[str | None, int]:
        e = expr.strip()
        m = re.search(r"Witchery\.Items\.GENERIC\.([A-Za-z0-9_]+)\.createStack\s*\(\s*(\d*)\s*\)", e)
        if m:
            loc = generic_loc.get(m.group(1))
            amt = int(m.group(2)) if m.group(2) else 1
            return (find_by_loc("witchery", loc) if loc else None), max(1, amt)
        m = re.search(r"Utils\.simpleMetaStack\s*\(\s*Blocks\.([a-z0-9_]+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", e)
        if m:
            return find_item("minecraft", m.group(1), int(m.group(2))), max(1, int(m.group(3)))
        m = re.search(r"new\s+ItemStack\s*\(\s*(?:Blocks|Items)\.([a-z0-9_]+)(?:\s*,\s*(\d+))?(?:\s*,\s*(\d+))?", e)
        if m:
            amt = int(m.group(2)) if m.group(2) else 1
            dmg = int(m.group(3)) if m.group(3) else 0
            return find_item("minecraft", m.group(1), dmg), max(1, amt)
        return None, 1

    for raw_args in _find_call_args(txt, "addRecipe"):
        args = _split_java_args(raw_args)
        if len(args) < 4:
            continue
        in_r, in_amt = _resolve_oven_stack(args[0])
        try:
            jars = int(args[1].strip())
        except ValueError:
            continue
        out1_r, out1_amt = _resolve_oven_stack(args[2])
        out2_r, out2_amt = _resolve_oven_stack(args[3])
        if not in_r or (not out1_r and not out2_r):
            continue
        ins: list[dict[str, Any]] = [{"resource": in_r, "amount": in_amt}]
        if jars > 0 and jar_rid:
            ins.append({"resource": jar_rid, "amount": jars})
        outs: list[dict[str, Any]] = []
        if out1_r:
            outs.append({"resource": out1_r, "amount": out1_amt})
        if out2_r:
            outs.append({"resource": out2_r, "amount": out2_amt})
        ins = merge_duplicate_ports(ins)
        outs = merge_duplicate_ports(outs)
        sig = f"oven:{[(p['resource'], p['amount']) for p in ins]}->{[(p['resource'], p['amount']) for p in outs]}"
        if sig in seen_sigs:
            continue
        seen_sigs.add(sig)
        primary_out = registry.resources[(out2_r or out1_r)]["name"]
        in_name = registry.resources[in_r]["name"]
        recipes.append({
            "id": f"witchery-oven-{slugify(primary_out)}-{short_hash(sig, 6)}",
            "name": f"Witches' Oven: {primary_out} ({in_name})",
            "category": "witchery",
            "machines": ["witchery-oven"],
            "time": 200,
            "in": ins,
            "out": outs,
            "attrs": {"min_tier": 1, "is_magic": True},
        })

    return recipes


def extract_magic_mod_recipes(
    mod_src_root: Path,
    nesql: NESQLData,
    registry: ResourceRegistry,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Extract Botania, Blood Magic / Blood Arsenal, and WitcheryExtras recipes (D14, D50-D51)."""
    mana_id = "mana-botania"
    registry.register_synthetic({
        "id": mana_id,
        "name": "Mana",
        "kind": "mana",
        "tags": ["botania", "mana"],
        "_mod": "Botania",
    })

    # Fast lookup tables over NESQL items & fluids
    by_mid: dict[tuple[str, str, int], str] = {}
    by_mod_loc: dict[tuple[str, str], str] = {}
    special_flowers: dict[str, str] = {}
    for iid, row in nesql.items.items():
        _img, iname, dmg, loc, mod, nbt, _unloc = row
        key = (mod.lower(), iname.lower(), dmg)
        if key not in by_mid or not nbt:
            by_mid[key] = iid
        lkey = (mod.lower(), loc.strip().lower())
        if lkey not in by_mod_loc or not nbt:
            by_mod_loc[lkey] = iid
        if mod.lower() == "botania" and iname.lower() == "specialflower" and nbt:
            m = re.search(r'type:"([^"]+)"', nbt)
            if m and m.group(1) not in special_flowers:
                special_flowers[m.group(1)] = iid

    fluid_by_iname: dict[str, str] = {}
    for fid, row in nesql.fluids.items():
        iname = row[1].lower()
        if iname not in fluid_by_iname or row[3] in ("minecraft", "gregtech", "IC2", "OpenBlocks", "EnderIO"):
            fluid_by_iname[iname] = fid

    def _find_item(mod: str, iname: str, dmg: int = 0) -> str | None:
        iid = by_mid.get((mod.lower(), iname.lower(), dmg))
        if not iid and dmg == 0:
            iid = by_mid.get((mod.lower(), iname.lower(), 0))
        return registry.get_or_register_item(iid) if iid else None

    def _find_fluid(iname: str) -> str | None:
        fid = fluid_by_iname.get(iname.lower())
        return registry.get_or_register_fluid(fid) if fid else None

    def _find_special_flower(ftype: str) -> str | None:
        iid = special_flowers.get(ftype)
        return registry.get_or_register_item(iid) if iid else None

    def _find_oredict(od_name: str) -> str | None:
        ig = nesql.oredict_by_name.get(od_name)
        if not ig:
            return None
        stacks = nesql.item_group_stacks.get(ig, [])
        if not stacks:
            return None
        # Prefer minecraft / Botania / gregtech canonical item
        best = stacks[0][0]
        for iid, _sz in stacks:
            row = nesql.items.get(iid)
            if row and row[4] in ("minecraft", "Botania", "gregtech"):
                best = iid
                break
        return registry.get_or_register_item(best)

    def _find_by_loc(mod: str, loc_lower: str) -> str | None:
        iid = by_mod_loc.get((mod.lower(), loc_lower.lower()))
        return registry.get_or_register_item(iid) if iid else None

    bot_recipes = _extract_botania_recipes(
        mod_src_root / "Botania-1.13.44-GTNH",
        nesql,
        registry,
        mana_id,
        _find_item,
        _find_fluid,
        _find_special_flower,
        _find_oredict,
    )
    bm_recipes = _extract_blood_magic_recipes(
        mod_src_root,
        nesql,
        registry,
        _find_item,
        _find_oredict,
    )
    wi_recipes = _extract_witchery_oven_recipes(
        mod_src_root,
        registry,
        _find_item,
        _find_by_loc,
    )

    stats = {
        "botania": len(bot_recipes),
        "blood_magic": len(bm_recipes),
        "witchery": len(wi_recipes),
    }
    return bot_recipes + bm_recipes + wi_recipes, stats


def extract_steam_boiler_recipes(
    nesql: NESQLData,
    registry: ResourceRegistry,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Synthesize Steam-age boiler recipes (all min_tier=0):
    1. GT Small / High Pressure Coal Boiler (MTEBoilerBronze/Steel.java:L188-L256)
    2. GT High Pressure Lava Boiler (MTEBoilerLava.java:L60-L63, L292-L301, L418-L426)
    3. GT Simple / Advanced Solar Boiler (MTEBoilerSolar/SolarSteel.java; MachineStats.cfg)
    4. Railcraft Solid Fueled Boiler (LP/HP, 1..36 tanks; GTNH Railcraft formula)
    5. Railcraft Liquid Fueled Boiler (LP/HP, 1..36 tanks; Creosote/Ethanol/BioDiesel/Biofuel/Fuel)
    """
    by_mid: dict[tuple[str, str, int], str] = {}
    for iid, row in nesql.items.items():
        _img, iname, dmg, _loc, mod, nbt, _unloc = row
        key = (mod.lower(), iname.lower(), dmg)
        if key not in by_mid or not nbt:
            by_mid[key] = iid

    fluid_by_iname: dict[str, str] = {}
    for fid, row in nesql.fluids.items():
        iname = row[1].lower()
        if iname not in fluid_by_iname or row[3] in ("minecraft", "gregtech", "Railcraft", "Forestry", "BuildCraft|Energy"):
            fluid_by_iname[iname] = fid

    def _find_item(mod: str, iname: str, dmg: int = 0) -> str | None:
        iid = by_mid.get((mod.lower(), iname.lower(), dmg))
        return registry.get_or_register_item(iid) if iid else None

    def _find_fluid(iname: str) -> str | None:
        fid = fluid_by_iname.get(iname.lower())
        return registry.get_or_register_fluid(fid) if fid else None

    def _find_oredict(od_name: str) -> str | None:
        ig = nesql.oredict_by_name.get(od_name)
        if not ig:
            return None
        stacks = nesql.item_group_stacks.get(ig, [])
        if not stacks:
            return None
        best = stacks[0][0]
        for iid, _sz in stacks:
            row = nesql.items.get(iid)
            if row and row[4] in ("minecraft", "gregtech", "Railcraft"):
                best = iid
                break
        return registry.get_or_register_item(best)

    recipes: list[dict[str, Any]] = []
    stats = {
        "gt_small_coal_boiler": 0,
        "gt_lava_boiler": 0,
        "gt_solar_boiler": 0,
        "rc_solid_boiler": 0,
        "rc_liquid_boiler": 0,
    }

    water_rid = _find_fluid("water")
    distilled_water_rid = _find_fluid("ic2distilledwater") or _find_fluid("distilledwater")
    steam_rid = _find_fluid("steam")
    lava_rid = _find_fluid("lava")
    obsidian_rid = _find_item("minecraft", "obsidian", 0)

    # Ash / Dark Ash byproducts for GT Small / HP Coal Boiler (MTEBoilerBronze.java:L201-L256)
    ash_ids = {
        ("ash", "dustTiny"): _find_oredict("dustTinyAsh"),
        ("ash", "dustSmall"): _find_oredict("dustSmallAsh"),
        ("ash", "dust"): _find_oredict("dustAsh"),
        ("dark", "dustTiny"): _find_oredict("dustTinyDarkAsh"),
        ("dark", "dustSmall"): _find_oredict("dustSmallDarkAsh"),
        ("dark", "dust"): _find_oredict("dustDarkAsh"),
    }

    # --- 1 & 4: Collect all valid solid boiler fuels with exact burn ticks ---
    # Each entry: (rid, name, burn_ticks, gt_ash_kind_or_None, is_block)
    # gt_ash_kind: "dark" (Coal/Lignite/CompressedCoal), "ash" (Charcoal/Coke/Diamond/burn>=2000), None (RC only)
    seen_solid: dict[str, tuple[str, int, str | None, bool]] = {}

    def _reg_solid(rid: str | None, burn_ticks: int, gt_ash: str | None, is_block: bool) -> None:
        if not rid or burn_ticks < 10 or rid in seen_solid:
            return
        res_meta = registry.resources.get(rid)
        if not res_meta:
            return
        seen_solid[rid] = (res_meta["name"], burn_ticks, gt_ash, is_block)

    # Curated core GTNH / Vanilla / Railcraft / Thaumcraft solid fuels
    curated_solid: list[tuple[str, str, int, int, str | None, bool]] = [
        ("minecraft", "coal", 0, 1600, "dark", False),
        ("minecraft", "coal", 1, 1600, "ash", False),
        ("minecraft", "coal_block", 0, 16000, "dark", True),
        ("Railcraft", "fuel.coke", 0, 3200, "ash", False),
        ("Railcraft", "cube", 0, 32000, "ash", True),
        ("Thaumcraft", "ItemResource", 0, 6400, "ash", False),        # Alumentum
        ("minecraft", "blaze_rod", 0, 2400, "ash", False),
        ("minecraft", "log", 0, 300, None, True),
        ("minecraft", "planks", 0, 300, None, True),
        ("minecraft", "wooden_slab", 0, 150, None, True),
        ("minecraft", "stick", 0, 100, None, False),
        ("minecraft", "sapling", 0, 100, None, False),
        ("minecraft", "chest", 0, 300, None, True),
        ("gregtech", "gt.blockgem3", 4, 16000, "ash", True),          # Block of Charcoal
        ("gregtech", "gt.blockgem2", 1, 12000, "dark", True),         # Block of Lignite Coal
        ("miscutils", "itemCoalCoke", 0, 3200, "ash", False),
        ("miscutils", "itemCactusCharcoal", 0, 400, "ash", False),
        ("miscutils", "itemSugarCharcoal", 0, 400, "ash", False),
        ("miscutils", "itemCactusCoke", 0, 800, "ash", False),
        ("miscutils", "itemSugarCoke", 0, 800, "ash", False),
        ("ExtraUtilities", "block_compressed_coal", 0, 16000, "dark", True),
        ("Avaritia", "Resource", 0, 16000, "ash", False),             # Diamond Lattice / etc. if any
    ]
    for mod, iname, dmg, bt, gt_ash, is_blk in curated_solid:
        if mod == "Avaritia":
            continue
        _reg_solid(_find_item(mod, iname, dmg), bt, gt_ash, is_blk)

    # Auto-extract all solid fuels from gt.recipe.largeboilerfakefuels (Steel Boiler 1.0 s == 1,600 burn ticks)
    for rid_key, rt in sorted(nesql.recipes.items()):
        if "largeboilerfakefuels" not in rt:
            continue
        gtr = nesql.gt_recipes.get(rid_key)
        igs = nesql.recipe_item_groups.get(rid_key, [])
        if not gtr or not igs:
            continue
        m_bt = re.search(r"Steel Boiler:\s*([0-9.]+)", gtr[1])
        if not m_bt:
            continue
        raw_burn = int(round(float(m_bt.group(1)) * 1600))
        for stack_iid, _sz in nesql.item_group_stacks.get(igs[0][1], [])[:1]:
            rec = nesql.items.get(stack_iid)
            if not rec or rec[5]:
                continue
            r_id = registry.get_or_register_item(stack_iid)
            if not r_id:
                continue
            nl = rec[3].lower()
            unloc_l = rec[6].lower()
            is_blk = "block" in nl or "block" in unloc_l or "cube" in unloc_l or "tile." in unloc_l
            if any(k in nl for k in ("lignite", "coal")) and "charcoal" not in nl and "coke" not in nl:
                gt_ash: str | None = "dark"
            elif any(k in nl for k in ("charcoal", "coke", "diamond")) or raw_burn >= 2000:
                gt_ash = "ash"
            else:
                gt_ash = None
            _reg_solid(r_id, raw_burn, gt_ash, is_blk)

    # Add GT OreDict burnables (Coal/Charcoal/Lignite/Coke/Diamond/Wood canonical forms)
    od_boiler_fuels: list[tuple[str, int, str | None, bool]] = [
        ("gemLignite", 1200, "dark", False),
        ("dustLignite", 1200, "dark", False),
        ("crushedLignite", 1200, "dark", False),
        ("dustCoal", 1600, "dark", False),
        ("crushedCoal", 1600, "dark", False),
        ("dustCharcoal", 1600, "ash", False),
        ("dustSmallCoal", 400, "dark", False),
        ("dustSmallCharcoal", 400, "ash", False),
        ("dustSmallLignite", 375, "dark", False),
        ("dustTinyCoal", 177, "dark", False),
        ("dustTinyCharcoal", 177, "ash", False),
        ("dustTinyLignite", 166, "dark", False),
        ("blockLignite", 12000, "dark", True),
        ("blockCharcoal", 16000, "ash", True),
        ("blockCoal", 16000, "dark", True),
        ("fuelCoke", 3200, "ash", False),
        ("gemDiamond", 32000, "ash", False),
        ("dustDiamond", 32000, "ash", False),
        ("blockDiamond", 32000, "ash", True),
        ("dustWood", 100, None, False),
        ("plateWood", 300, None, False),
        ("dustSulfur", 1600, None, False),
        ("dustSodium", 400, None, False),
        ("gemLithium", 6000, "ash", False),
        ("dustLithium", 6000, "ash", False),
    ]
    for od_name, bt, gt_ash, is_blk in od_boiler_fuels:
        _reg_solid(_find_oredict(od_name), bt, gt_ash, is_blk)

    for fuel_rid, (fname, bt, gt_ash, is_blk) in sorted(seen_solid.items()):
        # 1. GT Small / HP Coal Boiler (MTEBoilerBronze.java:L201-L256)
        if gt_ash is not None and bt >= 10:
            outs: list[dict[str, Any]] = []
            if is_blk:
                ash_rid = ash_ids.get((gt_ash, "dust"))
                if ash_rid:
                    outs.append({"resource": ash_rid, "amount": 1, "chance": 1.0})
            else:
                bound = (5 - (min(bt, 2000) // 400)) + 2
                chance = round(1.0 / bound, 6)
                sz_key = "dust" if bt > 100000 else ("dustSmall" if bt > 10000 else "dustTiny")
                ash_rid = ash_ids.get((gt_ash, sz_key))
                if ash_rid:
                    outs.append({"resource": ash_rid, "amount": 1, "chance": chance})
            recipes.append({
                "id": f"gt-small-boiler-{fuel_rid}",
                "name": f"Coal Boiler: {fname}",
                "category": "gt-generators",
                "machines": ["small-coal-boiler"],
                "time": max(1, (bt // 10) * 46),
                "in": [{"resource": fuel_rid, "amount": 1}],
                "out": outs,
                "attrs": {"min_tier": 0, "boiler_burn_ticks": bt},
            })
            stats["gt_small_coal_boiler"] += 1

        # 4. Railcraft Solid Fueled Boiler (all solid fuels with burn_ticks >= 100)
        if bt >= 100:
            recipes.append({
                "id": f"rc-solid-boiler-{fuel_rid}",
                "name": f"RC Solid Boiler: {fname}",
                "category": "gt-generators",
                "machines": ["railcraft-solid-boiler"],
                "time": max(1, bt),
                "in": [{"resource": fuel_rid, "amount": 1}],
                "out": [],
                "attrs": {"min_tier": 0, "boiler_burn_ticks": bt},
            })
            stats["rc_solid_boiler"] += 1

    # --- 2. GT High Pressure Lava Boiler (MTEBoilerLava.java) ---
    if lava_rid and water_rid and steam_rid:
        lava_outs: list[dict[str, Any]] = [{"resource": steam_rid, "amount": 210000}]
        if obsidian_rid:
            lava_outs.append({"resource": obsidian_rid, "amount": 1})
        recipes.append({
            "id": "gt-lava-boiler-lava",
            "name": "HP Lava Boiler: Lava",
            "category": "gt-generators",
            "machines": ["lava-boiler"],
            "time": 7000,
            "in": [
                {"resource": lava_rid, "amount": 1000},
                {"resource": water_rid, "amount": 1312.5},
            ],
            "out": lava_outs,
            "attrs": {"min_tier": 0},
        })
        stats["gt_lava_boiler"] += 1

    # --- 3. GT Simple / Advanced Solar Boiler (MTEBoilerSolar.java; MachineStats.cfg) ---
    if steam_rid:
        if water_rid:
            recipes.append({
                "id": "gt-solar-boiler-water",
                "name": "Solar Boiler (Water)",
                "category": "gt-generators",
                "machines": ["solar-boiler"],
                "time": 20,
                "in": [{"resource": water_rid, "amount": 1}],
                "out": [{"resource": steam_rid, "amount": 1}],
                "attrs": {"min_tier": 0, "solar_can_calcify": True},
            })
            stats["gt_solar_boiler"] += 1
        if distilled_water_rid:
            recipes.append({
                "id": "gt-solar-boiler-distilled-water",
                "name": "Solar Boiler (Distilled Water)",
                "category": "gt-generators",
                "machines": ["solar-boiler"],
                "time": 20,
                "in": [{"resource": distilled_water_rid, "amount": 1}],
                "out": [{"resource": steam_rid, "amount": 1}],
                "attrs": {"min_tier": 0, "solar_can_calcify": False},
            })
            stats["gt_solar_boiler"] += 1

    # --- 5. Railcraft Liquid Fueled Boiler (FuelManager.addBoilerFuel values per 1,000 L) ---
    # Creosote Oil: 6,400 (GTNH wiki), Ethanol: 16,000 (Railcraft/Forestry),
    # Bio Diesel: 16,000 (HandlerRailcraft.java:L76), Biofuel: 16,000, Fuel/Diesel: 48,000 (Railcraft/BC),
    # EnderIO Hootch: 6,000, Fire Water: 15,000, Rocket Fuel: 11,200.
    rc_liquid_fuels: list[tuple[str, int]] = [
        ("creosote", 6400),
        ("bioethanol", 16000),
        ("biodiesel", 16000),
        ("biofuel", 16000),
        ("fuel", 48000),
        ("hootch", 6000),
        ("fire_water", 15000),
        ("rocket_fuel", 11200),
    ]
    seen_rc_liq: set[str] = set()
    for fname_key, heat_per_bucket in rc_liquid_fuels:
        frid = _find_fluid(fname_key)
        if not frid or frid in seen_rc_liq:
            continue
        seen_rc_liq.add(frid)
        flabel = registry.resources[frid]["name"]
        recipes.append({
            "id": f"rc-liquid-boiler-{frid}",
            "name": f"RC Liquid Boiler: {flabel}",
            "category": "gt-generators",
            "machines": ["railcraft-liquid-boiler"],
            "time": heat_per_bucket,
            "in": [{"resource": frid, "amount": 1000}],
            "out": [],
            "attrs": {"min_tier": 0, "boiler_burn_ticks": heat_per_bucket},
        })
        stats["rc_liquid_boiler"] += 1

    return recipes, stats
