"""Streaming HSQLDB parser for raw/minecraft/GTNH-2.9.2/nesql-repository/nesql-db.script.

Only parses tables required for Factory Planner GameData v4 conversion (skips
QUEST*, TASK*, REWARD*, ITEM_TOOLTIP, ITEM_TOOL_CLASSES, FLUID_CONTAINER, FLUID_BLOCK).
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_UNICODE_RE = re.compile(r"\\u([0-9a-fA-F]{4})")


def _unescape_hsql_str(s: str) -> str:
    if "\\u" in s:
        s = _UNICODE_RE.sub(lambda m: chr(int(m.group(1), 16)), s)
    return s


def parse_sql_values(val_str: str) -> list[Any]:
    """Parse an HSQLDB VALUES(...) payload (without outer parens) into Python values."""
    out: list[Any] = []
    n = len(val_str)
    i = 0
    while i < n:
        c = val_str[i]
        if c == "'":
            i += 1
            buf: list[str] = []
            while i < n:
                ch = val_str[i]
                if ch == "'":
                    if i + 1 < n and val_str[i + 1] == "'":
                        buf.append("'")
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    buf.append(ch)
                    i += 1
            out.append(_unescape_hsql_str("".join(buf)))
            if i < n and val_str[i] == ",":
                i += 1
        else:
            j = val_str.find(",", i)
            if j == -1:
                tok = val_str[i:]
                i = n
            else:
                tok = val_str[i:j]
                i = j + 1
            if tok == "NULL":
                out.append(None)
            elif tok == "TRUE":
                out.append(True)
            elif tok == "FALSE":
                out.append(False)
            elif "." in tok or "E" in tok or "e" in tok:
                out.append(float(tok))
            else:
                out.append(int(tok))
    return out


@dataclass
class NESQLData:
    items: dict[str, tuple[str, str, int, str, str, str, str]] = field(default_factory=dict)
    # item_id -> (image_path, internal_name, item_damage, localized_name, mod_id, nbt, unlocalized_name)
    fluids: dict[str, tuple[str, str, str, str, str]] = field(default_factory=dict)
    # fluid_id -> (image_path, internal_name, localized_name, mod_id, unlocalized_name)
    fluid_containers: dict[str, tuple[str, int, str | None]] = field(default_factory=dict)
    # container_item_id -> (fluid_id, amount_l, empty_container_item_id)
    item_group_base: dict[str, str | None] = field(default_factory=dict)
    item_group_stacks: dict[str, list[tuple[str, int]]] = field(default_factory=lambda: defaultdict(list))
    fluid_group_stacks: dict[str, list[tuple[str, int]]] = field(default_factory=lambda: defaultdict(list))
    oredict_by_ig: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    oredict_by_name: dict[str, str] = field(default_factory=dict)  # name -> item_group_id
    recipe_types: dict[str, tuple[str, str]] = field(default_factory=dict)  # rt_id -> (category, type_name)
    recipes: dict[str, str] = field(default_factory=dict)  # recipe_id -> recipe_type_id
    recipe_item_groups: dict[str, list[tuple[int, str]]] = field(default_factory=lambda: defaultdict(list))
    recipe_fluid_groups: dict[str, list[tuple[int, str]]] = field(default_factory=lambda: defaultdict(list))
    recipe_item_outputs: dict[str, list[tuple[int, str, int, float]]] = field(default_factory=lambda: defaultdict(list))
    recipe_fluid_outputs: dict[str, list[tuple[int, str, int, float]]] = field(default_factory=lambda: defaultdict(list))
    gt_recipes: dict[str, tuple[str, str, int, int, int, bool, bool, int, str]] = field(default_factory=dict)
    # recipe_id -> (gtr_id, add_info, amp, dur, special_val, cleanroom, low_grav, voltage, voltage_tier)
    gtr_id_to_rid: dict[str, str] = field(default_factory=dict)
    gt_special_items: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))  # recipe_id -> [item_id]
    gt_metadata: dict[str, dict[str, int]] = field(default_factory=lambda: defaultdict(dict))  # recipe_id -> {key: val}
    aspects: dict[str, tuple[str, str, bool, str | None]] = field(default_factory=dict)
    # aspect_id -> (name, description, primal, icon_id)
    aspect_components: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    aspect_entries: list[tuple[str, str, int]] = field(default_factory=list)  # (item_id, aspect_id, amount)
    mobs: dict[str, tuple[str, str, str, float]] = field(default_factory=dict)
    # mob_id -> (localized_name, mod_id, image_path, health)
    mob_infos: dict[str, tuple[str, bool, bool]] = field(default_factory=dict)
    # mob_info_id -> (mob_id, soul_vial_usable, always_infernal)
    mob_drops: dict[str, list[tuple[str, bool, bool, float, int, str]]] = field(default_factory=lambda: defaultdict(list))
    food_items: set[str] = field(default_factory=set)  # item_ids identified as edible foods via Spice of Life / Nutrition tooltips
    food_tier_labels: dict[str, str] = field(default_factory=dict)  # item_id -> HungerOverhaul tier label (Morsel, Snack, Light meal, ...)


_WANTED_TABLES = {
    "ASPECT",
    "ASPECT_ASPECT",
    "ASPECT_ENTRY",
    "FLUID",
    "FLUID_CONTAINER",
    "FLUID_GROUP_FLUID_STACKS",
    "GREG_TECH_RECIPE",
    "GREG_TECH_RECIPE_ITEM",
    "GREG_TECH_RECIPE_METADATA",
    "ITEM",
    "ITEM_GROUP",
    "ITEM_GROUP_ITEM_STACKS",
    "ITEM_TOOLTIP",
    "MOB",
    "MOB_INFO",
    "MOB_INFO_DROPS",
    "ORE_DICTIONARY",
    "RECIPE",
    "RECIPE_FLUID_GROUP",
    "RECIPE_FLUID_OUTPUTS",
    "RECIPE_ITEM_GROUP",
    "RECIPE_ITEM_OUTPUTS",
    "RECIPE_TYPE",
}


def load_nesql(script_path: Path) -> NESQLData:
    """Parse nesql-db.script in a single fast pass."""
    data = NESQLData()
    prefix = "INSERT INTO "
    plen = len(prefix)

    with script_path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.startswith(prefix):
                continue
            sp = line.find(" ", plen)
            if sp == -1:
                continue
            table = line[plen:sp]
            if table not in _WANTED_TABLES:
                continue
            vp = line.find("VALUES(", sp)
            if vp == -1:
                continue
            end = line.rfind(")")
            vals = parse_sql_values(line[vp + 7 : end])

            if table == "ITEM":
                # ID, IMAGE_FILE_PATH, INTERNAL_NAME, ITEM_DAMAGE, ITEM_ID, LOCALIZED_NAME,
                # MAX_DAMAGE, MAX_STACK_SIZE, MOD_ID, NBT, UNLOCALIZED_NAME
                data.items[vals[0]] = (vals[1], vals[2], vals[3], vals[5], vals[8], vals[9], vals[10])
            elif table == "ITEM_TOOLTIP":
                # ITEM_ID, TOOLTIP, TOOLTIP_ORDER
                tip = vals[1]
                if tip:
                    if "Diminishing returns start after" in tip:
                        data.food_items.add(vals[0])
                    elif vals[2] == 1:
                        tl = tip.lower()
                        if any(k in tl for k in ("morsel", "snack", "meal", "feast")):
                            data.food_tier_labels[vals[0]] = tl
            elif table == "FLUID":
                # ID, DENSITY, FLUID_ID, GASEOUS, IMAGE_FILE_PATH, INTERNAL_NAME, LOCALIZED_NAME,
                # LUMINOSITY, MOD_ID, NBT, TEMPERATURE, UNLOCALIZED_NAME, VISCOSITY
                data.fluids[vals[0]] = (vals[4], vals[5], vals[6], vals[8], vals[11])
            elif table == "FLUID_CONTAINER":
                # ID, FLUID_STACK_AMOUNT, CONTAINER_ID, EMPTY_CONTAINER_ID, FLUID_STACK_FLUID_ID
                if vals[2] is not None and vals[4] is not None:
                    data.fluid_containers[vals[2]] = (vals[4], int(vals[1]), vals[3])
            elif table == "ITEM_GROUP":
                data.item_group_base[vals[0]] = vals[1]
            elif table == "ITEM_GROUP_ITEM_STACKS":
                if vals[1] is not None:
                    data.item_group_stacks[vals[0]].append((vals[1], vals[2]))
            elif table == "FLUID_GROUP_FLUID_STACKS":
                if vals[2] is not None:
                    data.fluid_group_stacks[vals[0]].append((vals[2], vals[1]))
            elif table == "ORE_DICTIONARY":
                # ID, NAME, ITEM_GROUP_ID
                if vals[2] is not None:
                    data.oredict_by_ig[vals[2]].append(vals[1])
                    data.oredict_by_name[vals[1]] = vals[2]
            elif table == "RECIPE_TYPE":
                # ID, CATEGORY, ..., TYPE
                data.recipe_types[vals[0]] = (vals[1], vals[12])
            elif table == "RECIPE":
                data.recipes[vals[0]] = vals[1]
            elif table == "RECIPE_ITEM_GROUP":
                # RECIPE_ID, ITEM_INPUTS_ID, ITEM_INPUTS_KEY
                data.recipe_item_groups[vals[0]].append((vals[2], vals[1]))
            elif table == "RECIPE_FLUID_GROUP":
                # RECIPE_ID, FLUID_INPUTS_ID, FLUID_INPUTS_KEY
                data.recipe_fluid_groups[vals[0]].append((vals[2], vals[1]))
            elif table == "RECIPE_ITEM_OUTPUTS":
                # RECIPE_ID, ITEM_ID, PROB, STACK_SIZE, KEY
                if vals[1] is not None:
                    data.recipe_item_outputs[vals[0]].append((vals[4], vals[1], vals[3], vals[2]))
            elif table == "RECIPE_FLUID_OUTPUTS":
                # RECIPE_ID, AMOUNT, FLUID_ID, PROB, KEY
                if vals[2] is not None:
                    data.recipe_fluid_outputs[vals[0]].append((vals[4], vals[2], vals[1], vals[3]))
            elif table == "GREG_TECH_RECIPE":
                # ID, ADDITIONAL_INFO, AMPERAGE, DURATION, SPECIAL_VALUE, CLEANROOM, LOW_GRAV, VOLTAGE, VOLTAGE_TIER, RECIPE_ID
                gtr_id = vals[0]
                rid = vals[9]
                if rid is not None:
                    data.gt_recipes[rid] = (gtr_id, vals[1], vals[2], vals[3], vals[4], vals[5], vals[6], vals[7], vals[8])
                    data.gtr_id_to_rid[gtr_id] = rid
            elif table == "GREG_TECH_RECIPE_ITEM":
                rid = data.gtr_id_to_rid.get(vals[0])
                if rid is not None:
                    data.gt_special_items[rid].append(vals[1])
            elif table == "GREG_TECH_RECIPE_METADATA":
                rid = data.gtr_id_to_rid.get(vals[0])
                if rid is not None:
                    data.gt_metadata[rid][vals[1]] = vals[2]
            elif table == "ASPECT":
                # ID, DESCRIPTION, NAME, PRIMAL, ICON_ID
                data.aspects[vals[0]] = (vals[2], vals[1], vals[3], vals[4])
            elif table == "ASPECT_ASPECT":
                data.aspect_components[vals[0]].append(vals[1])
            elif table == "ASPECT_ENTRY":
                # ID, AMOUNT, ASPECT_ID, ITEM_ID
                if vals[2] is not None and vals[3] is not None:
                    data.aspect_entries.append((vals[3], vals[2], vals[1]))
            elif table == "MOB":
                # ID, ARMOUR, HEALTH, HEIGHT, IMAGE_FILE_PATH, IMMUNE_TO_FIRE, INTERNAL_NAME, LEASHABLE, LOCALIZED_NAME, MOD_ID, NBT, WIDTH
                data.mobs[vals[0]] = (vals[8], vals[9], vals[4], vals[2])
            elif table == "MOB_INFO":
                # ID, ALLOWED_IN_PEACEFUL, ALLOWED_INFERNAL, ALWAYS_INFERNAL, SOUL_VIAL_USABLE, MOB_ID
                if vals[5] is not None:
                    data.mob_infos[vals[0]] = (vals[5], vals[4], vals[3])
            elif table == "MOB_INFO_DROPS":
                # MOB_INFO_ID, ITEM_ID, LOOTABLE, PLAYER_ONLY, PROB, STACK_SIZE, TYPE
                if vals[1] is not None:
                    data.mob_drops[vals[0]].append((vals[1], vals[2], vals[3], vals[4], vals[5], vals[6]))

    return data
