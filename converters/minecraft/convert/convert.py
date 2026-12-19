#!/usr/bin/env python3
"""Deterministic GameData v4 converter for Minecraft — GregTech: New Horizons 2.9.2.

Usage:
    python3 -m converters.minecraft.convert.convert
    python3 converters/minecraft/convert/convert.py
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

# Support running either as module or standalone script
if __name__ == "__main__" and __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from converters.minecraft.convert.extract_crops import extract_cropsnh_recipes, extract_eig_recipes
    from converters.minecraft.convert.extract_special import (
        extract_bee_recipes,
        extract_eec_recipes,
        extract_essentia_smelting_recipes,
        extract_fluid_drilling_recipes,
        extract_magic_mod_recipes,
        extract_ore_drilling_recipes,
        extract_space_pumping_recipes,
        extract_steam_boiler_recipes,
        extract_thaumcraft_aspects_and_smelting,
        extract_thtr_recipes,
    )
    from converters.minecraft.convert.filters import apply_bloat_and_cosmetic_filters, merge_duplicate_ports
    from converters.minecraft.convert.ids import (
        PINNED_FLUID_IDS,
        PINNED_ITEM_IDS,
        ResourceRegistry,
        short_hash,
        slugify,
    )
    from converters.minecraft.convert.machines import (
        EXCLUDED_RECIPE_MAPS,
        PAIRED_MAP_CANONICAL,
        RECIPE_MAP_TO_MACHINES,
        build_machines,
    )
    from converters.minecraft.convert.nesql import NESQLData, load_nesql
else:
    from .extract_crops import extract_cropsnh_recipes, extract_eig_recipes
    from .extract_special import (
        extract_bee_recipes,
        extract_eec_recipes,
        extract_essentia_smelting_recipes,
        extract_fluid_drilling_recipes,
        extract_magic_mod_recipes,
        extract_ore_drilling_recipes,
        extract_space_pumping_recipes,
        extract_steam_boiler_recipes,
        extract_thaumcraft_aspects_and_smelting,
        extract_thtr_recipes,
    )
    from .filters import apply_bloat_and_cosmetic_filters, merge_duplicate_ports
    from .ids import (
        PINNED_FLUID_IDS,
        PINNED_ITEM_IDS,
        ResourceRegistry,
        short_hash,
        slugify,
    )
    from .machines import (
        EXCLUDED_RECIPE_MAPS,
        PAIRED_MAP_CANONICAL,
        RECIPE_MAP_TO_MACHINES,
        build_machines,
    )
    from .nesql import NESQLData, load_nesql

TIER_NAMES = [
    "ULV", "LV", "MV", "HV", "EV", "IV", "LuV", "ZPM", "UV",
    "UHV", "UEV", "UIV", "UMV", "UXV", "MAX",
]
TIER_NAME_TO_IDX = {name: idx for idx, name in enumerate(TIER_NAMES)}
TIER_V = [
    8, 32, 128, 512, 2048, 8192, 32768, 131072, 524288,
    2097152, 8388608, 33554432, 134217728, 536870912, 2147483640,
]

FUEL_MAP_KINDS: dict[str, str] = {
    "gt.recipe.dieselgeneratorfuel": "diesel",
    "gt.recipe.extremedieselgeneratorfuel": "diesel",
    "gt.recipe.gasturbinefuel": "gas",
    "gt.recipe.plasmageneratorfuels": "plasma",
    "gt.recipe.semifluidgeneratorfuels": "semifluid",
    "gt.recipe.rocketenginefuel": "rocket",
    "gt.recipe.thermalgeneratorfuel": "geothermal",
    "gt.recipe.magicfuels": "magic",
    "bw.fuels.acidgens": "acid",
    "gt.recipe.smallnaquadahreactor": "naquadah",
    "gt.recipe.largenaquadahreactor": "naquadah",
    "gt.recipe.fluidnaquadahreactor": "naquadah",
    "gt.recipe.hugenaquadahreactor": "naquadah",
    "gt.recipe.extrahugenaquadahreactor": "naquadah",
    "gt.recipe.RTGgenerators": "rtg",
}

DTPF_CATALYST_TIER = {
    "fluid-excited-dtcc": 1,
    "fluid-excited-dtpc": 2,
    "fluid-excited-dtrc": 3,
    "fluid-excited-dtec": 4,
    "fluid-excited-dtsc": 5,
}

# Machine priority rank for D10 deduplication when merging machine lists
_MACHINE_RANK: dict[str, int] = {}


def _tier_from_voltage(eut: int, tier_str: str) -> int:
    if tier_str in TIER_NAME_TO_IDX:
        return TIER_NAME_TO_IDX[tier_str]
    for idx, v in enumerate(TIER_V):
        if eut <= v:
            return idx
    return 14


def _clean_num(val: float | int) -> float | int:
    if isinstance(val, int):
        return val
    if math.isfinite(val) and abs(val - round(val)) < 1e-9:
        return int(round(val))
    return round(val, 6)


def _compact_port(port: dict[str, Any]) -> Any:
    """Emit compact short-form tuple [res, amt] or [res, amt, chance] when no attrs/resource_param exist (HARD RULE 4)."""
    res = port["resource"]
    amt = _clean_num(port["amount"])
    ch = _clean_num(port.get("chance", 1.0))
    attrs = port.get("attrs")
    rparam = port.get("resource_param")
    if not attrs and not rparam:
        if ch == 1 or ch == 1.0:
            return [res, amt]
        return [res, amt, ch]
    out: dict[str, Any] = {"res": res, "amount": amt}
    if rparam:
        out["resource_param"] = rparam
    if ch != 1 and ch != 1.0:
        out["chance"] = ch
    if attrs:
        out["attrs"] = attrs
    return out


def _recipe_signature(canon_map: str, ins: list[dict[str, Any]], outs: list[dict[str, Any]], setup: list[str], attrs: dict[str, Any]) -> str:
    """Canonical signature for D9 unification & deterministic short_hash IDs."""
    in_sig = sorted((p["resource"], _clean_num(p["amount"]), (p.get("attrs") or {}).get("oredict_tag", "")) for p in ins)
    out_sig = sorted((p["resource"], _clean_num(p["amount"]), _clean_num(p.get("chance", 1.0))) for p in outs)
    setup_sig = sorted(setup)
    key_attrs = (
        attrs.get("eut", 0),
        attrs.get("coil_heat", 0),
        attrs.get("min_casing_tier", 0),
        attrs.get("is_precise", False),
        attrs.get("glass_tier", 0),
    )
    return json.dumps([canon_map, in_sig, out_sig, setup_sig, key_attrs], separators=(",", ":"))


def _map_to_category(canon_map: str) -> str:
    if canon_map.startswith("rt~minecraft~crafting"):
        return "minecraft-crafting"
    if canon_map == "rt~minecraft~furnace":
        return "minecraft-smelting"
    if canon_map.startswith("rt~thaumcraft~"):
        return "thaumcraft"
    if canon_map.startswith("rt~avaritia~"):
        return "avaritia"
    if canon_map.startswith("gt.recipe.nanochip."):
        return "gt-nanochip"
    if canon_map.startswith("gt.recipe.purificationplant"):
        return "gt-waterline"
    if canon_map in FUEL_MAP_KINDS:
        return "gt-generators"
    if canon_map.startswith("gt.recipe.fog_"):
        return "gt-godforge"
    short = canon_map.replace("gt.recipe.", "").replace("gg.recipe.", "").replace("bw.recipe.", "").replace("gtnhlanth.recipe.", "").replace("kubatech.", "")
    return f"gt-{slugify(short)}"


def _add_steam_turbine_recipes(registry: ResourceRegistry) -> list[dict[str, Any]]:
    """Emit standard Steam / HP Steam / Supercritical Steam turbine recipes for Batch 3 turbines."""
    out: list[dict[str, Any]] = []
    steam = registry.get_or_register_fluid("f~IC2~ic2steam")
    sh_steam = registry.get_or_register_fluid("f~IC2~ic2superheatedsteam")
    sc_steam = registry.get_or_register_fluid("f~GoodGenerator~supercriticalsteam")
    d_water = registry.get_or_register_fluid("f~IC2~ic2distilledwater")

    if steam and d_water:
        out.append({
            "id": "gt-turbine-steam",
            "name": "Steam Turbine",
            "category": "gt-generators",
            "machines": ["gen-steam", "large-steam-turbine", "xl-steam-turbine"],
            "time": 20,
            "in": [{"resource": steam, "amount": 1000, "attrs": {"is_fuel_in": True}}],
            "out": [
                {"resource": "eu", "amount": 500, "attrs": {"is_power_out": True}},
                {"resource": d_water, "amount": 6, "attrs": {"is_return_fluid": True}},
            ],
            "attrs": {"min_tier": 1, "fuel_value": 1, "fuel_unit": 2, "fuel_kind": "steam"},
        })
    if sh_steam and steam:
        out.append({
            "id": "gt-turbine-hp-steam",
            "name": "HP Steam Turbine",
            "category": "gt-generators",
            "machines": ["large-hp-steam-turbine", "xl-hp-steam-turbine"],
            "time": 20,
            "in": [{"resource": sh_steam, "amount": 1000, "attrs": {"is_fuel_in": True}}],
            "out": [
                {"resource": "eu", "amount": 1000, "attrs": {"is_power_out": True}},
                {"resource": steam, "amount": 1000, "attrs": {"is_return_fluid": True}},
            ],
            "attrs": {"min_tier": 4, "fuel_value": 1, "fuel_unit": 1, "fuel_kind": "hp_steam"},
        })
    if sc_steam and sh_steam:
        out.append({
            "id": "gt-turbine-sc-steam",
            "name": "Supercritical Steam Turbine",
            "category": "gt-generators",
            "machines": ["large-sc-steam-turbine", "xl-sc-steam-turbine"],
            "time": 20,
            "in": [{"resource": sc_steam, "amount": 1000, "attrs": {"is_fuel_in": True}}],
            "out": [
                {"resource": "eu", "amount": 10000, "attrs": {"is_power_out": True}},
                {"resource": sh_steam, "amount": 1000, "attrs": {"is_return_fluid": True}},
            ],
            "attrs": {"min_tier": 5, "fuel_value": 10, "fuel_unit": 1, "fuel_kind": "sc_steam"},
        })
    return out


def convert_nesql_recipes(
    nesql: NESQLData,
    registry: ResourceRegistry,
    aspect_item_to_essentia: dict[str, str] | None = None,
    aspect_item_to_vis: dict[str, str] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Convert all eligible NESQL recipes into intermediate recipe dicts with D9 unification."""
    aspect_item_to_essentia = aspect_item_to_essentia or {}
    aspect_item_to_vis = aspect_item_to_vis or {}
    skipped = Counter()
    unmapped_maps = Counter()
    unified_by_sig: dict[str, dict[str, Any]] = {}
    ordered_sigs: list[str] = []

    for rid, rt_id in sorted(nesql.recipes.items()):
        parts = rt_id.split("~")
        if len(parts) >= 3 and parts[1] == "gregtech":
            raw_map = parts[2]
        else:
            raw_map = rt_id

        if raw_map in EXCLUDED_RECIPE_MAPS:
            skipped[f"excluded_map:{raw_map}"] += 1
            continue

        canon_map = PAIRED_MAP_CANONICAL.get(raw_map, raw_map)
        # Use raw_map's own machine list so multiblock-only recipes (e.g. LCR / MultiMixer)
        # never leak onto singleblocks; keep extremedieselgeneratorfuel routed via canon_map
        # so Large Combustion Engine accepts High Octane Gasoline when boosted.
        if raw_map == "gt.recipe.extremedieselgeneratorfuel":
            machines = RECIPE_MAP_TO_MACHINES.get(canon_map)
        else:
            machines = RECIPE_MAP_TO_MACHINES.get(raw_map) or RECIPE_MAP_TO_MACHINES.get(canon_map)
        if not machines:
            unmapped_maps[raw_map] += 1
            skipped["unmapped_recipe_map"] += 1
            continue
        machines = list(machines)

        # Gather inputs
        ins: list[dict[str, Any]] = []
        setup: list[str] = []
        first_raw_item_iid: str | None = None

        for _slot_k, ig_id in sorted(nesql.recipe_item_groups.get(rid, [])):
            iid, sz, choice_tag = registry.resolve_item_group(ig_id)
            if not iid:
                continue
            # Wire Thaumcraft aspectrecipeindex inputs directly to essentia-* / vis-* resources
            if iid in aspect_item_to_essentia:
                is_arcane = canon_map in ("rt~thaumcraft~crafting~shaped", "rt~thaumcraft~crafting~shapeless")
                res_id = aspect_item_to_vis.get(iid) if is_arcane else None
                if not res_id:
                    res_id = aspect_item_to_essentia[iid]
                choice_tag = None
            else:
                res_id = registry.get_or_register_item(iid)
            if not res_id:
                continue
            if sz <= 0:
                if res_id not in setup:
                    setup.append(res_id)
            else:
                if first_raw_item_iid is None:
                    first_raw_item_iid = iid
                port: dict[str, Any] = {"resource": res_id, "amount": sz}
                if choice_tag:
                    port["attrs"] = {"oredict_tag": choice_tag}
                ins.append(port)

        for _slot_k, fg_id in sorted(nesql.recipe_fluid_groups.get(rid, [])):
            fid, amt = registry.resolve_fluid_group(fg_id)
            if not fid:
                continue
            res_id = registry.get_or_register_fluid(fid)
            if not res_id:
                continue
            if amt <= 0:
                if res_id not in setup:
                    setup.append(res_id)
            else:
                ins.append({"resource": res_id, "amount": amt})

        # Special items -> setup
        for sp_iid in nesql.gt_special_items.get(rid, []):
            srid = registry.get_or_register_item(sp_iid)
            if srid and srid not in setup:
                setup.append(srid)

        # Gather outputs
        outs: list[dict[str, Any]] = []
        for _slot_k, iid, sz, prob in sorted(nesql.recipe_item_outputs.get(rid, [])):
            if sz <= 0 or prob <= 0:
                continue
            res_id = registry.get_or_register_item(iid)
            if not res_id:
                continue
            outs.append({"resource": res_id, "amount": sz, "chance": min(1.0, prob)})

        for _slot_k, fid, amt, prob in sorted(nesql.recipe_fluid_outputs.get(rid, [])):
            if amt <= 0 or prob <= 0:
                continue
            res_id = registry.get_or_register_fluid(fid)
            if not res_id:
                continue
            outs.append({"resource": res_id, "amount": amt, "chance": min(1.0, prob)})

        # GT metadata & recipe parameters
        gtr = nesql.gt_recipes.get(rid)
        meta = nesql.gt_metadata.get(rid, {})
        r_attrs: dict[str, Any] = {}
        time_ticks = 20

        if gtr is not None:
            _gtr_id, add_info, amp, dur, sp_val, _clean, _lowg, eut, vtier_str = gtr
            time_ticks = max(1, int(dur)) if dur and dur > 0 else 20
            min_t = _tier_from_voltage(eut, vtier_str)
            if eut > 0:
                r_attrs["eut"] = int(eut)
            if min_t > 0:
                r_attrs["min_tier"] = min_t
            if amp and amp > 1:
                r_attrs["recipe_amperage"] = int(amp)
            if meta.get("recycle") == 1:
                r_attrs["is_recycling"] = True
            if "coil_heat" in meta and meta["coil_heat"] > 0:
                r_attrs["coil_heat"] = int(meta["coil_heat"])
            elif canon_map in ("gt.recipe.blastfurnace", "gt.recipe.plasmaforge", "gt.recipe.alloyblastsmelter", "gt.recipe.vacfurnace", "gt.recipe.fog_molten") and sp_val > 0:
                r_attrs["coil_heat"] = int(sp_val)

            # Specialized multiblock metadata
            if "chemplant_casing_tier" in meta:
                r_attrs["min_casing_tier"] = max(0, int(meta["chemplant_casing_tier"]) - 1)
            if "coal_casing_tier" in meta:
                r_attrs["min_casing_tier"] = int(meta["coal_casing_tier"])
            if "defc_casing_tier" in meta:
                r_attrs["min_casing_tier"] = int(meta["defc_casing_tier"])
            if "precise_assembler_casing_tier" in meta:
                r_attrs["min_casing_tier"] = int(meta["precise_assembler_casing_tier"])
            if canon_map == "gg.recipe.precise_assembler":
                r_attrs["is_precise"] = True
            if "GLASS" in meta:
                r_attrs["glass_tier"] = int(meta["GLASS"])
            if "pcb_factory_tier" in meta:
                r_attrs["min_pcb_tier"] = int(meta["pcb_factory_tier"])
            if canon_map == "gt.recipe.pcbfactory":
                r_attrs["uses_nanite_bus"] = True
                if "biochamber" in add_info.lower():
                    r_attrs["requires_biochamber"] = True
            if "nano_forge_tier" in meta:
                r_attrs["min_nanoforge_tier"] = int(meta["nano_forge_tier"])
            if "space_elevator_module_tier" in meta:
                r_attrs["min_module_tier"] = int(meta["space_elevator_module_tier"])
            if canon_map == "gt.recipe.fusionreactor":
                r_attrs["fusion_startup"] = int(meta.get("fusion_threshold") or sp_val or 0)
            if canon_map == "gt.recipe.quantumforcesmelter":
                r_attrs["min_qft_tier"] = int(meta.get("qft_focus_tier") or max(1, sp_val))
                r_attrs["qft_output_count"] = max(1, len(outs))
            if canon_map == "gt.recipe.fog_plasma":
                r_attrs["fog_plasma_tier"] = int(meta.get("fog_plasma_tier", 0))
                if meta.get("fog_plasma_multistep"):
                    r_attrs["fog_multistep"] = True
            if canon_map == "gt.recipe.lftr" and "lftr_output_power" in meta:
                r_attrs["lftr_output_power"] = int(meta["lftr_output_power"])
            if canon_map == "gt.recipe.researchStation":
                r_attrs["computation"] = int(meta.get("research_station_data") or max(1, dur))
                r_attrs["min_computation_per_s"] = 1
            elif canon_map == "gt.recipe.scanner":
                r_attrs["is_scanner_research"] = True
                r_attrs["computation"] = max(1, int(dur))

            # Macerator output slot tier gating (Round 3: 1 LV/MV, 2 HV, 3 EV, 4 IV+)
            if canon_map == "gt.recipe.macerator":
                slot_tiers = [0, 3, 4, 5]
                for idx, o in enumerate(outs):
                    st = slot_tiers[min(idx, len(slot_tiers) - 1)]
                    if st > 0:
                        o.setdefault("attrs", {})["min_tier"] = st

            # Bacterial Vat primary fluid scaling tag
            if canon_map == "bw.recipe.BacteriaVat":
                for p in ins + outs:
                    if registry.resources.get(p["resource"], {}).get("kind") == "fluid":
                        p.setdefault("attrs", {})["vat_scaled"] = True

            # DTPF catalyst / residue tagging
            if canon_map == "gt.recipe.plasmaforge":
                for p in ins:
                    if p["resource"] in DTPF_CATALYST_TIER:
                        p.setdefault("attrs", {})["is_dtpf_catalyst"] = True
                        r_attrs["dtpf_catalyst_tier"] = DTPF_CATALYST_TIER[p["resource"]]
                for p in outs:
                    if p["resource"] == "fluid-dtr":
                        p.setdefault("attrs", {})["is_dtpf_residue"] = True

            # Waterline water I/O tagging
            if canon_map.startswith("gt.recipe.purificationplant"):
                time_ticks = 2400
                for p in ins:
                    if registry.resources.get(p["resource"], {}).get("kind") == "fluid":
                        p.setdefault("attrs", {})["is_water_io"] = True
                for p in outs:
                    if registry.resources.get(p["resource"], {}).get("kind") == "fluid":
                        p.setdefault("attrs", {})["is_water_out"] = True
                        p["attrs"]["is_water_io"] = True

            # Tree Growth Simulator output mode tagging
            if canon_map == "gt.recipe.treefarm":
                time_ticks = 100
                tgs_modes = ["log", "sapling", "leaf", "fruit"]
                for idx, o in enumerate(outs):
                    o.setdefault("attrs", {})["tgs_mode"] = tgs_modes[min(idx, len(tgs_modes) - 1)]

            # IC2 Nuclear Reactor rod life
            if canon_map == "gt.recipe.ic2nuke":
                time_ticks = 10000 * 20
                if "breeder" in add_info.lower():
                    r_attrs["is_breeder_rod"] = True

            # Fuel generator maps (Batch 3)
            if canon_map in FUEL_MAP_KINDS:
                fkind = FUEL_MAP_KINDS[canon_map]
                fv = int(meta.get("fuel_value") or sp_val or 0)
                if fv <= 0 or not ins:
                    skipped[f"empty_fuel:{canon_map}"] += 1
                    continue
                # Unwrap fluid-container items (cells/buckets/cans) to their underlying fluid
                if first_raw_item_iid and first_raw_item_iid in nesql.fluid_containers:
                    fc_fid, fc_amt, fc_empty_iid = nesql.fluid_containers[first_raw_item_iid]
                    fluid_res_id = registry.get_or_register_fluid(fc_fid)
                    if fluid_res_id:
                        ins[0] = {"resource": fluid_res_id, "amount": max(1, int(fc_amt))}
                        if fc_empty_iid:
                            empty_res_id = registry.get_or_register_item(fc_empty_iid)
                            if empty_res_id:
                                outs = [o for o in outs if o["resource"] != empty_res_id]
                ins[0].setdefault("attrs", {})["is_fuel_in"] = True
                is_solid = registry.resources.get(ins[0]["resource"], {}).get("kind") == "item"
                r_attrs["fuel_value"] = fv
                r_attrs["fuel_unit"] = int(ins[0]["amount"]) if not is_solid else 1
                r_attrs["is_solid_fuel"] = is_solid
                r_attrs["fuel_kind"] = fkind
                if fkind == "magic":
                    r_attrs["is_magic"] = True
                if not any(o["resource"] == "eu" for o in outs):
                    outs.insert(0, {"resource": "eu", "amount": max(1, fv), "attrs": {"is_power_out": True}})
                time_ticks = 20

            # Large Boiler fuels
            if canon_map == "gt.recipe.largeboilerfakefuels":
                if not ins:
                    skipped["empty_boiler_fuel"] += 1
                    continue
                ins[0].setdefault("attrs", {})["is_fuel_in"] = True
                m_bt = re.search(r"Steel Boiler:\s*([0-9.]+)", add_info)
                burn_s = float(m_bt.group(1)) if m_bt else max(1.0, float(sp_val or 1))
                time_ticks = max(1, int(round(burn_s * 20)))
                # Steam output is emitted via gt_large_boiler extra_ports; add placeholder steam_out attr
                r_attrs["steam_out"] = 1

            # Thermal Boiler
            if canon_map == "gt.recipe.thermalboiler":
                if len(outs) > 1:
                    r_attrs["has_filter_outputs"] = True
                    for o in outs:
                        if registry.resources.get(o["resource"], {}).get("kind") == "item":
                            o.setdefault("attrs", {})["is_filter_output"] = True

            # Extreme Heat Exchanger
            if canon_map == "gg.recipe.extreme_heat_exchanger":
                if not ins or not outs:
                    skipped["empty_ehe"] += 1
                    continue
                time_ticks = 20
                for p in ins:
                    if p["resource"] in ("fluid-distilled-water", "fluid-water"):
                        p.setdefault("attrs", {})["is_ehe_water"] = True
                    else:
                        p.setdefault("attrs", {})["is_ehe_hot_fluid"] = True
                for o in outs:
                    if "steam" in o["resource"]:
                        o.setdefault("attrs", {})["is_ehe_steam"] = True
                r_attrs["ehe_is_superheated"] = True
                r_attrs["ehe_base_eut"] = 2000
                r_attrs["ehe_max_consume"] = max(1, int(ins[0]["amount"]))
                r_attrs["ehe_threshold"] = max(1, int(ins[0]["amount"]) // 2)
                r_attrs["ehe_unit_steam_power"] = 1

            # Eye of Harmony
            if canon_map == "gt.recipe.eyeofharmony":
                r_attrs["eoh_base_chance"] = 1.0
                r_attrs["eoh_hydrogen"] = 1000000000
                r_attrs["eoh_helium"] = 1000000000
                r_attrs["eoh_eu_start"] = 1000000000000
                r_attrs["eoh_eu_output"] = 1000000000000
                # Filter out H/He/RawStarMatter from direct inputs since profile handles via extra_ports
                ins = [p for p in ins if p["resource"] not in ("fluid-hydrogen", "fluid-helium", "fluid-raw-star-matter")]

            # Void Miner
            if canon_map == "gt.recipe.voidminer":
                time_ticks = 10
                # Dimension display block -> setup (non-consumed)
                for p in ins:
                    if p["resource"] not in setup:
                        setup.append(p["resource"])
                ins = []
                r_attrs["min_tier"] = 6
        else:
            # Non-GT recipe (Vanilla, Thaumcraft, Avaritia)
            if canon_map == "rt~minecraft~furnace":
                # GT5u FurnaceBackend.java:L41-L42 (4 EU/t, 128t for Electric/Steam/Multi/Godforge furnaces;
                # vanilla Furnace overrides craft_time to 200t = 10 s in vanilla_station)
                time_ticks = 128
                r_attrs["eut"] = 4
            elif canon_map.startswith("rt~thaumcraft~"):
                time_ticks = 40
                r_attrs["is_magic"] = True
            else:
                time_ticks = 20

        # Merge identical duplicate ports (V-W-3)
        ins = merge_duplicate_ports(ins)
        outs = merge_duplicate_ports(outs)

        # Bind port-bound resource_choice params input_slot_1..6 after port merging (D11, V-PROF-4)
        slot_num = 1
        stripped_oredict = False
        for p in ins:
            if (p.get("attrs") or {}).get("oredict_tag") and slot_num <= 6:
                p["resource_param"] = f"input_slot_{slot_num}"
                slot_num += 1
            elif (p.get("attrs") or {}).get("oredict_tag"):
                p["attrs"].pop("oredict_tag", None)
                if not p["attrs"]:
                    p.pop("attrs", None)
                stripped_oredict = True
        if stripped_oredict:
            ins = merge_duplicate_ports(ins)

        # Skip recipes with neither inputs nor outputs (or no outputs except large boiler)
        if not outs and canon_map != "gt.recipe.largeboilerfakefuels":
            skipped[f"no_outputs:{canon_map}"] += 1
            continue

        # Guard singleblock fluid-slot limits (1 fluid in / 1 fluid out on Mixer & Chemical Reactor)
        in_fluids = sum(1 for p in ins if registry.resources.get(p["resource"], {}).get("kind") == "fluid")
        out_fluids = sum(1 for p in outs if registry.resources.get(p["resource"], {}).get("kind") == "fluid")
        if in_fluids > 1 or out_fluids > 1:
            filtered_m = [
                m for m in machines
                if m not in ("electric-chemical-reactor", "electric-mixer", "steam-mixer")
            ]
            if filtered_m:
                machines = filtered_m

        # Super / Quantum Tank (0 EU/t, 1 tick) for fluid <-> container canning recipes
        if canon_map == "gt.recipe.canner" and r_attrs.get("eut", 0) <= 1:
            in_items = len(ins) - in_fluids
            out_items = len(outs) - out_fluids
            is_fill = (in_items == 1 and in_fluids == 1 and out_items == 1 and out_fluids == 0)
            is_empty = (in_items == 1 and in_fluids == 0 and out_items == 1 and out_fluids == 1)
            if is_fill or is_empty:
                machines = ["fluid-tank", "electric-fluid-canner", "electric-canner"]

        # Display name derived from fuel input (for generators/boilers) or first output
        if canon_map in FUEL_MAP_KINDS and ins:
            primary_res = registry.resources.get(ins[0]["resource"], {})
            rname = f"Fuel: {primary_res.get('name', ins[0]['resource'])}"
        elif outs:
            primary_res = registry.resources.get(outs[0]["resource"], {})
            rname = primary_res.get("name", outs[0]["resource"])
        elif ins:
            primary_res = registry.resources.get(ins[0]["resource"], {})
            rname = f"Burn: {primary_res.get('name', ins[0]['resource'])}"
        else:
            rname = canon_map

        sig = _recipe_signature(canon_map, ins, outs, setup, r_attrs)
        existing = unified_by_sig.get(sig)
        if existing is not None:
            # D9: merge machines preserving D10 preference order
            merged = list(existing["machines"])
            for m in machines:
                if m not in merged:
                    merged.append(m)
            pref = RECIPE_MAP_TO_MACHINES.get(canon_map, [])
            pref_idx = {m: i for i, m in enumerate(pref)}
            merged.sort(key=lambda m: pref_idx.get(m, 999))
            existing["machines"] = merged
            skipped["d9_unified_duplicates"] += 1
            continue

        cat = _map_to_category(canon_map)
        rec_id = f"{cat}-{short_hash(sig, 10)}"
        rec_obj: dict[str, Any] = {
            "id": rec_id,
            "name": rname,
            "category": cat,
            "machines": list(machines),
            "time": time_ticks,
            "in": ins,
            "out": outs,
            "attrs": r_attrs,
            "_raw_map": raw_map,
        }
        if setup:
            rec_obj["setup"] = setup

        unified_by_sig[sig] = rec_obj
        ordered_sigs.append(sig)

    recipes = [unified_by_sig[s] for s in ordered_sigs]
    return recipes, {
        "skipped": dict(sorted(skipped.items())),
        "unmapped_maps": dict(sorted(unmapped_maps.items())),
    }


def _clean_output_dir(pack_dir: Path) -> None:
    """Clean ONLY target pack JSON files (never icons.pak or sibling packs, HARD RULE 2)."""
    pack_dir.mkdir(parents=True, exist_ok=True)
    for p in pack_dir.glob("*.json"):
        p.unlink()
    for sub in ("resources", "recipes"):
        subdir = pack_dir / sub
        if subdir.exists():
            for p in subdir.glob("*.json"):
                p.unlink()
        else:
            subdir.mkdir(parents=True, exist_ok=True)


def _dump_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    path.write_text(text, encoding="utf-8")


def _dump_compact_json(path: Path, obj: Any) -> None:
    """Compact deterministic JSON for large sharded recipe/resource files (fast load & small footprint)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n"
    path.write_text(text, encoding="utf-8")


def main() -> int:
    repo_root = Path(__file__).resolve().parents[3]
    raw_root = repo_root / "raw/minecraft/GTNH-2.9.2"
    conv_root = repo_root / "converters/minecraft"
    tmpl_root = conv_root / "template"
    pack_dir = repo_root / "packs/minecraft/gtnh-2.9.2"

    print("[1/7] Loading template game.json, overrides.json, waivers.json...")
    game_tmpl = json.loads((tmpl_root / "game.json").read_text(encoding="utf-8"))
    overrides = json.loads((tmpl_root / "overrides.json").read_text(encoding="utf-8"))
    waivers = json.loads((tmpl_root / "waivers.json").read_text(encoding="utf-8"))

    print("[2/7] Streaming NESQL database (nesql-db.script)...")
    nesql = load_nesql(raw_root / "nesql-repository/nesql-db.script")
    print(f"      Loaded {len(nesql.items)} items, {len(nesql.fluids)} fluids, {len(nesql.recipes)} recipes, {len(nesql.aspects)} aspects, {len(nesql.mob_infos)} mobs.")

    print("[3/7] Initializing ResourceRegistry and pinning template extra_port resources...")
    registry = ResourceRegistry(nesql)
    pinned_ids: set[str] = set()
    for syn in overrides.get("synthetic_resources", []):
        rid = registry.register_synthetic(syn)
        pinned_ids.add(rid)
    for fid in sorted(PINNED_FLUID_IDS):
        rid = registry.get_or_register_fluid(fid)
        if rid:
            pinned_ids.add(rid)
    for iid in sorted(PINNED_ITEM_IDS):
        rid = registry.get_or_register_item(iid)
        if rid:
            pinned_ids.add(rid)

    # Verify every extra_port resource referenced in template/game.json exists
    missing_extra: list[str] = []
    for pname, pdef in game_tmpl.get("profiles", {}).items():
        for xp in pdef.get("extra_ports", []):
            xres = xp.get("resource")
            if xres:
                pinned_ids.add(xres)
                if xres not in registry.resources:
                    missing_extra.append(f"{pname}:{xp.get('id')}->{xres}")
    if missing_extra:
        print(f"ERROR: Missing template extra_port resources: {missing_extra}", file=sys.stderr)
        return 1

    print("[4/7] Converting NESQL recipes + extracting CropsNH, Drills, EEC & Magic...")
    tc_centrifuge_recipes, aspect_to_essentia_id, aspect_item_to_essentia, aspect_item_to_vis, tc_stats = (
        extract_thaumcraft_aspects_and_smelting(nesql, registry)
    )
    nesql_recipes, nesql_stats = convert_nesql_recipes(
        nesql,
        registry,
        aspect_item_to_essentia=aspect_item_to_essentia,
        aspect_item_to_vis=aspect_item_to_vis,
    )
    turbine_recipes = _add_steam_turbine_recipes(registry)
    steam_boiler_recipes, steam_boiler_stats = extract_steam_boiler_recipes(nesql, registry)
    crops_recipes, crops_stats = extract_cropsnh_recipes(raw_root / "mod-src/CropsNH-2.0.142", nesql, registry)
    eig_recipes = extract_eig_recipes(nesql, registry)
    ore_drill_recipes = extract_ore_drilling_recipes(raw_root / "mod-src/GT5-Unofficial-5.09.54.277", nesql, registry)
    fluid_drill_recipes = extract_fluid_drilling_recipes(raw_root / "mod-src/GT5-Unofficial-5.09.54.277", nesql, registry)
    space_pump_recipes = extract_space_pumping_recipes(raw_root / "mod-src/GT5-Unofficial-5.09.54.277", nesql, registry)
    thtr_recipes = extract_thtr_recipes(nesql, registry)
    eec_recipes = extract_eec_recipes(
        nesql,
        registry,
        mobsinfo_dir=raw_root / "config/mobsinfo",
        eec_dump_path=raw_root / "eec_mob_drops.json",
    )
    bee_recipes = extract_bee_recipes(
        nesql,
        registry,
        bees_dump_path=raw_root / "bees_dump.json",
    )
    magic_recipes, magic_stats = extract_magic_mod_recipes(raw_root / "mod-src", nesql, registry)

    all_non_smelt = (
        nesql_recipes
        + turbine_recipes
        + steam_boiler_recipes
        + crops_recipes
        + eig_recipes
        + ore_drill_recipes
        + fluid_drill_recipes
        + space_pump_recipes
        + thtr_recipes
        + eec_recipes
        + bee_recipes
        + tc_centrifuge_recipes
        + magic_recipes
    )
    print("[5/7] Applying D3 combinatorial bloat & D4 cosmetic reachability filters...")
    filtered_recipes, filter_stats = apply_bloat_and_cosmetic_filters(all_non_smelt, registry.resources, pinned_ids)

    # Emit Essentia Smelting for ALL clean non-NBT ASPECT_ENTRY items reachable in the pack
    reachable_rids = set(pinned_ids)
    for r in filtered_recipes:
        for p in r.get("in", []):
            reachable_rids.add(p["resource"])
        for p in r.get("out", []):
            reachable_rids.add(p["resource"])
        for s in r.get("setup", []):
            reachable_rids.add(s)
    essentia_smelt_recipes = extract_essentia_smelting_recipes(
        nesql, registry, aspect_to_essentia_id, reachable_rids
    )
    tc_stats["essentia_smelting"] = len(essentia_smelt_recipes)
    filtered_recipes.extend(essentia_smelt_recipes)
    print(f"      Pre-filter recipes: {len(all_non_smelt) + len(essentia_smelt_recipes)} (NESQL={len(nesql_recipes)}, CropsNH={len(crops_recipes)}, EIG={len(eig_recipes)}, OreDrill={len(ore_drill_recipes)}, FluidDrill={len(fluid_drill_recipes)}, SpacePump={len(space_pump_recipes)}, THTR={len(thtr_recipes)}, EEC={len(eec_recipes)}, Bees={len(bee_recipes)}, TC={len(tc_centrifuge_recipes) + len(essentia_smelt_recipes)}, Magic={len(magic_recipes)})")

    # Deduplicate recipe IDs deterministically if any collision occurs across subsystems
    seen_rec_ids: set[str] = set()
    rec_collisions = 0
    for r in filtered_recipes:
        base_id = r["id"]
        if base_id in seen_rec_ids:
            idx = 2
            while f"{base_id}-{idx}" in seen_rec_ids:
                idx += 1
            r["id"] = f"{base_id}-{idx}"
            rec_collisions += 1
        seen_rec_ids.add(r["id"])

    # Sort recipes deterministically by ID
    filtered_recipes.sort(key=lambda r: r["id"])

    print("[6/7] Pruning unreferenced resources (V-W-2) and building sharded output...")
    referenced_res: set[str] = set(pinned_ids)
    used_choice_tags: set[str] = set()
    for r in filtered_recipes:
        for p in r.get("in", []):
            referenced_res.add(p["resource"])
            ot = (p.get("attrs") or {}).get("oredict_tag")
            if ot:
                used_choice_tags.add(ot)
        for p in r.get("out", []):
            referenced_res.add(p["resource"])
        for s in r.get("setup", []):
            referenced_res.add(s)

    # Include members of actually-used OreDict choice tags and attach tags to resources
    for tag in sorted(used_choice_tags):
        for rid in sorted(registry.choice_tags.get(tag, set())):
            referenced_res.add(rid)
            res_obj = registry.resources.get(rid)
            if res_obj is not None:
                tlist = res_obj.setdefault("tags", [])
                if "oredict_choice" not in tlist:
                    tlist.append("oredict_choice")
                if tag not in tlist:
                    tlist.append(tag)

    # Strip internal _* fields from emitted resources
    emitted_resources: list[dict[str, Any]] = []
    for rid in sorted(referenced_res):
        raw_res = registry.resources.get(rid)
        if raw_res is None:
            continue
        clean_res: dict[str, Any] = {
            "id": raw_res["id"],
            "name": raw_res["name"],
            "kind": raw_res["kind"],
        }
        tags = sorted(set(raw_res.get("tags", [])))
        if tags:
            clean_res["tags"] = tags
        emitted_resources.append(clean_res)

    # Machines (keep all defined machines that are referenced, or all 190+ defined machines)
    all_machines = build_machines()
    used_machine_ids = {m for r in filtered_recipes for m in r["machines"]}
    emitted_machines = [m for m in all_machines if m["id"] in used_machine_ids]
    unused_machines = [m["id"] for m in all_machines if m["id"] not in used_machine_ids]

    # Shard resources by kind/group
    res_shards: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for res in emitted_resources:
        kind = res["kind"]
        if kind != "item":
            shard = kind
        else:
            # Shard items by top-level mod tag prefix for balanced file sizes
            mod_tag = next((t[4:] for t in res.get("tags", []) if t.startswith("mod_")), "other")
            if mod_tag in ("gregtech", "bartworks", "miscutils", "goodgenerator", "tectech", "gtnhlanth"):
                shard = "items-gregtech"
            elif mod_tag in ("minecraft", "ic2", "railcraft", "forestry", "cropsnh"):
                shard = "items-core"
            elif mod_tag in ("thaumcraft", "botania", "awwayoftime", "bloodarsenal", "witchery", "forbiddenmagic"):
                shard = "items-magic"
            else:
                shard = "items-mods"
        res_shards[shard].append(res)

    # Shard recipes by category (V-REF-2: emit 'machines' only, never both 'category' and 'machines')
    rec_shards: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in filtered_recipes:
        cat = r["category"]
        out_r: dict[str, Any] = {
            "id": r["id"],
            "name": r["name"],
            "machines": r["machines"],
            "time": _clean_num(r["time"]),
            "in": [_compact_port(p) for p in r.get("in", [])],
            "out": [_compact_port(p) for p in r.get("out", [])],
        }
        if r.get("setup"):
            out_r["setup"] = [[s, 1] for s in r["setup"]]
        if r.get("attrs"):
            out_r["attrs"] = {k: _clean_num(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v for k, v in sorted(r["attrs"].items())}
        rec_shards[cat].append(out_r)

    print(f"[7/7] Writing sharded GameData v4 package to {pack_dir.relative_to(repo_root)}...")
    _clean_output_dir(pack_dir)

    include_list: list[str] = ["waivers.json", "machines.json"]
    _dump_json(pack_dir / "waivers.json", waivers)
    _dump_json(pack_dir / "machines.json", {"machines": emitted_machines})

    for shard_name in sorted(res_shards):
        rel = f"resources/{shard_name}.json"
        include_list.append(rel)
        _dump_compact_json(pack_dir / rel, {"resources": res_shards[shard_name]})

    for shard_name in sorted(rec_shards):
        rel = f"recipes/{shard_name}.json"
        include_list.append(rel)
        _dump_compact_json(pack_dir / rel, {"recipes": rec_shards[shard_name]})

    # Emit root game.json with include list (no inline machines/resources/recipes)
    game_out = dict(game_tmpl)
    game_out["include"] = include_list
    _dump_json(pack_dir / "game.json", game_out)

    # Write deterministic report.json (no timestamps or absolute host paths)
    report = {
        "package": "packs/minecraft/gtnh-2.9.2",
        "game_id": "gtnh",
        "data_version": "2.9.2",
        "counts": {
            "raw_nesql_items": len(nesql.items),
            "raw_nesql_fluids": len(nesql.fluids),
            "raw_nesql_recipes": len(nesql.recipes),
            "emitted_resources": len(emitted_resources),
            "emitted_machines": len(emitted_machines),
            "emitted_recipes": len(filtered_recipes),
            "resource_shards": len(res_shards),
            "recipe_shards": len(rec_shards),
            "oredict_choice_tags": len(used_choice_tags),
        },
        "subsystems": {
            "nesql_recipes_pre_filter": len(nesql_recipes),
            "steam_turbine_recipes": len(turbine_recipes),
            "steam_boilers": steam_boiler_stats,
            "cropsnh": crops_stats,
            "eig_recipes": len(eig_recipes),
            "ore_drill_recipes": len(ore_drill_recipes),
            "fluid_drill_recipes": len(fluid_drill_recipes),
            "space_pump_recipes": len(space_pump_recipes),
            "thtr_recipes": len(thtr_recipes),
            "eec_recipes": len(eec_recipes),
            "bee_recipes": len(bee_recipes),
            "thaumcraft": tc_stats,
            "magic_mods": magic_stats,
        },
        "filters": filter_stats,
        "nesql_reconciliation": nesql_stats,
        "unused_defined_machines": unused_machines,
        "id_collisions": {
            "resource_collisions": len(registry.collisions),
            "recipe_collisions": rec_collisions,
            "sample_resource_collisions": registry.collisions[:20],
        },
    }
    _dump_json(conv_root / "report.json", report)
    print(f"Done! Emitted {len(emitted_resources)} resources, {len(emitted_machines)} machines, {len(filtered_recipes)} recipes across {len(include_list)} shards.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
