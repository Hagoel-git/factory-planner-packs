"""Extract CropsNH 2.0.142 crop recipes (Crop Manager & Industrial Farm, D41-D45)
and Extreme Industrial Greenhouse (EIG, D47) recipes from mod-src + NESQL.
"""
from __future__ import annotations

import glob
import re
from pathlib import Path
from typing import Any

from .ids import ResourceRegistry, short_hash, slugify
from .nesql import NESQLData

# BiomeDictionary.Type -> template recipe attribute key (matches game.json crop_biome)
_BIOME_ATTR_MAP: dict[str, str] = {
    "PLAINS": "b_plains",
    "FOREST": "b_forest",
    "SWAMP": "b_swamp",
    "JUNGLE": "b_jungle",
    "MAGICAL": "b_magical",
    "HOT": "b_hot",
    "WET": "b_wet",
    "DRY": "b_dry",
    "LUSH": "b_lush",
    "HILLS": "b_hills",
    "MOUNTAIN": "b_hills",
    "NETHER": "b_nether",
    "END": "b_end",
}

_VOLTAGE_INDEX_MAP: dict[str, int] = {
    "ULV": 0, "LV": 1, "MV": 2, "HV": 3, "EV": 4, "IV": 5,
    "LuV": 6, "ZPM": 7, "UV": 8, "UHV": 9, "UEV": 10, "UIV": 11,
    "UMV": 12, "UXV": 13, "MAX": 14,
}


def _build_item_lookup(nesql: NESQLData) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    """Build helper indices into NESQL items for resolving Java expressions."""
    by_mod_iname_dmg: dict[tuple[str, str, int], str] = {}
    by_cropsnh_seed: dict[str, str] = {}  # crop_id_lower -> nesql_iid
    by_loc_lower: dict[str, str] = {}

    for iid, row in nesql.items.items():
        _img, iname, dmg, loc, mod_id, nbt, _unloc = row
        key = (mod_id.lower(), iname.lower(), dmg)
        if key not in by_mod_iname_dmg or not nbt:
            by_mod_iname_dmg[key] = iid
        if mod_id == "cropsnh" and "seed" in iname.lower() and nbt:
            m = re.search(r'crop:"([^"]+)"', nbt)
            if m:
                cid = m.group(1).split(":")[-1].lower()
                if cid not in by_cropsnh_seed:
                    by_cropsnh_seed[cid] = iid
        ll = re.sub(r"§.", "", loc).strip().lower()
        if ll and (ll not in by_loc_lower or mod_id in ("cropsnh", "minecraft", "gregtech")):
            by_loc_lower[ll] = iid

    return by_mod_iname_dmg, by_cropsnh_seed, by_loc_lower


def _resolve_java_item(
    expr: str,
    nesql: NESQLData,
    by_mod_iname_dmg: dict[tuple[str, str, int], str],
    by_loc_lower: dict[str, str],
) -> tuple[str | None, int]:
    """Best-effort resolution of a CropsNH Java ItemStack expression to (nesql_iid, amount)."""
    expr = expr.strip()
    amt = 1

    # CropsNHItemList.<name>.get(N)
    m = re.search(r"CropsNHItemList\.([A-Za-z0-9_]+)\.get\((\d+)[Ll]?", expr)
    if m:
        field, amt = m.group(1), int(m.group(2))
        if field == "thunderLeaf" and "i~cropsnh~materialLeaf~19" in nesql.items:
            return "i~cropsnh~materialLeaf~19", amt
        # Match by camelCase -> words in localized name or internal name
        words = re.sub(r"([A-Z])", r" \1", field).strip().lower()
        # Try exact localized match first
        for cand in (words, words.replace(" leaf", " leaf"), field.lower()):
            if cand in by_loc_lower:
                return by_loc_lower[cand], amt
        # Fallback: search cropsnh items
        fl = field.lower()
        for iid, row in nesql.items.items():
            if row[4] == "cropsnh":
                if fl in row[1].lower() or fl in re.sub(r"[^a-z0-9]", "", row[3].lower()):
                    return iid, amt
        return None, amt

    # new ItemStack(Items.xxx, amt, dmg) or new ItemStack(Blocks.xxx, amt, dmg)
    m = re.search(r"new\s+ItemStack\s*\(\s*(Items|Blocks)\.([a-zA-Z0-9_]+)(?:\s*,\s*(\d+))?(?:\s*,\s*(\d+))?", expr)
    if m:
        name = m.group(2).lower()
        amt = int(m.group(3)) if m.group(3) else 1
        dmg = int(m.group(4)) if m.group(4) else 0
        iid = by_mod_iname_dmg.get(("minecraft", name, dmg)) or by_mod_iname_dmg.get(("minecraft", name, 0))
        if iid:
            return iid, amt
        # Try localized name
        words = name.replace("_", " ")
        if words in by_loc_lower:
            return by_loc_lower[words], amt

    # GTOreDictUnificator.get(OrePrefixes.xxx, Materials.yyy, N)
    m = re.search(r"OrePrefixes\.([A-Za-z0-9_]+)\s*,\s*Materials\.([A-Za-z0-9_]+)\s*,\s*(\d+)", expr)
    if m:
        pref, mat, amt = m.group(1), m.group(2), int(m.group(3))
        od_name = f"{pref}{mat}"
        ig = nesql.oredict_by_name.get(od_name)
        if ig and nesql.item_group_stacks.get(ig):
            return nesql.item_group_stacks[ig][0][0], amt

    # Materials.yyy.getDust(N) / getGems(N) / getNuggets(N) / getDustTiny(N) / getDustSmall(N)
    m = re.search(r"Materials\.([A-Za-z0-9_]+)\.get(DustTiny|DustSmall|Dust|Gems|Ingots|Nuggets)\((\d+)\)", expr)
    if m:
        mat, kind, amt = m.group(1), m.group(2), int(m.group(3))
        pref_map = {
            "DustTiny": "dustTiny", "DustSmall": "dustSmall", "Dust": "dust",
            "Gems": "gem", "Ingots": "ingot", "Nuggets": "nugget",
        }
        ig = nesql.oredict_by_name.get(f"{pref_map[kind]}{mat}")
        if ig and nesql.item_group_stacks.get(ig):
            return nesql.item_group_stacks[ig][0][0], amt

    # ItemList.<name>.get(N)
    m = re.search(r"ItemList\.([A-Za-z0-9_]+)\.get\((\d+)[Ll]?", expr)
    if m:
        field, amt = m.group(1), int(m.group(2))
        if field == "IC2_Resin" and "i~IC2~itemHarz~0" in nesql.items:
            return "i~IC2~itemHarz~0", amt
        words = field.replace("_", " ").lower()
        if words in by_loc_lower:
            return by_loc_lower[words], amt

    # OreDictHelper.getCopiedOreStack("odName"[, amt])
    m = re.search(r'OreDictHelper\.getCopiedOreStack\s*\(\s*"([^"]+)"(?:\s*,\s*(\d+))?', expr)
    if m:
        od_name = m.group(1)
        amt = int(m.group(2)) if m.group(2) else 1
        ig = nesql.oredict_by_name.get(od_name)
        if ig and nesql.item_group_stacks.get(ig):
            return nesql.item_group_stacks[ig][0][0], amt

    # CropsNHUtils.getModItem(ModUtils.ModName, "itemName", amt[, dmg])
    m = re.search(r'CropsNHUtils\.getModItem\s*\(\s*ModUtils\.([A-Za-z0-9_]+)\s*,\s*"([^"]+)"\s*,\s*(\d+)(?:\s*,\s*(\d+))?', expr)
    if m:
        mod_map = {
            "BiomesOPlenty": "BiomesOPlenty", "Natura": "Natura", "TwilightForest": "TwilightForest",
            "Thaumcraft": "Thaumcraft", "TinkerConstruct": "TConstruct", "IndustrialCraft2": "IC2",
            "Witchery": "witchery", "PamsHarvestCraft": "harvestcraft", "Forestry": "Forestry",
            "Botania": "Botania", "BloodMagic": "AWWayofTime", "GregTech": "gregtech",
        }
        mod = mod_map.get(m.group(1), m.group(1)).lower()
        iname, amt = m.group(2).lower(), int(m.group(3))
        dmg = int(m.group(4)) if m.group(4) else 0
        iid = by_mod_iname_dmg.get((mod, iname, dmg)) or by_mod_iname_dmg.get((mod, iname, 0))
        if iid:
            return iid, amt

    # getModItem("mod", "name", amt, dmg)
    m = re.search(r'getModItem\s*\(\s*"([^"]+)"\s*,\s*"([^"]+)"\s*,\s*(\d+)(?:\s*,\s*(\d+))?', expr)
    if m:
        mod, iname, amt = m.group(1).lower(), m.group(2).lower(), int(m.group(3))
        dmg = int(m.group(4)) if m.group(4) else 0
        iid = by_mod_iname_dmg.get((mod, iname, dmg)) or by_mod_iname_dmg.get((mod, iname, 0))
        if iid:
            return iid, amt

    return None, amt


def extract_cropsnh_recipes(
    crops_src_root: Path,
    nesql: NESQLData,
    registry: ResourceRegistry,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Extract all harvestable CropsNH crop recipes from mod-src/CropsNH-2.0.142."""
    by_mod_iname_dmg, by_cropsnh_seed, by_loc_lower = _build_item_lookup(nesql)
    crops_dir = crops_src_root / "src/main/java/com/gtnewhorizon/cropsnh/crops"
    files = sorted(glob.glob(str(crops_dir / "**/*.java"), recursive=True))

    recipes: list[dict[str, Any]] = []
    stats = {"crops_scanned": 0, "crops_emitted": 0, "crops_skipped_non_harvestable": 0, "crops_unresolved_drops": 0}

    for fpath in files:
        if (
            "/abstracts/" in fpath
            or fpath.endswith("CropWeed.java")
            or fpath.endswith("CropMigrator.java")
            or fpath.endswith("CropSlimyBonsai.java")
            or fpath.endswith("CropNautraGlowshroom.java")
        ):
            stats["crops_skipped_non_harvestable"] += 1
            continue
        stats["crops_scanned"] += 1
        txt = Path(fpath).read_text(encoding="utf-8", errors="replace")

        # Determine crop ID and display name
        m_super = re.search(r'super\s*\(\s*"([^"]+)"', txt)
        cls_name = Path(fpath).stem
        crop_id = m_super.group(1) if m_super else re.sub(r"^Crop", "", cls_name)
        is_stone_lily = "extends CropBaseStoneLily" in txt
        is_natura_glowshroom = "extends CropNautraGlowshroom" in txt
        if is_stone_lily and not crop_id.lower().endswith("lily"):
            crop_id = crop_id + "Lily"
        display_name = re.sub(r"([a-z])([A-Z])", r"\1 \2", crop_id).replace("_", " ").strip()
        display_name = display_name[0].upper() + display_name[1:] if display_name else cls_name

        # Tier
        m_tier = re.search(r"public\s+int\s+getTier\s*\(\s*\)\s*\{\s*return\s+(\d+)\s*;", txt)
        if m_tier:
            tier = int(m_tier.group(1))
        elif is_stone_lily:
            tier = 1
        elif is_natura_glowshroom:
            tier = 3
        else:
            tier = 2

        # Growth duration (NHCropCard default: 600 * tier; CropBaseStoneLily: 600)
        m_gd = re.search(r"public\s+int\s+getGrowthDuration\s*\(\s*\)\s*\{\s*return\s+([^;]+);", txt)
        if m_gd:
            gd_expr = m_gd.group(1).strip()
            m_num = re.match(r"^([0-9_]+)$", gd_expr)
            if m_num:
                growth_dur = int(m_num.group(1).replace("_", ""))
            elif "600" in gd_expr:
                growth_dur = 600 * tier
            else:
                growth_dur = 600 * tier
        elif is_stone_lily or is_natura_glowshroom:
            growth_dur = 600
        else:
            growth_dur = 600 * tier

        # Drop chance (CropCard default: 1.0f)
        m_dc = re.search(r"public\s+float\s+getDropChance\s*\(\s*\)\s*\{\s*return\s+([0-9.]+)[fF]?\s*;", txt)
        drop_chance = float(m_dc.group(1)) if m_dc else 1.0

        # Liked biomes
        biome_attrs: dict[str, bool] = {}
        for bm in re.findall(r"BiomeDictionary\.Type\.([A-Z_]+)", txt):
            attr = _BIOME_ATTR_MAP.get(bm)
            if attr:
                biome_attrs[attr] = True

        # Machine-only requirement (Industrial Farm only) & sub-soil (y - 2) requirement
        machine_only = "MachineOnlyGrowthRequirement" in txt
        needs_subsoil = "CropsNHSubSoilTypes" in txt or "addSubSoilRequirement" in txt
        min_seed_bed_tier = 2
        m_vt = re.search(r"VoltageIndex\.([A-Za-z]+)", txt)
        if machine_only and m_vt:
            min_seed_bed_tier = max(2, _VOLTAGE_INDEX_MAP.get(m_vt.group(1), 2))
        machines = ["industrial-farm"] if machine_only else ["crop-manager", "industrial-farm"]

        # Local int constants & ItemStack variable definitions for resolving addDrop(...)
        int_consts: dict[str, int] = {
            "Constants.FLOWER_DYE_DROP_CHANCE": 7500,
            "Constants.FLOWER_ITEM_DROP_CHANCE": 2500,
        }
        for cm in re.finditer(r"(?:final\s+)?int\s+([A-Za-z0-9_]+)\s*=\s*([0-9_]+)\s*;", txt):
            int_consts[cm.group(1)] = int(cm.group(2).replace("_", ""))

        local_stacks: dict[str, str] = {}
        for lm in re.finditer(r"(?:final\s+)?ItemStack\s+([A-Za-z0-9_]+)\s*=\s*([^;]+);", txt):
            local_stacks[lm.group(1)] = lm.group(2).strip()

        # Extract drops: this.addDrop(expr, weight);
        outs: list[dict[str, Any]] = []
        seen_rids: set[str] = set()
        for dm in re.finditer(r"this\.addDrop\s*\(\s*(.+?)\s*,\s*([A-Za-z0-9_.]+)\s*\)\s*;", txt, re.DOTALL):
            d_expr = dm.group(1).strip()
            w_tok = dm.group(2).strip()
            if w_tok in int_consts:
                weight_bp = int_consts[w_tok]
            elif re.match(r"^[0-9_]+$", w_tok):
                weight_bp = int(w_tok.replace("_", ""))
            else:
                continue
            # Expand local ItemStack variable (e.g. `oreBerries.copy()` -> `CropsNHUtils.getModItem(...)`)
            m_var = re.match(r"^([A-Za-z0-9_]+)(?:\.copy\(\s*\))?$", d_expr)
            if m_var and m_var.group(1) in local_stacks:
                d_expr = local_stacks[m_var.group(1)]
            # Expand simple int constants inside expr (e.g. DROP_COUNT -> 1)
            for cname, cval in int_consts.items():
                if "." not in cname and cname in d_expr:
                    d_expr = re.sub(rf"\b{re.escape(cname)}\b", str(cval), d_expr)
            prob = max(0.0001, min(1.0, weight_bp / 10000.0))
            iid, amt = _resolve_java_item(d_expr, nesql, by_mod_iname_dmg, by_loc_lower)
            if iid:
                rid = registry.get_or_register_item(iid)
                if rid and rid not in seen_rids:
                    seen_rids.add(rid)
                    outs.append({"resource": rid, "amount": amt, "chance": round(prob, 4)})

        # CropNautraGlowshroom subclasses pass shroomMeta to super(name, color1, color2, shroomMeta)
        if not outs and is_natura_glowshroom:
            m_gm = re.search(r"super\s*\([^;]+,\s*(\d+)\s*\)\s*;", txt)
            if m_gm:
                iid = by_mod_iname_dmg.get(("natura", "glowshroom", int(m_gm.group(1))))
                if iid:
                    rid = registry.get_or_register_item(iid)
                    if rid:
                        outs.append({"resource": rid, "amount": 1, "chance": 1.0})

        # Stone lilies often drop stone dust derived from materialName
        if not outs and is_stone_lily:
            mat = crop_id.replace("Lily", "").replace("lily", "")
            ig = nesql.oredict_by_name.get(f"dust{mat[0].upper() + mat[1:]}") if mat else None
            if ig and nesql.item_group_stacks.get(ig):
                rid = registry.get_or_register_item(nesql.item_group_stacks[ig][0][0])
                if rid:
                    outs.append({"resource": rid, "amount": 1, "chance": 1.0})

        # Fallback: match item by crop_id in cropsnh or minecraft
        if not outs:
            cid_low = crop_id.lower()
            for cand in (f"{cid_low} leaf", cid_low, display_name.lower()):
                if cand in by_loc_lower:
                    rid = registry.get_or_register_item(by_loc_lower[cand])
                    if rid:
                        outs.append({"resource": rid, "amount": 1, "chance": 1.0})
                        break

        if not outs:
            stats["crops_unresolved_drops"] += 1
            continue

        # Setup: matching CropsNH seed bag if present in NESQL
        setup: list[str] = []
        seed_iid = by_cropsnh_seed.get(crop_id.lower())
        if seed_iid:
            srid = registry.get_or_register_item(seed_iid)
            if srid:
                setup.append(srid)

        r_attrs: dict[str, Any] = {
            "min_tier": 2 if machine_only else 1,
            "crop_tier": tier,
            "crop_growth_dur": growth_dur,
            "crop_drop_chance": round(drop_chance, 4),
            "min_seed_bed_tier": min_seed_bed_tier,
        }
        if needs_subsoil:
            r_attrs["crop_needs_subsoil"] = True
        r_attrs.update(biome_attrs)

        rec_id = f"cropsnh-{slugify(crop_id)}-{short_hash(crop_id, 6)}"
        recipes.append({
            "id": rec_id,
            "name": f"Grow: {display_name}",
            "category": "cropsnh",
            "machines": machines,
            "time": 256,  # 1 growth tick = 256 ticks (12.8s); profile computes exact cycle time
            "in": [],
            "out": outs,
            "setup": setup,
            "attrs": r_attrs,
        })
        stats["crops_emitted"] += 1

    return recipes, stats


def extract_eig_recipes(
    nesql: NESQLData,
    registry: ResourceRegistry,
) -> list[dict[str, Any]]:
    """Synthesize standard Extreme Industrial Greenhouse (EIG) vanilla/regular crop recipes (D47)."""
    # Regular IPlantable non-CropsNH crops supported by EIG
    eig_defs = [
        ("Wheat", "i~minecraft~wheat_seeds~0", [("i~minecraft~wheat~0", 1, 1.0), ("i~minecraft~wheat_seeds~0", 1, 0.5)]),
        ("Carrot", "i~minecraft~carrot~0", [("i~minecraft~carrot~0", 2, 1.0)]),
        ("Potato", "i~minecraft~potato~0", [("i~minecraft~potato~0", 2, 1.0)]),
        ("Nether Wart", "i~minecraft~nether_wart~0", [("i~minecraft~nether_wart~0", 2, 1.0)]),
        ("Sugar Cane", "i~minecraft~reeds~0", [("i~minecraft~reeds~0", 2, 1.0)]),
        ("Cactus", "i~minecraft~cactus~0", [("i~minecraft~cactus~0", 2, 1.0)]),
        ("Melon", "i~minecraft~melon_seeds~0", [("i~minecraft~melon~0", 4, 1.0)]),
        ("Pumpkin", "i~minecraft~pumpkin_seeds~0", [("i~minecraft~pumpkin~0", 1, 1.0)]),
        ("Cocoa Beans", "i~minecraft~dye~3", [("i~minecraft~dye~3", 2, 1.0)]),
        ("Red Mushroom", "i~minecraft~red_mushroom~0", [("i~minecraft~red_mushroom~0", 1, 1.0)]),
        ("Brown Mushroom", "i~minecraft~brown_mushroom~0", [("i~minecraft~brown_mushroom~0", 1, 1.0)]),
    ]
    recipes: list[dict[str, Any]] = []
    for name, seed_iid, drops in eig_defs:
        setup: list[str] = []
        if seed_iid in nesql.items:
            srid = registry.get_or_register_item(seed_iid)
            if srid:
                setup.append(srid)
        outs: list[dict[str, Any]] = []
        for d_iid, amt, ch in drops:
            if d_iid in nesql.items:
                drid = registry.get_or_register_item(d_iid)
                if drid:
                    outs.append({"resource": drid, "amount": amt, "chance": ch})
        if not outs:
            continue
        recipes.append({
            "id": f"eig-{slugify(name)}-{short_hash(name, 6)}",
            "name": f"EIG: {name}",
            "category": "eig",
            "machines": ["extreme-industrial-greenhouse"],
            "time": 100,
            "in": [],
            "out": outs,
            "setup": setup,
            "attrs": {"min_tier": 4},
        })
    return recipes
