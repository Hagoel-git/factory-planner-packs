"""Deterministic ID generation, canonicalization, and template resource pinning for GTNH 2.9.3."""
from __future__ import annotations

import hashlib
import re
from typing import Any

from .nesql import NESQLData

_NON_SLUG_RE = re.compile(r"[^a-z0-9_-]+")
_MULTI_DASH_RE = re.compile(r"-{2,}")

# Exact pinning of NESQL fluid/item IDs to the canonical resource IDs referenced
# in converters/minecraft/template/game.json extra_ports.
PINNED_FLUID_IDS: dict[str, str] = {
    "f~gregtech~carbondioxide": "fluid-carbon-dioxide",
    "f~GoodGenerator~combustionpromotor": "fluid-combustion-promoter",
    "f~cropsnh~cropsnh.enrichedfertilizer": "fluid-cropsnh-enriched-fertilizer",
    "f~cropsnh~cropsnh.fertilizer": "fluid-cropsnh-fertilizer",
    "f~miscutils~cryotheum": "fluid-cryotheum",
    "f~IC2~ic2distilledwater": "fluid-distilled-water",
    "f~gregtech~liquid_drillingfluid": "fluid-drilling-fluid",
    "f~gregtech~dimensionallytranscendentresidue": "fluid-dtr",
    "f~gregtech~exciteddtcc": "fluid-excited-dtcc",
    "f~gregtech~exciteddtec": "fluid-excited-dtec",
    "f~gregtech~exciteddtpc": "fluid-excited-dtpc",
    "f~gregtech~exciteddtrc": "fluid-excited-dtrc",
    "f~gregtech~exciteddtsc": "fluid-excited-dtsc",
    "f~gregtech~helium": "fluid-helium",
    "f~gregtech~hydrogen": "fluid-hydrogen",
    "f~IC2~ic2coolant": "fluid-ic2-coolant",
    "f~IC2~ic2hotcoolant": "fluid-ic2-hot-coolant",
    "f~miscutils~krypton": "fluid-krypton",
    "f~AWWayofTime~lifeessence": "fluid-life-essence",
    "f~gregtech~liquidair": "fluid-liquid-air",
    "f~miscutils~fluid.liquidhydrogen": "fluid-liquid-hydrogen",
    "f~gregtech~liquidoxygen": "fluid-liquid-oxygen",
    "f~gregtech~lubricant": "fluid-lubricant",
    "f~bartworks~molten.atomic separation catalyst": "fluid-molten-asc",
    "f~gregtech~molten.caesium": "fluid-molten-caesium",
    "f~gregtech~molten.magmatter": "fluid-molten-magmatter",
    "f~gregtech~molten.magnetohydrodynamicallyconstrainedstarmatter": "fluid-molten-mhdcsm",
    "f~gregtech~molten.naquadah": "fluid-molten-naquadah",
    "f~gregtech~spatialfluid": "fluid-molten-space",
    "f~gregtech~molten.spacetime": "fluid-molten-spacetime",
    "f~gregtech~temporalfluid": "fluid-molten-time",
    "f~gregtech~molten.uranium235": "fluid-molten-uranium-235",
    "f~miscutils~neon": "fluid-neon",
    "f~bartworks~oganesson": "fluid-oganesson",
    "f~gregtech~oxygen": "fluid-oxygen",
    "f~gregtech~plasma.bismuth": "fluid-plasma-bismuth",
    "f~miscutils~plasma.fermium": "fluid-plasma-fermium",
    "f~gregtech~plasma.helium": "fluid-plasma-helium",
    "f~miscutils~plasma.neptunium": "fluid-plasma-neptunium",
    "f~gregtech~plasma.plutonium241": "fluid-plasma-plutonium-241",
    "f~gregtech~plasma.radon": "fluid-plasma-radon",
    "f~miscutils~plasma.technetium": "fluid-plasma-technetium",
    "f~miscutils~pyrotheum": "fluid-pyrotheum",
    "f~gregtech~rawstarmatter": "fluid-raw-star-matter",
    "f~IC2~ic2steam": "fluid-steam",
    "f~gregtech~supercoolant": "fluid-super-coolant",
    "f~IC2~ic2superheatedsteam": "fluid-superheated-steam",
    "f~miscutils~molten.uranium233": "fluid-uranium-233",
    "f~minecraft~water": "fluid-water",
    "f~gregtech~weedex9000": "fluid-weed-ex-9000",
    "f~miscutils~xenon": "fluid-xenon",
    "f~OpenBlocks~xpjuice": "fluid-xpjuice",
}

PINNED_ITEM_IDS: dict[str, str] = {
    "i~Forestry~royalJelly~0": "item-forestry-royaljelly",
    "i~cropsnh~fertilizer~0": "item-cropsnh-fertilizer",
    "i~miscutils~item.BasicAgrichemItem~13": "item-empty-catalyst-carrier",
    "i~miscutils~itemLavaFilter~0": "item-lava-filter",
    "i~cropsnh~weedEX~0": "item-weed-ex-can",
}

# Steam fluid aliases unified to fluid-steam
STEAM_FLUID_ALIASES = {
    "f~Railcraft~steam": "fluid-steam",
    "f~gregtech~steam": "fluid-steam",
}

# Gameplay-choice OreDict prefixes/exact names exposed as port-bound resource_choice (D11)
CHOICE_OREDICT_PREFIXES = (
    "circuit",
    "plank",
    "logWood",
    "wood",
    "treeSapling",
    "treeLeaves",
    "dye",
    "listAll",
    "food",
    "crop",
    "stone",
    "cobblestone",
    "glass",
    "sand",
    "slabWood",
    "stairWood",
    "craftingTool",
    "fuel",
    "coal",
    "charcoal",
    "gemCoal",
    "blockWool",
)

# Mod preference order when selecting a canonical item from a non-choice OreDict / ITEM_GROUP
_MOD_PRIORITY = {
    "minecraft": 0,
    "gregtech": 1,
    "bartworks": 2,
    "miscutils": 3,
    "GoodGenerator": 4,
    "tectech": 5,
    "IC2": 6,
    "dreamcraft": 7,
    "Thaumcraft": 8,
    "Botania": 9,
    "AWWayofTime": 10,
    "cropsnh": 11,
    "Forestry": 12,
    "appliedenergistics2": 13,
}


def slugify(text: str) -> str:
    s = text.lower().strip()
    s = _NON_SLUG_RE.sub("-", s)
    s = _MULTI_DASH_RE.sub("-", s).strip("-")
    return s or "x"


def short_hash(payload: str, length: int = 8) -> str:
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:length]


def clean_display_name(name: str, fallback: str) -> str:
    """Strip Minecraft formatting codes (§x) and control chars from display names."""
    if not name:
        return fallback
    cleaned = re.sub(r"§.", "", name).replace("\n", " ").replace("\r", " ").strip()
    return cleaned or fallback


def is_placeholder_circuit(nesql_item_id: str) -> bool:
    """Uncraftable dreamcraft:Circuit* display placeholders (Round 2 standard default)."""
    return nesql_item_id.startswith("i~dreamcraft~Circuit")


class ResourceRegistry:
    """Deterministic mapping from NESQL items/fluids/aspects to GameData v4 resource IDs."""

    def __init__(self, nesql: NESQLData):
        self.nesql = nesql
        self.item_to_id: dict[str, str] = {}
        self.fluid_to_id: dict[str, str] = {}
        self.resources: dict[str, dict[str, Any]] = {}
        self.collisions: list[dict[str, str]] = []
        self._used_ids: set[str] = set()
        self._ig_canonical: dict[str, tuple[str, int] | None] = {}
        self._ig_choice_tag: dict[str, str | None] = {}
        self.choice_tags: dict[str, set[str]] = {}  # tag -> set of resource_ids

    def _register_id(self, desired: str, raw_key: str) -> str:
        if desired not in self._used_ids:
            self._used_ids.add(desired)
            return desired
        h = short_hash(raw_key, 6)
        candidate = f"{desired}-{h}"
        idx = 2
        while candidate in self._used_ids:
            candidate = f"{desired}-{h}-{idx}"
            idx += 1
        self._used_ids.add(candidate)
        self.collisions.append({"raw_key": raw_key, "desired": desired, "assigned": candidate})
        return candidate

    def register_synthetic(self, res_obj: dict[str, Any]) -> str:
        rid = res_obj["id"]
        self._used_ids.add(rid)
        self.resources[rid] = dict(res_obj)
        return rid

    def get_or_register_fluid(self, nesql_fid: str) -> str | None:
        if nesql_fid in self.fluid_to_id:
            return self.fluid_to_id[nesql_fid]
        if nesql_fid in STEAM_FLUID_ALIASES:
            target = STEAM_FLUID_ALIASES[nesql_fid]
            # Ensure fluid-steam exists
            if target not in self.resources and "f~IC2~ic2steam" in self.nesql.fluids:
                self.get_or_register_fluid("f~IC2~ic2steam")
            self.fluid_to_id[nesql_fid] = target
            return target
        row = self.nesql.fluids.get(nesql_fid)
        if row is None:
            return None
        img, iname, loc, mod_id, _unloc = row
        if nesql_fid in PINNED_FLUID_IDS:
            rid = self._register_id(PINNED_FLUID_IDS[nesql_fid], nesql_fid)
        else:
            base = f"fluid-{slugify(mod_id)}-{slugify(iname)}"
            rid = self._register_id(base, nesql_fid)
        self.fluid_to_id[nesql_fid] = rid
        self.resources[rid] = {
            "id": rid,
            "name": clean_display_name(loc, iname),
            "kind": "fluid",
            "tags": [f"mod_{slugify(mod_id)}"],
            "_nesql_id": nesql_fid,
            "_image": img,
            "_mod": mod_id,
        }
        return rid

    def get_or_register_item(self, nesql_iid: str) -> str | None:
        if nesql_iid in self.item_to_id:
            return self.item_to_id[nesql_iid]
        row = self.nesql.items.get(nesql_iid)
        if row is None:
            return None
        img, iname, dmg, loc, mod_id, nbt, _unloc = row
        if nesql_iid in PINNED_ITEM_IDS:
            rid = self._register_id(PINNED_ITEM_IDS[nesql_iid], nesql_iid)
        else:
            # Strip NBT suffix if identical base item without NBT exists and this is a redundant NBT wrapper?
            # We derive stable ID from mod_id + internal_name + damage (+ nbt hash if nbt non-empty)
            parts = [slugify(mod_id), slugify(iname)]
            if dmg != 0:
                parts.append(str(dmg))
            if nbt:
                parts.append(short_hash(nbt, 6))
            base = "item-" + "-".join(parts)
            if len(base) > 90:
                base = base[:80] + "-" + short_hash(nesql_iid, 8)
            rid = self._register_id(base, nesql_iid)
        self.item_to_id[nesql_iid] = rid
        self.resources[rid] = {
            "id": rid,
            "name": clean_display_name(loc, f"{mod_id}:{iname}"),
            "kind": "item",
            "tags": [f"mod_{slugify(mod_id)}"],
            "_nesql_id": nesql_iid,
            "_image": img,
            "_mod": mod_id,
            "_iname": iname,
            "_dmg": dmg,
            "_nbt": nbt,
        }
        return rid

    def resolve_item_group(self, ig_id: str) -> tuple[str | None, int, str | None]:
        """Resolve an ITEM_GROUP to (canonical_nesql_item_id, stack_size, optional_choice_tag).

        Applies:
        - Strip uncraftable dreamcraft:Circuit* placeholders
        - Collapse variantOre* 40-planet groups to canonical Overworld/Raw ore
        - Identify gameplay-choice OreDicts for port-bound resource_choice (D11)
        """
        stacks = self.nesql.item_group_stacks.get(ig_id)
        if not stacks:
            base = self.nesql.item_group_base.get(ig_id)
            if base and base != ig_id:
                return self.resolve_item_group(base)
            return None, 0, None

        # Filter out dreamcraft:Circuit* placeholders if alternatives exist
        filtered = [s for s in stacks if not is_placeholder_circuit(s[0])]
        if not filtered:
            filtered = stacks

        # Pick canonical item deterministically by mod priority, then non-NBT, then ID
        def _rank(entry: tuple[str, int]) -> tuple[int, int, int, str]:
            iid = entry[0]
            row = self.nesql.items.get(iid)
            if row is None:
                return (999, 1, 99999, iid)
            _img, iname, dmg, _loc, mod_id, nbt, _unloc = row
            mp = _MOD_PRIORITY.get(mod_id, 50)
            # Prefer Overworld/Stone ore (dmg < 1000) over planet variants for GT ores
            ore_pen = 0
            if "blockores" in iname and dmg >= 1000:
                ore_pen = 1
            return (mp, 1 if nbt else 0, ore_pen, iid)

        best_iid, best_sz = min(filtered, key=_rank)

        # Check if this group is a gameplay-choice OreDict (D11)
        choice_tag: str | None = None
        if len(filtered) > 1:
            od_names = self.nesql.oredict_by_ig.get(ig_id)
            if not od_names:
                base = self.nesql.item_group_base.get(ig_id)
                if base:
                    od_names = self.nesql.oredict_by_ig.get(base)
            if od_names:
                # Pick first matching gameplay-choice OreDict name (skip variantOre*)
                for name in sorted(od_names):
                    if name.startswith("variantOre"):
                        continue
                    if any(name.startswith(p) for p in CHOICE_OREDICT_PREFIXES):
                        choice_tag = f"od_{slugify(name)}"
                        break
                if choice_tag is not None:
                    # Register up to 24 practical members (avoid bloating choice lists with 500 cosmetic variants)
                    ranked = sorted(filtered, key=_rank)[:24]
                    tag_set = self.choice_tags.setdefault(choice_tag, set())
                    for mem_iid, _ in ranked:
                        mrid = self.get_or_register_item(mem_iid)
                        if mrid:
                            tag_set.add(mrid)
                    if len(tag_set) < 2:
                        choice_tag = None

        return best_iid, best_sz, choice_tag

    def resolve_fluid_group(self, fg_id: str) -> tuple[str | None, int]:
        stacks = self.nesql.fluid_group_stacks.get(fg_id)
        if not stacks:
            return None, 0
        # Prefer GT/minecraft/IC2 fluid
        def _rank(entry: tuple[str, int]) -> tuple[int, str]:
            fid = entry[0]
            if fid in PINNED_FLUID_IDS:
                return (0, fid)
            row = self.nesql.fluids.get(fid)
            mod_id = row[3] if row else "zzz"
            return (_MOD_PRIORITY.get(mod_id, 50), fid)

        best_fid, best_amt = min(stacks, key=_rank)
        return best_fid, best_amt
