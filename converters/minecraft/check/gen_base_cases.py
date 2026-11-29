#!/usr/bin/env python3
"""Layer B (Base-Tier Oracle) eval case generator for GTNH 2.9.2 pack.

Samples up to 30 recipes per recipe map (deterministic seed=20260292, always including
min/max EU/t and min/max duration extremes) and emits gamedata_tool --cases JSON files
to check_out/cases_base/<map>.json at the exact setting where GT applies NO overclock
and NO parallels. Expected values come straight from NESQL:
  - craft_time_s = raw_ticks / 20
  - metric_coeffs.power = raw_eut (for electric profiles)
  - ports: raw_amount (or raw_amount * chance for output ports)

No-OC / No-Parallel Settings per Profile (from converters/minecraft/research/*.md):
  - gt_singleblock:       voltage_tier = max(1, recipe_tier); only when machine.min_tier <= t <= machine.max_tier.
                          (ULV=0 runs on LV=1 with oc=0 because GT floors recipe EU/t at 32 for OC step count.)
  - gt_multiblock:        hatch_amps="2a_single" (1A eff), multi_voltage_tier=max(1, recipe_tier),
                          parallel_limit=1, batch_mode=false; only on machines with speed_mult=1, eu_mult=1.
  - gt_coil_multi:        Same as gt_multiblock + heating_coil = lowest coil meeting coil_heat with <900K
                          surplus (for EBF mode) or "kanthal" (tier=1 -> dur_mod=1.0 for Pyrolyse).
                          Cracker/Volcanus always apply EU/dur modifiers -> needs Layer C/D.
  - gt_chem_plant:        hatch_amps="2a_single", multi_voltage_tier=max(1, recipe_tier), parallel_limit=1,
                          batch_mode=false, heating_coil="kanthal" (dur_mod=1.0),
                          chemplant_solid_casing=min_casing_tier, chemplant_pipe_casing="bronze".
  - gt_precise_assembler: For is_precise recipes: hatch_amps="2a_single", multi_voltage_tier=max(1, recipe_tier),
                          parallel_limit=1, batch_mode=false, precise_casing_tier=min_casing_tier.
  - gt_coal:              hatch_amps="2a_single", multi_voltage_tier=max(1, recipe_tier), parallel_limit=1,
                          batch_mode=false, coal_casing_tier=min_casing_tier (dur_mod=2^0=1.0).
  - gt_defc:              hatch_amps="2a_single", multi_voltage_tier=max(1, recipe_tier), parallel_limit=1,
                          batch_mode=false, defc_casing_tier=min_casing_tier (0 heat OCs).
  - gt_pcb_factory:       hatch_amps="2a_single", multi_voltage_tier=max(1, recipe_tier), parallel_limit=1,
                          batch_mode=false, pcb_tier=min_pcb_tier, nanite_count=1, pcb_cooling="none",
                          biochamber=false, trace_size=100 (r=1.0).
  - gt_nanoforge:         hatch_amps="2a_single", multi_voltage_tier=max(1, recipe_tier), parallel_limit=1,
                          batch_mode=false, nanoforge_tier=min_nanoforge_tier, magmatter_parallels=1.
  - gt_dtpf:              hatch_amps="2a_single", multi_voltage_tier=max(1, recipe_tier), parallel_limit=1,
                          batch_mode=false, heating_coil=lowest >= coil_heat, dtpf_discount_pct=0,
                          dtpf_convergence=false.
  - gt_qft:               hatch_amps="2a_single", multi_voltage_tier=max(1, recipe_tier), parallel_limit=1,
                          batch_mode=false, qft_tier=min_qft_tier, qft_catalysts=1, qft_focus_slot="none",
                          qft_fermium_boost=false.
  - gt_fusion:            fusion_mk = lowest mk meeting startup & voltage with mk == recipe_mk (no OC).
  - gt_primitive:         params={} (no OC, no power).
  - vanilla_station:      params={} (no OC, no power).
  - magic_misc:           params={} (no OC, no power).

Skipped Profiles (needs Layer C/D):
  gt_steam, gt_bacterial_vat, gt_aal, gt_compact_fusion, gt_exothermic_hearth,
  gt_space_assembler, gt_space_miner, gt_space_pump, gt_research_station, gt_waterline,
  gt_godforge, gt_eoh, gt_singleblock_gen, gt_engine_multi, gt_turbine, gt_large_boiler,
  gt_thermal_boiler, gt_ehe, gt_lnr, gt_lftr, gt_thtr, gt_htgr, gt_ic2_nuke,
  cropsnh_crop_manager, cropsnh_industrial_farm, gt_eig, gt_tgs, tc_essentia_smeltery,
  magic_blood_altar, magic_botania, gt_ore_drill, gt_fluid_drill, gt_inf_fluid_drill,
  gt_void_miner, gt_eec
"""
from __future__ import annotations

import json
import random
import shutil
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
MC_DIR = REPO_ROOT / "converters" / "minecraft"
sys.path.insert(0, str(MC_DIR))

from check.check_data import _build_nesql_index, _load_emitted_recipes, _merge_raw_ports  # noqa: E402
from convert.ids import ResourceRegistry  # noqa: E402
from convert.nesql import load_nesql  # noqa: E402

PACK_DIR = REPO_ROOT / "packs" / "minecraft" / "gtnh-2.9.2"
NESQL_SCRIPT = REPO_ROOT / "raw" / "minecraft" / "GTNH-2.9.2" / "nesql-repository" / "nesql-db.script"
OUT_DIR = REPO_ROOT / "check_out"
CASES_DIR = OUT_DIR / "cases_base"

SEED = 20260292
MAX_PER_MAP = 30

NEEDS_LAYER_CD_PROFILES = sorted(
    {
        "gt_steam",
        "gt_bacterial_vat",
        "gt_aal",
        "gt_compact_fusion",
        "gt_exothermic_hearth",
        "gt_space_assembler",
        "gt_space_miner",
        "gt_space_pump",
        "gt_research_station",
        "gt_waterline",
        "gt_godforge",
        "gt_eoh",
        "gt_singleblock_gen",
        "gt_engine_multi",
        "gt_turbine",
        "gt_large_boiler",
        "gt_thermal_boiler",
        "gt_ehe",
        "gt_lnr",
        "gt_lftr",
        "gt_thtr",
        "gt_htgr",
        "gt_ic2_nuke",
        "cropsnh_crop_manager",
        "cropsnh_industrial_farm",
        "gt_eig",
        "gt_tgs",
        "tc_essentia_smeltery",
        "magic_blood_altar",
        "magic_botania",
        "gt_ore_drill",
        "gt_fluid_drill",
        "gt_inf_fluid_drill",
        "gt_void_miner",
        "gt_eec",
    }
)


def _load_pack_meta() -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    game = json.loads((PACK_DIR / "game.json").read_text(encoding="utf-8"))
    machines_raw = json.loads((PACK_DIR / "machines.json").read_text(encoding="utf-8"))
    mlist = machines_raw["machines"] if isinstance(machines_raw, dict) else machines_raw
    machines = {m["id"]: m for m in mlist}
    return game, machines


def _tier_index_for_eut(eut: int, tiers: list[dict[str, Any]]) -> int:
    for opt in tiers:
        if eut <= opt["attrs"]["v"]:
            return int(opt["attrs"]["t"])
    return int(tiers[-1]["attrs"]["t"])


def _build_base_params(
    profile: str,
    machine: dict[str, Any],
    rec: dict[str, Any],
    raw_eut: int,
    osets: dict[str, Any],
) -> tuple[dict[str, Any] | None, bool]:
    """Return (params_dict, check_power) for a no-OC/no-parallel run, or (None, False) if unreachable."""
    if profile in NEEDS_LAYER_CD_PROFILES:
        return None, False

    m_attrs = machine.get("attrs") or {}
    r_attrs = rec.get("attrs") or {}
    tiers = osets["gt_tiers"]["options"]
    tier_by_t = {int(o["attrs"]["t"]): o["key"] for o in tiers}
    min_mt = int(m_attrs.get("min_tier", 0))
    max_mt = int(m_attrs.get("max_tier", 14))

    if profile in ("gt_primitive", "vanilla_station", "magic_misc"):
        return {}, False

    r_tier = max(int(r_attrs.get("min_tier", 0)), _tier_index_for_eut(raw_eut, tiers) if raw_eut > 0 else 0)
    # GT floors recipe tier at LV (1) for OC step calculation
    base_t = max(1, r_tier)

    if profile == "gt_singleblock":
        if base_t < min_mt or base_t > max_mt:
            return None, False
        if int(r_attrs.get("recipe_amperage", 1)) > 1:
            return None, False
        return {"voltage_tier": tier_by_t[base_t]}, True

    if profile == "gt_multiblock":
        if base_t < min_mt or base_t > max_mt:
            return None, False
        if m_attrs.get("dur_mod", 1) != 1 or m_attrs.get("eu_mod", 1) != 1:
            return None, False
        if m_attrs.get("has_maceration_stack_tier"):
            return None, False
        return {
            "hatch_amps": "2a_single",
            "multi_voltage_tier": tier_by_t[base_t],
            "parallel_limit": 1,
            "batch_mode": False,
        }, True

    if profile == "gt_coil_multi":
        if base_t < min_mt or base_t > max_mt:
            return None, False
        coil_mode = m_attrs.get("coil_mode", "ebf")
        if coil_mode in ("cracker", "volcanus", "multi_smelter"):
            return None, False
        if m_attrs.get("dur_mod", 1) != 1 or m_attrs.get("eu_mod", 1) != 1:
            return None, False
        coils = osets["heating_coils"]["options"]
        if coil_mode == "pyrolyse":
            coil_key = "kanthal"  # tier 1 -> dur_mod = 2 / (1 + 1) = 1.0
        else:
            req_heat = int(r_attrs.get("coil_heat", 0))
            v_bonus = 100 * max(0, base_t - 2)
            chosen = None
            for c in coils:
                eff_h = int(c["attrs"]["heat"]) + v_bonus
                if eff_h >= req_heat:
                    if eff_h - req_heat < 900:
                        chosen = c["key"]
                    break
            if chosen is None:
                return None, False
            coil_key = chosen
        return {
            "hatch_amps": "2a_single",
            "multi_voltage_tier": tier_by_t[base_t],
            "parallel_limit": 1,
            "batch_mode": False,
            "heating_coil": coil_key,
        }, True

    if profile == "gt_chem_plant":
        if base_t < min_mt or base_t > max_mt:
            return None, False
        solid_opts = osets["chemplant_solid_casings"]["options"]
        req_c = int(r_attrs.get("min_casing_tier", 0))
        solid_key = next((o["key"] for o in solid_opts if int(o["attrs"]["t"]) == req_c), None)
        if solid_key is None:
            return None, False
        return {
            "hatch_amps": "2a_single",
            "multi_voltage_tier": tier_by_t[base_t],
            "parallel_limit": 1,
            "batch_mode": False,
            "heating_coil": "kanthal",
            "chemplant_solid_casing": solid_key,
            "chemplant_pipe_casing": "bronze",
        }, True

    if profile == "gt_precise_assembler":
        if not r_attrs.get("is_precise") or base_t < min_mt or base_t > max_mt:
            return None, False
        p_opts = osets["precise_casing_tiers"]["options"]
        req_c = max(1, int(r_attrs.get("min_casing_tier", 1)))
        p_key = next((o["key"] for o in p_opts if int(o["attrs"]["t"]) == req_c), None)
        if p_key is None:
            return None, False
        return {
            "hatch_amps": "2a_single",
            "multi_voltage_tier": tier_by_t[base_t],
            "parallel_limit": 1,
            "batch_mode": False,
            "precise_casing_tier": p_key,
        }, True

    if profile == "gt_coal":
        if base_t < min_mt or base_t > max_mt:
            return None, False
        c_opts = osets["coal_casing_tiers"]["options"]
        req_c = max(1, int(r_attrs.get("min_casing_tier", 1)))
        c_key = next((o["key"] for o in c_opts if int(o["attrs"]["t"]) == req_c), None)
        if c_key is None:
            return None, False
        return {
            "hatch_amps": "2a_single",
            "multi_voltage_tier": tier_by_t[base_t],
            "parallel_limit": 1,
            "batch_mode": False,
            "coal_casing_tier": c_key,
        }, True

    if profile == "gt_defc":
        if base_t < min_mt or base_t > max_mt:
            return None, False
        d_opts = osets["defc_casing_tiers"]["options"]
        req_c = max(1, int(r_attrs.get("min_casing_tier", 1)))
        d_key = next((o["key"] for o in d_opts if int(o["attrs"]["t"]) == req_c), None)
        if d_key is None:
            return None, False
        return {
            "hatch_amps": "2a_single",
            "multi_voltage_tier": tier_by_t[base_t],
            "parallel_limit": 1,
            "batch_mode": False,
            "defc_casing_tier": d_key,
        }, True

    if profile == "gt_pcb_factory":
        if base_t < min_mt or base_t > max_mt:
            return None, False
        req_t = max(1, int(r_attrs.get("min_pcb_tier", 1)))
        return {
            "hatch_amps": "2a_single",
            "multi_voltage_tier": tier_by_t[base_t],
            "parallel_limit": 1,
            "batch_mode": False,
            "pcb_tier": f"t{req_t}",
            "nanite_count": 1,
            "pcb_cooling": "none",
            "biochamber": False,
            "trace_size": 100,
        }, True

    if profile == "gt_nanoforge":
        if base_t < min_mt or base_t > max_mt:
            return None, False
        req_t = max(1, int(r_attrs.get("min_nanoforge_tier", 1)))
        return {
            "hatch_amps": "2a_single",
            "multi_voltage_tier": tier_by_t[base_t],
            "parallel_limit": 1,
            "batch_mode": False,
            "nanoforge_tier": f"t{req_t}",
            "magmatter_parallels": 1,
        }, True

    if profile == "gt_dtpf":
        if base_t < min_mt or base_t > max_mt:
            return None, False
        coils = osets["heating_coils"]["options"]
        req_heat = int(r_attrs.get("coil_heat", 0))
        coil_key = next((c["key"] for c in coils if int(c["attrs"]["heat"]) >= req_heat), None)
        if coil_key is None:
            return None, False
        return {
            "hatch_amps": "2a_single",
            "multi_voltage_tier": tier_by_t[base_t],
            "parallel_limit": 1,
            "batch_mode": False,
            "heating_coil": coil_key,
            "dtpf_discount_pct": 0,
            "dtpf_convergence": False,
        }, True

    if profile == "gt_qft":
        if base_t < min_mt or base_t > max_mt:
            return None, False
        req_t = max(1, int(r_attrs.get("min_qft_tier", 1)))
        return {
            "hatch_amps": "2a_single",
            "multi_voltage_tier": tier_by_t[base_t],
            "parallel_limit": 1,
            "batch_mode": False,
            "qft_tier": f"t{req_t}",
            "qft_catalysts": 1,
            "qft_focus_slot": "none",
            "qft_fermium_boost": False,
        }, True

    if profile == "gt_fusion":
        f_opts = osets["fusion_mks"]["options"]
        startup = int(r_attrs.get("fusion_startup", 0))
        chosen = None
        for o in f_opts:
            if int(o["attrs"]["startup_cap"]) >= startup and int(o["attrs"]["v"]) >= raw_eut:
                chosen = o["key"]
                break
        if chosen is None:
            return None, False
        return {"fusion_mk": chosen}, True

    return None, False


def _sample_recipes(candidates: list[tuple[str, dict[str, Any], dict[str, Any]]], rng: random.Random) -> list[tuple[str, dict[str, Any], dict[str, Any]]]:
    """Deterministic sample up to MAX_PER_MAP including min/max EU/t and duration extremes."""
    if len(candidates) <= MAX_PER_MAP:
        return candidates
    picked_ids: set[str] = set()
    picked: list[tuple[str, dict[str, Any], dict[str, Any]]] = []

    def add(item: tuple[str, dict[str, Any], dict[str, Any]]) -> None:
        if item[0] not in picked_ids:
            picked_ids.add(item[0])
            picked.append(item)

    add(min(candidates, key=lambda x: (x[2]["raw_eut"], x[0])))
    add(max(candidates, key=lambda x: (x[2]["raw_eut"], x[0])))
    add(min(candidates, key=lambda x: (x[2]["raw_dur"] or 0, x[0])))
    add(max(candidates, key=lambda x: (x[2]["raw_dur"] or 0, x[0])))

    rest = [c for c in candidates if c[0] not in picked_ids]
    rng.shuffle(rest)
    for item in rest[: MAX_PER_MAP - len(picked)]:
        add(item)
    return picked


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if CASES_DIR.exists():
        shutil.rmtree(CASES_DIR)
    CASES_DIR.mkdir(parents=True, exist_ok=True)

    game, machines = _load_pack_meta()
    osets = game["option_sets"]
    emitted = _load_emitted_recipes(PACK_DIR)
    nesql = load_nesql(NESQL_SCRIPT)
    registry = ResourceRegistry(nesql)
    nesql_index = _build_nesql_index(nesql, registry)

    # Group NESQL-matched recipes by canon_map
    by_map: dict[str, list[tuple[str, dict[str, Any], dict[str, Any]]]] = defaultdict(list)
    for rec_id, (_shard, rec) in sorted(emitted.items()):
        rows = nesql_index.get(rec_id)
        if not rows:
            continue
        primary = rows[0]
        by_map[primary["canon_map"]].append((rec_id, rec, primary))

    rng = random.Random(SEED)
    total_cases = 0
    files_written = 0
    skipped_maps: dict[str, str] = {}

    for map_name, items in sorted(by_map.items()):
        sampled = _sample_recipes(items, rng)
        map_cases: list[dict[str, Any]] = []

        for rec_id, rec, primary in sampled:
            raw_eut = int(primary["raw_eut"])
            raw_dur = primary["raw_dur"]
            if primary["has_gtr"] and (raw_dur is None or raw_dur <= 0):
                continue
            ticks = int(raw_dur) if (primary["has_gtr"] and raw_dur and raw_dur > 0) else int(rec.get("time", 20))

            # Pick first machine on this recipe that can reach a no-OC/no-parallel state
            chosen_mid = None
            chosen_params = None
            check_power = False
            chosen_profile = None
            for mid in rec.get("machines", []):
                m = machines.get(mid)
                if not m:
                    continue
                prof = m["profile"]
                params, cp = _build_base_params(prof, m, rec, raw_eut, osets)
                if params is not None:
                    chosen_mid = mid
                    chosen_params = params
                    check_power = cp
                    chosen_profile = prof
                    break

            if chosen_mid is None:
                continue

            raw_ins = _merge_raw_ports(primary["raw_ins"])
            raw_outs = _merge_raw_ports(primary["raw_outs"])

            ports_expect: dict[str, Any] = {}
            for idx, (_res, amt, _ch) in enumerate(raw_ins):
                ports_expect[f"in:{idx}"] = round(amt, 6)

            # Determine active tier for macerator slot gating
            active_t = None
            if chosen_profile == "gt_singleblock" and "voltage_tier" in chosen_params:
                active_t = next(
                    (int(o["attrs"]["t"]) for o in osets["gt_tiers"]["options"] if o["key"] == chosen_params["voltage_tier"]),
                    None,
                )

            em_outs = rec.get("out", [])
            qft_chance = (10000 // max(1, len(raw_outs))) / 10000.0 if chosen_profile == "gt_qft" else None
            for idx, (_res, amt, ch) in enumerate(raw_outs):
                # Skip macerator outputs gated above the base tier
                if map_name == "gt.recipe.macerator" and active_t is not None and idx < len(em_outs):
                    ep = em_outs[idx]
                    req_slot_t = (ep.get("attrs") or {}).get("min_tier", 0) if isinstance(ep, dict) else 0
                    if active_t < req_slot_t:
                        continue
                eff_ch = qft_chance if qft_chance is not None else ch
                ports_expect[f"out:{idx}"] = round(amt * eff_ch, 6)

            eff_ticks = ticks
            if chosen_profile == "gt_nanoforge" and chosen_params.get("nanoforge_tier") == "t4":
                # MTENanoForge.java:L529 applies 0.9999^maxParallel even at maxParallel=1 for T4
                eff_ticks = max(1, int(ticks * 0.9999))

            expect: dict[str, Any] = {
                "status": "OK",
                "craft_time_s": round(eff_ticks / 20.0, 6),
                "ports": ports_expect,
            }
            if check_power and raw_eut > 0:
                expect["metric_coeffs"] = {"power": raw_eut}

            map_cases.append(
                {
                    "name": f"{map_name}::{chosen_profile}::{rec_id}",
                    "recipe": rec_id,
                    "machine": chosen_mid,
                    "params": chosen_params,
                    "tol": 1e-4,
                    "expect": expect,
                }
            )

        if map_cases:
            safe_name = map_name.replace("~", "_").replace(".", "_")
            (CASES_DIR / f"{safe_name}.json").write_text(json.dumps(map_cases, indent=2) + "\n", encoding="utf-8")
            total_cases += len(map_cases)
            files_written += 1
        else:
            # Record first machine's profile as reason
            first_m = items[0][1].get("machines", [None])[0]
            prof = machines[first_m]["profile"] if (first_m and first_m in machines) else "unknown"
            skipped_maps[map_name] = f"needs Layer C/D ({prof})"

    meta = {
        "total_cases": total_cases,
        "files_written": files_written,
        "skipped_profiles_needs_layer_cd": NEEDS_LAYER_CD_PROFILES,
        "skipped_maps": skipped_maps,
    }
    (OUT_DIR / "cases_base_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(f"Layer B generated: {total_cases} cases across {files_written} map files ({len(skipped_maps)} maps skipped -> needs Layer C/D)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
