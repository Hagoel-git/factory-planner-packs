#!/usr/bin/env python3
"""Layer A (Data Round-Trip) accuracy checker for GTNH 2.9.2 pack.

For every emitted recipe in packs/minecraft/gtnh-2.9.2/recipes/*.json, locates its
NESQL source row(s) in raw/minecraft/GTNH-2.9.2/nesql-repository/nesql-db.script
and compares item/fluid IDs, amounts, chances, duration (ticks), EU/t, and port order.

Outputs:
  - check_out/data_report.json
  - check_out/data_report.md
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
MC_DIR = REPO_ROOT / "converters" / "minecraft"
sys.path.insert(0, str(MC_DIR))

from convert.convert import (  # noqa: E402
    DTPF_CATALYST_TIER,
    FUEL_MAP_KINDS,
    _clean_num,
    _map_to_category,
    _recipe_signature,
    _tier_from_voltage,
)
from convert.filters import merge_duplicate_ports  # noqa: E402
from convert.ids import ResourceRegistry, short_hash  # noqa: E402
from convert.machines import EXCLUDED_RECIPE_MAPS, PAIRED_MAP_CANONICAL, RECIPE_MAP_TO_MACHINES  # noqa: E402
from convert.nesql import load_nesql  # noqa: E402

PACK_DIR = REPO_ROOT / "packs" / "minecraft" / "gtnh-2.9.2"
NESQL_SCRIPT = REPO_ROOT / "raw" / "minecraft" / "GTNH-2.9.2" / "nesql-repository" / "nesql-db.script"
OUT_DIR = REPO_ROOT / "check_out"


def _parse_emitted_port(p: Any) -> tuple[str, float, float]:
    """Return (resource_id, amount, chance) from compact list or dict port."""
    if isinstance(p, list):
        res = p[0]
        amt = float(p[1])
        ch = float(p[2]) if len(p) >= 3 else 1.0
        return res, amt, ch
    res = p.get("res") or p.get("resource")
    amt = float(p.get("amount", 0))
    ch = float(p.get("chance", 1.0))
    return res, amt, ch


def _merge_raw_ports(ports: list[tuple[Any, ...]]) -> list[tuple[str, float, float]]:
    """Merge identical (res, chance[, tag]) preserving first-seen order (mirrors V-W-3)."""
    merged: list[list[Any]] = []
    idx_map: dict[tuple[str, float, Any], int] = {}
    for p in ports:
        res, amt, ch = p[0], p[1], p[2]
        tag = p[3] if len(p) >= 4 else None
        key = (res, round(ch, 6), tag)
        if key in idx_map:
            merged[idx_map[key]][1] += amt
        else:
            idx_map[key] = len(merged)
            merged.append([res, amt, ch])
    return [(r, a, c) for r, a, c in merged]


def _load_emitted_recipes(pack_dir: Path) -> dict[str, tuple[str, dict[str, Any]]]:
    emitted: dict[str, tuple[str, dict[str, Any]]] = {}
    for path in sorted((pack_dir / "recipes").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        recs = data["recipes"] if isinstance(data, dict) else data
        shard = path.stem
        for r in recs:
            emitted[r["id"]] = (shard, r)
    return emitted


def _build_nesql_index(nesql: Any, registry: ResourceRegistry) -> dict[str, list[dict[str, Any]]]:
    """Map emitted recipe_id -> list of raw NESQL row records."""
    by_rec_id: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for rid, rt_id in sorted(nesql.recipes.items()):
        parts = rt_id.split("~")
        raw_map = parts[2] if (len(parts) >= 3 and parts[1] == "gregtech") else rt_id
        if raw_map in EXCLUDED_RECIPE_MAPS:
            continue
        canon_map = PAIRED_MAP_CANONICAL.get(raw_map, raw_map)
        if not RECIPE_MAP_TO_MACHINES.get(canon_map):
            continue

        # Raw inputs in NESQL slot order
        raw_ins: list[tuple[Any, ...]] = []
        ins: list[dict[str, Any]] = []
        setup: list[str] = []
        first_raw_item_iid: str | None = None

        for _slot_k, ig_id in sorted(nesql.recipe_item_groups.get(rid, [])):
            iid, sz, choice_tag = registry.resolve_item_group(ig_id)
            if not iid:
                continue
            res_id = registry.get_or_register_item(iid)
            if not res_id:
                continue
            if sz <= 0:
                if res_id not in setup:
                    setup.append(res_id)
            else:
                if first_raw_item_iid is None:
                    first_raw_item_iid = iid
                raw_ins.append((res_id, float(sz), 1.0, choice_tag))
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
                raw_ins.append((res_id, float(amt), 1.0))
                ins.append({"resource": res_id, "amount": amt})

        for sp_iid in nesql.gt_special_items.get(rid, []):
            srid = registry.get_or_register_item(sp_iid)
            if srid and srid not in setup:
                setup.append(srid)

        # Raw outputs in NESQL slot order
        raw_outs: list[tuple[str, float, float]] = []
        outs: list[dict[str, Any]] = []
        for _slot_k, iid, sz, prob in sorted(nesql.recipe_item_outputs.get(rid, [])):
            if sz <= 0 or prob <= 0:
                continue
            res_id = registry.get_or_register_item(iid)
            if not res_id:
                continue
            ch = min(1.0, float(prob))
            raw_outs.append((res_id, float(sz), ch))
            outs.append({"resource": res_id, "amount": sz, "chance": ch})

        for _slot_k, fid, amt, prob in sorted(nesql.recipe_fluid_outputs.get(rid, [])):
            if amt <= 0 or prob <= 0:
                continue
            res_id = registry.get_or_register_fluid(fid)
            if not res_id:
                continue
            ch = min(1.0, float(prob))
            raw_outs.append((res_id, float(amt), ch))
            outs.append({"resource": res_id, "amount": amt, "chance": ch})

        gtr = nesql.gt_recipes.get(rid)
        meta = nesql.gt_metadata.get(rid, {})
        r_attrs: dict[str, Any] = {}
        raw_dur: int | None = None
        raw_eut = 0
        raw_amp = 1

        if gtr is not None:
            _gtr_id, _add_info, amp, dur, sp_val, _clean, _lowg, eut, vtier_str = gtr
            raw_dur = int(dur) if dur is not None else None
            raw_eut = int(eut) if eut is not None else 0
            raw_amp = int(amp) if amp else 1
            min_t = _tier_from_voltage(eut, vtier_str)
            if eut > 0:
                r_attrs["eut"] = int(eut)
            if min_t > 0:
                r_attrs["min_tier"] = min_t
            if "coil_heat" in meta and meta["coil_heat"] > 0:
                r_attrs["coil_heat"] = int(meta["coil_heat"])
            elif canon_map in (
                "gt.recipe.blastfurnace",
                "gt.recipe.plasmaforge",
                "gt.recipe.alloyblastsmelter",
                "gt.recipe.vacfurnace",
                "gt.recipe.fog_molten",
            ) and sp_val > 0:
                r_attrs["coil_heat"] = int(sp_val)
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

            if canon_map in FUEL_MAP_KINDS:
                fv = int(meta.get("fuel_value") or sp_val or 0)
                if fv <= 0 or not ins:
                    continue
                if first_raw_item_iid and first_raw_item_iid in nesql.fluid_containers:
                    fc_fid, fc_amt, fc_empty_iid = nesql.fluid_containers[first_raw_item_iid]
                    fluid_res_id = registry.get_or_register_fluid(fc_fid)
                    if fluid_res_id:
                        ins[0] = {"resource": fluid_res_id, "amount": max(1, int(fc_amt))}
                        raw_ins[0] = (fluid_res_id, float(max(1, int(fc_amt))), 1.0, None)
                        if fc_empty_iid:
                            empty_res_id = registry.get_or_register_item(fc_empty_iid)
                            if empty_res_id:
                                outs = [o for o in outs if o["resource"] != empty_res_id]
                                raw_outs = [o for o in raw_outs if o[0] != empty_res_id]
                if not any(o["resource"] == "eu" for o in outs):
                    outs.insert(0, {"resource": "eu", "amount": max(1, fv), "attrs": {"is_power_out": True}})
                    raw_outs.insert(0, ("eu", float(max(1, fv)), 1.0))
            if canon_map == "gt.recipe.largeboilerfakefuels":
                if not ins:
                    continue
                m_bt = re.search(r"Steel Boiler:\s*([0-9.]+)", _add_info)
                burn_s = float(m_bt.group(1)) if m_bt else max(1.0, float(sp_val or 1))
                raw_dur = max(1, int(round(burn_s * 20)))
            if canon_map == "gg.recipe.extreme_heat_exchanger" and (not ins or not outs):
                continue
            if canon_map == "gt.recipe.eyeofharmony":
                ins = [p for p in ins if p["resource"] not in ("fluid-hydrogen", "fluid-helium", "fluid-raw-star-matter")]
                raw_ins = [p for p in raw_ins if p[0] not in ("fluid-hydrogen", "fluid-helium", "fluid-raw-star-matter")]
            if canon_map == "gt.recipe.voidminer":
                for p in ins:
                    if p["resource"] not in setup:
                        setup.append(p["resource"])
                ins = []
                raw_ins = []
                raw_dur = 10

        ins_m = merge_duplicate_ports(ins)
        outs_m = merge_duplicate_ports(outs)

        # Mirror D11 6-slot resource_choice cap + re-merge after stripping excess oredict_tag
        slot_num = 1
        kept_tags: set[tuple[str, str]] = set()
        stripped_oredict = False
        for p in ins_m:
            ot = (p.get("attrs") or {}).get("oredict_tag")
            if ot and slot_num <= 6:
                p["resource_param"] = f"input_slot_{slot_num}"
                kept_tags.add((p["resource"], ot))
                slot_num += 1
            elif ot:
                p["attrs"].pop("oredict_tag", None)
                if not p["attrs"]:
                    p.pop("attrs", None)
                stripped_oredict = True
        if stripped_oredict:
            ins_m = merge_duplicate_ports(ins_m)
        raw_ins = [
            (p[0], p[1], p[2], p[3] if (len(p) >= 4 and (p[0], p[3]) in kept_tags) else None)
            for p in raw_ins
        ]

        if not outs_m and canon_map != "gt.recipe.largeboilerfakefuels":
            continue

        sig = _recipe_signature(canon_map, ins_m, outs_m, setup, r_attrs)
        cat = _map_to_category(canon_map)
        rec_id = f"{cat}-{short_hash(sig, 10)}"

        by_rec_id[rec_id].append(
            {
                "rid": rid,
                "raw_map": raw_map,
                "canon_map": canon_map,
                "has_gtr": gtr is not None,
                "raw_dur": raw_dur,
                "raw_eut": raw_eut,
                "raw_amp": raw_amp,
                "raw_ins": raw_ins,
                "raw_outs": raw_outs,
            }
        )

    return by_rec_id


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    emitted = _load_emitted_recipes(PACK_DIR)
    nesql = load_nesql(NESQL_SCRIPT)
    registry = ResourceRegistry(nesql)
    nesql_index = _build_nesql_index(nesql, registry)

    per_map: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "emitted": 0,
            "matched_nesql_rows": 0,
            "exact_ok": 0,
            "mismatches": Counter(),
        }
    )
    total_mismatches: Counter[str] = Counter()
    # mismatch_type -> list of (severity, example_dict)
    examples: dict[str, list[tuple[float, dict[str, Any]]]] = defaultdict(list)

    def record(mtype: str, severity: float, rec_id: str, raw_rid: str, map_name: str, expected: Any, actual: Any, detail: str) -> None:
        total_mismatches[mtype] += 1
        per_map[map_name]["mismatches"][mtype] += 1
        examples[mtype].append(
            (
                severity,
                {
                    "recipe_id": rec_id,
                    "raw_row_id": raw_rid,
                    "map": map_name,
                    "expected": expected,
                    "actual": actual,
                    "detail": detail,
                },
            )
        )

    synthetic_by_shard: Counter[str] = Counter()
    matched_recipes = 0

    for rec_id, (shard, rec) in sorted(emitted.items()):
        rows = nesql_index.get(rec_id)
        if not rows:
            synthetic_by_shard[shard] += 1
            continue

        matched_recipes += 1
        primary = rows[0]
        map_name = primary["canon_map"]
        pm = per_map[map_name]
        pm["emitted"] += 1
        pm["matched_nesql_rows"] += len(rows)

        em_ins = [_parse_emitted_port(p) for p in rec.get("in", [])]
        em_outs = [_parse_emitted_port(p) for p in rec.get("out", [])]
        em_time = rec.get("time")
        em_eut = int((rec.get("attrs") or {}).get("eut", 0))

        raw_ins = _merge_raw_ports(primary["raw_ins"])
        raw_outs = _merge_raw_ports(primary["raw_outs"])
        rid = primary["rid"]
        had_mismatch = False

        # 1. Input IDs, amounts, order
        em_in_ids = [r for r, _, _ in em_ins]
        raw_in_ids = [r for r, _, _ in raw_ins]
        if set(em_in_ids) != set(raw_in_ids):
            had_mismatch = True
            record(
                "in_id_mismatch",
                float(len(set(em_in_ids) ^ set(raw_in_ids))),
                rec_id,
                rid,
                map_name,
                raw_in_ids,
                em_in_ids,
                "Input resource IDs differ",
            )
        elif em_in_ids != raw_in_ids:
            had_mismatch = True
            record(
                "in_order_mismatch",
                float(len(em_in_ids)),
                rec_id,
                rid,
                map_name,
                raw_in_ids,
                em_in_ids,
                "Input port order differs",
            )
        else:
            for idx, ((er, ea, _), (rr, ra, _)) in enumerate(zip(em_ins, raw_ins)):
                if abs(ea - ra) > 1e-6:
                    had_mismatch = True
                    record(
                        "in_amount_mismatch",
                        abs(ea - ra),
                        rec_id,
                        rid,
                        map_name,
                        ra,
                        ea,
                        f"Input slot {idx} ({er}) amount differs",
                    )

        # 2. Output IDs, amounts, chances, order
        em_out_ids = [r for r, _, _ in em_outs]
        raw_out_ids = [r for r, _, _ in raw_outs]
        if set(em_out_ids) != set(raw_out_ids):
            had_mismatch = True
            record(
                "out_id_mismatch",
                float(len(set(em_out_ids) ^ set(raw_out_ids))),
                rec_id,
                rid,
                map_name,
                raw_out_ids,
                em_out_ids,
                "Output resource IDs differ",
            )
        elif em_out_ids != raw_out_ids:
            had_mismatch = True
            record(
                "out_order_mismatch",
                float(len(em_out_ids)),
                rec_id,
                rid,
                map_name,
                raw_out_ids,
                em_out_ids,
                "Output port order differs",
            )
        else:
            for idx, ((er, ea, ec), (rr, ra, rc)) in enumerate(zip(em_outs, raw_outs)):
                if abs(ea - ra) > 1e-6:
                    had_mismatch = True
                    record(
                        "out_amount_mismatch",
                        abs(ea - ra),
                        rec_id,
                        rid,
                        map_name,
                        ra,
                        ea,
                        f"Output slot {idx} ({er}) amount differs",
                    )
                if abs(ec - rc) > 1e-5:
                    had_mismatch = True
                    record(
                        "out_chance_mismatch",
                        abs(ec - rc),
                        rec_id,
                        rid,
                        map_name,
                        rc,
                        ec,
                        f"Output slot {idx} ({er}) chance differs",
                    )

        # 3. Duration (ticks) & EU/t for GT recipes
        if primary["has_gtr"]:
            raw_dur = primary["raw_dur"]
            if raw_dur is not None and raw_dur > 0 and em_time != raw_dur:
                had_mismatch = True
                record(
                    "duration_mismatch",
                    float(abs((em_time or 0) - raw_dur)),
                    rec_id,
                    rid,
                    map_name,
                    raw_dur,
                    em_time,
                    "Duration (ticks) differs from NESQL",
                )
            if em_eut != primary["raw_eut"]:
                had_mismatch = True
                record(
                    "eut_mismatch",
                    float(abs(em_eut - primary["raw_eut"])),
                    rec_id,
                    rid,
                    map_name,
                    primary["raw_eut"],
                    em_eut,
                    "EU/t differs from NESQL",
                )

            # Check D9 secondary unified rows for duration/EU/t divergence
            for sec in rows[1:]:
                if sec["has_gtr"]:
                    sdur = sec["raw_dur"]
                    if sdur is not None and sdur > 0 and em_time != sdur:
                        record(
                            "d9_duration_divergence",
                            float(abs((em_time or 0) - sdur)),
                            rec_id,
                            sec["rid"],
                            map_name,
                            sdur,
                            em_time,
                            f"Unified row ({sec['raw_map']}) duration differs from emitted",
                        )
                    if em_eut != sec["raw_eut"]:
                        record(
                            "d9_eut_divergence",
                            float(abs(em_eut - sec["raw_eut"])),
                            rec_id,
                            sec["rid"],
                            map_name,
                            sec["raw_eut"],
                            em_eut,
                            f"Unified row ({sec['raw_map']}) EU/t differs from emitted",
                        )

        if not had_mismatch:
            pm["exact_ok"] += 1

    # Select top 20 worst examples per mismatch type
    worst_examples: dict[str, list[dict[str, Any]]] = {}
    for mtype, items in sorted(examples.items()):
        items.sort(key=lambda x: (-x[0], x[1]["recipe_id"], x[1]["raw_row_id"]))
        worst_examples[mtype] = [ex for _, ex in items[:20]]

    report = {
        "total_emitted_recipes": len(emitted),
        "matched_nesql_recipes": matched_recipes,
        "synthetic_non_nesql_recipes": sum(synthetic_by_shard.values()),
        "synthetic_by_shard": dict(sorted(synthetic_by_shard.items())),
        "mismatch_totals": dict(sorted(total_mismatches.items())),
        "per_map": {
            k: {
                "emitted": v["emitted"],
                "matched_nesql_rows": v["matched_nesql_rows"],
                "exact_ok": v["exact_ok"],
                "mismatches": dict(sorted(v["mismatches"].items())),
            }
            for k, v in sorted(per_map.items())
        },
        "worst_examples": worst_examples,
    }

    (OUT_DIR / "data_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    # Write concise markdown report
    md: list[str] = [
        "# Layer A — Data Round-Trip Report (GTNH 2.9.2)",
        "",
        f"- **Total emitted recipes:** {len(emitted):,}",
        f"- **Matched NESQL recipes:** {matched_recipes:,}",
        f"- **Synthetic (non-NESQL) recipes:** {sum(synthetic_by_shard.values()):,} ({len(synthetic_by_shard)} shards)",
        "",
        "## Mismatch Totals",
        "",
    ]
    if total_mismatches:
        md.append("| Mismatch Type | Count |")
        md.append("|---|---:|")
        for mtype, cnt in sorted(total_mismatches.items(), key=lambda x: (-x[1], x[0])):
            md.append(f"| `{mtype}` | {cnt:,} |")
    else:
        md.append("No mismatches detected.")

    md.extend(["", "## Per-Map Summary (Maps with Mismatches)", ""])
    bad_maps = [(k, v) for k, v in sorted(per_map.items()) if v["mismatches"]]
    if bad_maps:
        md.append("| Recipe Map | Emitted | Exact OK | Mismatches |")
        md.append("|---|---:|---:|---|")
        for k, v in bad_maps:
            mstr = ", ".join(f"{mt}:{c}" for mt, c in sorted(v["mismatches"].items()))
            md.append(f"| `{k}` | {v['emitted']:,} | {v['exact_ok']:,} | {mstr} |")
    else:
        md.append("All recipe maps matched 100%.")

    if worst_examples:
        md.extend(["", "## Worst Examples (up to 20 per type)", ""])
        for mtype, exs in sorted(worst_examples.items()):
            md.append(f"### `{mtype}` ({total_mismatches[mtype]:,} total)")
            md.append("")
            md.append("| Recipe ID | Raw Row ID | Map | Expected | Actual | Detail |")
            md.append("|---|---|---|---|---|---|")
            for ex in exs:
                exp_s = str(ex["expected"])[:60]
                act_s = str(ex["actual"])[:60]
                md.append(f"| `{ex['recipe_id']}` | `{ex['raw_row_id']}` | `{ex['map']}` | `{exp_s}` | `{act_s}` | {ex['detail']} |")
            md.append("")

    (OUT_DIR / "data_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Layer A done: {matched_recipes} NESQL recipes checked, {sum(total_mismatches.values())} mismatches -> {OUT_DIR / 'data_report.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
