"""Combinatorial bloat pruning (D3), cosmetic reachability filtering (D4),
recycling tagging (D5), and duplicate port merging (V-W-3).
"""
from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

# Decorative mods subject to D4 cross-mod reachability filtering
DECORATIVE_MODS: set[str] = {
    "Ztones",
    "chisel",
    "ArchitectureCraft",
    "ForgeMicroblock",
    "BiblioWoodsBoP",
    "BiblioWoodsForestry",
    "BiblioWoodsNatura",
    "BiblioWoodsEBXL",
    "BiblioWoodsHighlands",
    "BiblioWoodsTFC",
}

# Combinatorial TConstruct tool-part internal names (D3)
_TCON_PART_KEYWORDS = (
    "BoltPart",
    "ArrowHead",
    "BowLimb",
    "CrossbowLimb",
    "CrossbowBody",
    "ShurikenPart",
    "SwordBlade",
    "WideGuard",
    "HandGuard",
    "Crossbar",
    "ToolRod",
    "ToughRod",
    "ToughBinding",
    "Binding",
    "PickaxeHead",
    "ShovelHead",
    "HatchetHead",
    "FryPanHead",
    "SignHead",
    "ChiselHead",
    "ScytheHead",
    "BroadAxeHead",
    "ExcavatorHead",
    "LargeSwordBlade",
    "HammerHead",
    "FullGuard",
    "KnifeBlade",
    "LargePlate",
    "Pattern",
    "MetalPattern",
    "Cast",
)


def is_combinatorial_bloat_item(res_obj: dict[str, Any]) -> bool:
    """True if resource is a combinatorial TConstruct tool part/cast or GT metatool permutation (D3)."""
    mod = res_obj.get("_mod", "")
    iname = res_obj.get("_iname", "")
    if mod == "TConstruct":
        if any(k in iname for k in _TCON_PART_KEYWORDS):
            return True
    if mod == "gregtech" and "metatool" in iname:
        return True
    return False


def is_decorative_item(res_obj: dict[str, Any]) -> bool:
    mod = res_obj.get("_mod", "")
    if mod in DECORATIVE_MODS or mod.startswith("BiblioWoods"):
        return True
    return False


def merge_duplicate_ports(ports: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge identical duplicate ports within a single recipe (V-W-3).

    Preserves first-seen slot order. Two ports merge only if they have identical
    resource, chance, and attrs (including oredict_tag).
    """
    merged: list[dict[str, Any]] = []
    index_by_key: dict[tuple[Any, ...], int] = {}
    for p in ports:
        attrs = p.get("attrs") or {}
        key = (
            p["resource"],
            p.get("chance", 1.0),
            p.get("resource_param"),
            tuple(sorted(attrs.items())),
        )
        idx = index_by_key.get(key)
        if idx is None:
            index_by_key[key] = len(merged)
            merged.append(dict(p))
        else:
            merged[idx]["amount"] = merged[idx]["amount"] + p["amount"]
    return merged


def apply_bloat_and_cosmetic_filters(
    recipes: list[dict[str, Any]],
    resources: dict[str, dict[str, Any]],
    pinned_resources: set[str],
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Apply D3 (combinatorial bloat pruning) and D4 (cosmetic reachability filter).

    Returns (kept_recipes, stats_dict).
    """
    stats = {
        "d3_combinatorial_pruned": 0,
        "d4_cosmetic_loop_pruned": 0,
    }

    # --- Pass 1: D3 combinatorial TConstruct & GT metatool dead-end pruning ---
    # Collect all items referenced as inputs or setup in any non-bloat recipe
    referenced_in_downstream: set[str] = set(pinned_resources)
    for r in recipes:
        # Check if all outputs are combinatorial bloat items
        outs = r.get("out", [])
        all_out_bloat = bool(outs) and all(
            is_combinatorial_bloat_item(resources.get(o["resource"], {})) for o in outs
        )
        if not all_out_bloat:
            for inp in r.get("in", []):
                referenced_in_downstream.add(inp["resource"])
            for s in r.get("setup", []):
                referenced_in_downstream.add(s)

    after_d3: list[dict[str, Any]] = []
    for r in recipes:
        outs = r.get("out", [])
        if outs and all(
            is_combinatorial_bloat_item(resources.get(o["resource"], {}))
            and o["resource"] not in referenced_in_downstream
            for o in outs
        ):
            stats["d3_combinatorial_pruned"] += 1
            continue
        after_d3.append(r)

    # --- Pass 2: D4 decorative reachability filter ---
    # Keep every decorative/industrialchisel recipe whose inputs are reachable from
    # non-decorative items OR whose outputs feed into non-decorative recipes, and prune
    # closed cosmetic texture loops (decorative -> decorative in chisel/industrialchisel).
    non_decor_inputs: set[str] = set(pinned_resources)
    for r in after_d3:
        is_chisel_map = r.get("_raw_map") == "gt.recipe.industrialchisel"
        outs = r.get("out", [])
        all_out_decor = bool(outs) and all(
            is_decorative_item(resources.get(o["resource"], {})) for o in outs
        )
        if not is_chisel_map and not all_out_decor:
            for inp in r.get("in", []):
                non_decor_inputs.add(inp["resource"])

    # Build reachability from non-decorative items
    # Any non-decorative item is immediately reachable.
    # For decorative/chisel recipes: if it has at least one non-decorative input, it's a
    # direct entry point into decorative blocks -> keep it!
    # If all inputs are decorative AND it's an industrialchisel or decor->decor loop,
    # prune unless an output is directly needed by a non-decorative recipe.
    after_d4: list[dict[str, Any]] = []
    for r in after_d3:
        is_chisel_map = r.get("_raw_map") == "gt.recipe.industrialchisel"
        ins = r.get("in", [])
        outs = r.get("out", [])
        all_in_decor = bool(ins) and all(
            is_decorative_item(resources.get(i["resource"], {})) for i in ins
        )
        all_out_decor = bool(outs) and all(
            is_decorative_item(resources.get(o["resource"], {})) for o in outs
        )
        any_out_needed = any(o["resource"] in non_decor_inputs for o in outs)

        if is_chisel_map and not any_out_needed:
            # Prune closed industrial chisel texture swaps (cosmetic loop)
            stats["d4_cosmetic_loop_pruned"] += 1
            continue
        if all_in_decor and all_out_decor and not any_out_needed:
            stats["d4_cosmetic_loop_pruned"] += 1
            continue
        after_d4.append(r)

    return after_d4, stats
