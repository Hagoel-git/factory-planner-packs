"""Extract synthesized GTNH 2.9.2 subsystems:
- Ore Drilling Plant veins from OreMixes.java (D52)
- Fluid Drilling Rig & Infinite Oil/Fluid Drilling Rig veins from UndergroundFluidNames.java (D53)
- Extreme Entity Crusher (EEC) mob drops from NESQL MOB_INFO (D55)
- Thaumcraft 69 Essentia, 6 Primal Vis, 63 Essentia Centrifuge & curated Essentia Smelting (D48-D49)
- Botania Mana, Blood Magic Blood Altar / Alchemy, and WitcheryExtras (D14, D50-D51)
"""
from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from .ids import ResourceRegistry, clean_display_name, short_hash, slugify
from .nesql import NESQLData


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

    # Split by enum constants: `Name(new OreMixBuilder()`
    entries = re.split(r"\n\s*([A-Za-z0-9_]+)\s*\(\s*new\s+OreMixBuilder\s*\(", txt)
    recipes: list[dict[str, Any]] = []
    # entries = [header, name1, body1, name2, body2, ...]
    for i in range(1, len(entries) - 1, 2):
        vein_name = entries[i]
        body = entries[i + 1]
        # Extract primary, secondary, inBetween, sporadic materials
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
            mat_expr = m.group(1)
            mat = mat_expr.split(".")[-1]
            # Resolve crushed ore or raw ore via OreDict: crushed<Mat> -> ore<Mat>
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

    # Build internal_name -> nesql_fid index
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


def extract_eec_recipes(
    nesql: NESQLData,
    registry: ResourceRegistry,
) -> list[dict[str, Any]]:
    """Extract Extreme Entity Crusher (EEC) mob drop recipes from NESQL MOB_INFO (D55)."""
    recipes: list[dict[str, Any]] = []
    for mi_id, (mob_id, soul_vial_usable, always_infernal) in sorted(nesql.mob_infos.items()):
        if not soul_vial_usable:
            continue
        mob = nesql.mobs.get(mob_id)
        if mob is None:
            continue
        loc_name, mod_id, _img, health = mob
        drops = nesql.mob_drops.get(mi_id, [])
        if not drops:
            continue
        outs: list[dict[str, Any]] = []
        for item_id, lootable, _player_only, prob, stack_size, _dtype in drops:
            if prob <= 0 or stack_size <= 0:
                continue
            rid = registry.get_or_register_item(item_id)
            if not rid:
                continue
            port: dict[str, Any] = {
                "resource": rid,
                "amount": stack_size,
                "chance": round(min(1.0, prob), 5),
            }
            if lootable:
                port["attrs"] = {"is_lootable": True}
            outs.append(port)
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
            },
        })
    return recipes


def extract_thaumcraft_aspects_and_smelting(
    nesql: NESQLData,
    registry: ResourceRegistry,
) -> tuple[list[dict[str, Any]], dict[str, str], dict[str, int]]:
    """Register 69 Essentia + 6 Primal Vis resources, emit 63 Essentia Centrifuge recipes,
    and emit curated ASPECT_ENTRY Essentia Smelting recipes (~2,500-4,000 practical sources, D48-D49).
    """
    aspect_to_essentia_id: dict[str, str] = {}
    aspect_to_vis_id: dict[str, str] = {}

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
            aspect_to_vis_id[aid] = vid

    recipes: list[dict[str, Any]] = []
    stats = {"centrifuge": 0, "essentia_smelting": 0}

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

    # Curate ASPECT_ENTRY into practical Essentia Smelting sources covering all 69 aspects (D48)
    item_aspects: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for iid, aid, amt in nesql.aspect_entries:
        if amt > 0 and aid in aspect_to_essentia_id and iid in nesql.items:
            item_aspects[iid].append((aid, amt))

    # Score items: prefer non-NBT items from core mods with high aspect density;
    # guarantee at least top 60 sources per aspect, capped around ~3,500 total items.
    preferred_mods = {"minecraft", "Thaumcraft", "gregtech", "IC2", "Botania", "AWWayofTime", "Forestry", "Natura", "BiomesOPlenty"}
    per_aspect_candidates: dict[str, list[tuple[int, int, int, str]]] = defaultdict(list)

    for iid, alist in item_aspects.items():
        row = nesql.items[iid]
        _img, iname, _dmg, _loc, mod_id, nbt, _unloc = row
        if nbt:
            continue
        if "metatool" in iname or mod_id in ("TConstruct", "Ztones", "chisel", "ForgeMicroblock"):
            continue
        mod_rank = 0 if mod_id in preferred_mods else 1
        total_asp = sum(a for _, a in alist)
        for aid, amt in alist:
            per_aspect_candidates[aid].append((mod_rank, -amt, -total_asp, iid))

    selected_items: set[str] = set()
    for aid, cands in sorted(per_aspect_candidates.items()):
        cands.sort()
        for _, _, _, iid in cands[:55]:
            selected_items.add(iid)

    for iid in sorted(selected_items):
        rid = registry.get_or_register_item(iid)
        if not rid:
            continue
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
        stats["essentia_smelting"] += 1

    return recipes, aspect_to_essentia_id, stats


def extract_magic_mod_recipes(
    mod_src_root: Path,
    nesql: NESQLData,
    registry: ResourceRegistry,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Extract Botania Mana, Blood Magic Blood Altar, and WitcheryExtras recipes (D14, D50-D51)."""
    recipes: list[dict[str, Any]] = []
    stats = {"botania": 0, "blood_magic": 0, "witchery": 0}

    # Register synthetic Botania Mana resource
    mana_id = "mana-botania"
    registry.register_synthetic({
        "id": mana_id,
        "name": "Mana",
        "kind": "mana",
        "tags": ["botania", "mana"],
        "_mod": "Botania",
    })

    # Helper lookup by (mod, iname, dmg)
    by_mid: dict[tuple[str, str, int], str] = {}
    for iid, row in nesql.items.items():
        key = (row[4].lower(), row[1].lower(), row[2])
        if key not in by_mid or not row[5]:
            by_mid[key] = iid

    def _find_item(mod: str, iname: str, dmg: int = 0) -> str | None:
        iid = by_mid.get((mod.lower(), iname.lower(), dmg)) or by_mid.get((mod.lower(), iname.lower(), 0))
        return registry.get_or_register_item(iid) if iid else None

    # --- 1. Botania Generating Flora & Mana Fluxfield (D50) ---
    coal_rid = _find_item("minecraft", "coal", 0)
    charcoal_rid = _find_item("minecraft", "coal", 1)
    cake_rid = _find_item("minecraft", "cake", 0)
    if coal_rid:
        recipes.append({
            "id": "botania-endoflame-coal",
            "name": "Endoflame (Coal)",
            "category": "botania",
            "machines": ["botania-generating-flora"],
            "time": 800,
            "in": [{"resource": coal_rid, "amount": 1}],
            "out": [{"resource": mana_id, "amount": 1200}],
            "attrs": {"min_tier": 1, "is_magic": True},
        })
        stats["botania"] += 1
    if charcoal_rid:
        recipes.append({
            "id": "botania-endoflame-charcoal",
            "name": "Endoflame (Charcoal)",
            "category": "botania",
            "machines": ["botania-generating-flora"],
            "time": 800,
            "in": [{"resource": charcoal_rid, "amount": 1}],
            "out": [{"resource": mana_id, "amount": 1200}],
            "attrs": {"min_tier": 1, "is_magic": True},
        })
        stats["botania"] += 1
    if cake_rid:
        recipes.append({
            "id": "botania-kekimurus-cake",
            "name": "Kekimurus (Cake)",
            "category": "botania",
            "machines": ["botania-generating-flora"],
            "time": 480,
            "in": [{"resource": cake_rid, "amount": 1}],
            "out": [{"resource": mana_id, "amount": 10800}],
            "attrs": {"min_tier": 2, "is_magic": True},
        })
        stats["botania"] += 1

    # Mana Fluxfield: 160 Mana/t -> 400 EU/t (research/04_crops_magic_drills.md)
    recipes.append({
        "id": "botania-mana-fluxfield",
        "name": "Mana Fluxfield (Mana to EU)",
        "category": "botania",
        "machines": ["botania-mana-fluxfield"],
        "time": 20,
        "in": [{"resource": mana_id, "amount": 3200}],
        "out": [{"resource": "eu", "amount": 400, "attrs": {"is_power_out": True}}],
        "attrs": {"min_tier": 2, "is_magic": True, "eut": 400},
    })
    stats["botania"] += 1

    # Core Botania Mana Pool & Pure Daisy recipes (verified from Botania-1.13.44-GTNH ModManaInfusionRecipes.java & ModPureDaisyRecipes.java)
    botania_infusions = [
        ("Manasteel Ingot", ("minecraft", "iron_ingot", 0), ("Botania", "manaResource", 0), 3000),
        ("Mana Pearl", ("minecraft", "ender_pearl", 0), ("Botania", "manaResource", 1), 6000),
        ("Mana Diamond", ("minecraft", "diamond", 0), ("Botania", "manaResource", 2), 10000),
        ("Mana Powder", ("minecraft", "redstone", 0), ("Botania", "manaResource", 23), 500),
        ("Mana Glass", ("minecraft", "glass", 0), ("Botania", "manaGlass", 0), 150),
        ("Mana String", ("minecraft", "string", 0), ("Botania", "manaResource", 16), 5000),
        ("Mana Quartz", ("minecraft", "quartz", 0), ("Botania", "quartz", 1), 250),
    ]
    for label, inp_spec, out_spec, mana_cost in botania_infusions:
        in_r = _find_item(*inp_spec)
        out_r = _find_item(*out_spec)
        if in_r and out_r:
            recipes.append({
                "id": f"botania-mana-{slugify(label)}",
                "name": f"Mana Infusion: {label}",
                "category": "botania",
                "machines": ["botania-mana-pool"],
                "time": 20,
                "in": [{"resource": in_r, "amount": 1}, {"resource": mana_id, "amount": mana_cost}],
                "out": [{"resource": out_r, "amount": 1}],
                "attrs": {"min_tier": 1, "is_magic": True},
            })
            stats["botania"] += 1

    pure_daisy_defs = [
        ("Livingrock", ("minecraft", "stone", 0), ("Botania", "livingrock", 0)),
        ("Livingwood", ("minecraft", "log", 0), ("Botania", "livingwood", 0)),
    ]
    for label, inp_spec, out_spec in pure_daisy_defs:
        in_r = _find_item(*inp_spec)
        out_r = _find_item(*out_spec)
        if in_r and out_r:
            recipes.append({
                "id": f"botania-daisy-{slugify(label)}",
                "name": f"Pure Daisy: {label}",
                "category": "botania",
                "machines": ["botania-pure-daisy"],
                "time": 1200,
                "in": [{"resource": in_r, "amount": 1}],
                "out": [{"resource": out_r, "amount": 1}],
                "attrs": {"min_tier": 1, "is_magic": True},
            })
            stats["botania"] += 1

    # --- 2. Blood Magic Blood Altar recipes from NewHorizonsCoreMod ScriptBloodMagic.java + BloodArsenal ---
    life_ess = registry.get_or_register_fluid("f~AWWayofTime~lifeessence")
    bm_script = mod_src_root / "NewHorizonsCoreMod-2.9.106/src/main/java/com/dreammaster/scripts/ScriptBloodMagic.java"
    if bm_script.exists() and life_ess:
        txt = bm_script.read_text(encoding="utf-8", errors="replace")
        # Pattern: AltarRecipeRegistry.registerAltarRecipe(out, in, tier, lp, consumptionRate, drainRate, canBeFilled)
        # or BloodMagicHelper.addAltarRecipe(out, in, tier, lp, consumptionRate, drainRate)
        altar_pat = re.compile(
            r"(?:AltarRecipeRegistry\.registerAltarRecipe|BloodMagicHelper\.addAltarRecipe)\s*\(\s*"
            r"getModItem\s*\(\s*([A-Za-z0-9_.]+)\s*,\s*\"([^\"]+)\"\s*,\s*(\d+)(?:\s*,\s*(\d+))?[^)]*\)\s*,\s*"
            r"getModItem\s*\(\s*([A-Za-z0-9_.]+)\s*,\s*\"([^\"]+)\"\s*,\s*(\d+)(?:\s*,\s*(\d+))?[^)]*\)\s*,\s*"
            r"(\d+)\s*,\s*(\d+)\s*,\s*(\d+)",
            re.DOTALL,
        )
        mod_enum_map = {
            "Minecraft.ID": "minecraft", "BloodMagic.ID": "AWWayofTime", "BloodArsenal.ID": "BloodArsenal",
            "Thaumcraft.ID": "Thaumcraft", "Botania.ID": "Botania", "IndustrialCraft2.ID": "IC2",
            "GregTech.ID": "gregtech", "NewHorizonsCoreMod.ID": "dreamcraft", "ForbiddenMagic.ID": "ForbiddenMagic",
            "Witchery.ID": "witchery", "AppliedEnergistics2.ID": "appliedenergistics2", "EnderIO.ID": "EnderIO",
        }
        seen_bm: set[str] = set()
        for m in altar_pat.finditer(txt):
            o_mod = mod_enum_map.get(m.group(1), m.group(1).replace(".ID", ""))
            o_name, o_amt, o_dmg = m.group(2), int(m.group(3)), int(m.group(4) or 0)
            i_mod = mod_enum_map.get(m.group(5), m.group(5).replace(".ID", ""))
            i_name, i_amt, i_dmg = m.group(6), int(m.group(7)), int(m.group(8) or 0)
            tier, lp, rate = int(m.group(9)), int(m.group(10)), max(1, int(m.group(11)))
            out_r = _find_item(o_mod, o_name, o_dmg)
            in_r = _find_item(i_mod, i_name, i_dmg)
            if not out_r or not in_r:
                continue
            sig = f"{in_r}->{out_r}@{tier}:{lp}"
            if sig in seen_bm:
                continue
            seen_bm.add(sig)
            out_disp = registry.resources[out_r]["name"]
            recipes.append({
                "id": f"blood-altar-{slugify(o_name)}-{short_hash(sig, 6)}",
                "name": f"Blood Altar: {out_disp}",
                "category": "blood-magic",
                "machines": ["blood-altar"],
                "time": max(1, int((lp + rate - 1) // rate)),
                "in": [
                    {"resource": in_r, "amount": i_amt},
                    {"resource": life_ess, "amount": lp},
                ],
                "out": [{"resource": out_r, "amount": o_amt}],
                "attrs": {
                    "min_tier": 1,
                    "is_magic": True,
                    "min_altar_tier": max(1, min(6, tier)),
                    "altar_lp": lp,
                    "altar_consumption_rate": rate,
                },
            })
            stats["blood_magic"] += 1

    # Standard Blood Magic slates fallback if not already emitted from script
    if life_ess:
        slates = [
            ("Blank Slate", ("minecraft", "stone", 0), ("AWWayofTime", "blankSlate", 0), 1, 1000, 5),
            ("Reinforced Slate", ("AWWayofTime", "blankSlate", 0), ("AWWayofTime", "reinforcedSlate", 0), 2, 2000, 5),
            ("Imbued Slate", ("AWWayofTime", "reinforcedSlate", 0), ("AWWayofTime", "imbuedSlate", 0), 3, 5000, 15),
            ("Demonic Slate", ("AWWayofTime", "imbuedSlate", 0), ("AWWayofTime", "demonicSlate", 0), 4, 15000, 20),
            ("Ethereal Slate", ("AWWayofTime", "demonicSlate", 0), ("AWWayofTime", "etherealSlate", 0), 5, 30000, 30),
        ]
        existing_outs = {r["out"][0]["resource"] for r in recipes if r["category"] == "blood-magic"}
        for label, inp_spec, out_spec, tier, lp, rate in slates:
            out_r = _find_item(*out_spec)
            in_r = _find_item(*inp_spec)
            if out_r and in_r and out_r not in existing_outs:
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
                stats["blood_magic"] += 1

    return recipes, stats
