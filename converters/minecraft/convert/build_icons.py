#!/usr/bin/env python3
"""Stage authentic GTNH 2.9.2 <= 64x64 square PNG icons into .tmp_icons/minecraft/gtnh-2.9.2/.

Sources (zero fabricated placeholder icons):
  1. raw/minecraft/GTNH-2.9.2/nesql-repository/image.zip (64x64 native game sprites)
  2. raw/minecraft/GTNH-2.9.2/mod-src/ (authentic GT5u textures, e.g. OVERLAY_ENERGY_IN.png)
  3. https://wiki.gtnewhorizons.com/wiki/Special:FilePath/Aspect-<Name>.png (Thaumcraft aspects, D61)
     cached under .tmp_icons/minecraft/_wiki_aspect_cache/ so reruns work offline.
"""
from __future__ import annotations

import concurrent.futures
import glob
import json
import shutil
import struct
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
MC_DIR = REPO_ROOT / "converters" / "minecraft"
sys.path.insert(0, str(MC_DIR))

from convert.ids import ResourceRegistry, slugify  # noqa: E402
from convert.nesql import load_nesql  # noqa: E402

RAW_DIR = REPO_ROOT / "raw" / "minecraft" / "GTNH-2.9.2"
NESQL_SCRIPT = RAW_DIR / "nesql-repository" / "nesql-db.script"
IMAGE_ZIP = RAW_DIR / "nesql-repository" / "image.zip"
PKG_DIR = REPO_ROOT / "packs" / "minecraft" / "gtnh-2.9.2"
ICON_OUT = REPO_ROOT / ".tmp_icons" / "minecraft" / "gtnh-2.9.2"
WIKI_CACHE = REPO_ROOT / ".tmp_icons" / "minecraft" / "_wiki_aspect_cache"

EU_TEXTURE = (
    RAW_DIR
    / "mod-src"
    / "GT5-Unofficial-5.09.54.277"
    / "src"
    / "main"
    / "resources"
    / "assets"
    / "gregtech"
    / "textures"
    / "blocks"
    / "iconsets"
    / "OVERLAY_ENERGY_IN.png"
)

# Explicit authentic image.zip paths for machines whose display names differ from NESQL item titles.
MACHINE_ICON_OVERRIDES: dict[str, str] = {
    "autocrafting-table": "item/avaritiaddons/ExtremeAutoCrafter~0.png",
    "blood-altar": "item/AWWayofTime/Altar~0.png",
    "botania-generating-flora": "item/Botania/specialFlower~0~YORa3DkTNTqXS1dYELmUww==.png",
    "compact-fusion-reactor": "item/gregtech/gt.blockmachines~32019.png",
    "condensate-assembler": "item/gregtech/gt.blockmachines~15476.png",
    "condensate-entangler": "item/gregtech/gt.blockmachines~15760.png",
    "crafting-table": "item/minecraft/crafting_table~0.png",
    "electric-circuit-assembler": "item/gregtech/gt.blockmachines~1180.png",
    "electric-industrial-chisel": "item/gregtech/gt.blockmachines~31778.png",
    "electric-laser-engraver": "item/gregtech/gt.blockmachines~591.png",
    "electric-polarizer": "item/gregtech/gt.blockmachines~551.png",
    "electric-simple-washer": "item/gregtech/gt.blockmachines~31790.png",
    "electric-uu-amplifier": "item/gregtech/gt.blockmachines~471.png",
    "essentia-centrifuge": "item/Thaumcraft/blockTube~2.png",
    "extreme-crafting-table": "item/Avaritia/Dire_Crafting~0.png",
    "fluid-tank": "item/gregtech/gt.blockmachines~130.png",
    "fusion-reactor": "item/gregtech/gt.blockmachines~1193.png",
    "gen-magic": "item/gregtech/gt.blockmachines~1124.png",
    "gen-naquadah": "item/gregtech/gt.blockmachines~1190.png",
    "gen-plasma": "item/gregtech/gt.blockmachines~1196.png",
    "gen-rocket": "item/gregtech/gt.blockmachines~793.png",
    "godforge-exotic": "item/gregtech/gt.blockmachines~15415.png",
    "godforge-molten": "item/gregtech/gt.blockmachines~15413.png",
    "godforge-plasma": "item/gregtech/gt.blockmachines~15414.png",
    "industrial-arc-furnace": "item/gregtech/gt.blockmachines~651.png",
    "industrial-dehydrator": "item/gregtech/gt.blockmachines~995.png",
    "industrial-sifting-machine": "item/gregtech/gt.blockmachines~15542.png",
    "industrial-thermal-centrifuge": "item/gregtech/gt.blockmachines~381.png",
    "infinite-fluid-drilling-rig": "item/gregtech/gt.blockmachines~149.png",
    "isotope-decay-chamber": "item/gregtech/gt.blockmachines~15751.png",
    "large-engraving-laser": "item/gregtech/gt.blockmachines~10930.png",
    "large-processing-factory": "item/gregtech/gt.blockmachines~461.png",
    "large-rocket-engine": "item/gregtech/gt.blockmachines~795.png",
    "mega-blast-furnace": "item/gregtech/gt.blockmachines~12730.png",
    "nanochip-complex": "item/gregtech/gt.blockmachines~9504.png",
    "ore-washing-plant-multi": "item/gregtech/gt.blockmachines~15550.png",
    "runic-matrix": "item/Thaumcraft/blockStoneDevice~2.png",
    "space-assembler": "item/gregtech/gt.blockmachines~14004.png",
    "space-miner": "item/gregtech/gt.blockmachines~14007.png",
    "steam-centrifuge": "item/gregtech/gt.blockmachines~381.png",
    "steam-foundry": "item/gregtech/gt.blockmachines~1000.png",
    "steam-mixer": "item/gregtech/gt.blockmachines~31078.png",
    "steam-ore-washer": "item/gregtech/gt.blockmachines~15550.png",
    "steam-squash-o-matic": "item/gregtech/gt.blockmachines~31078.png",
    "waterline-g1": "item/gregtech/gt.blockmachines~9403.png",
    "waterline-g2": "item/gregtech/gt.blockmachines~9404.png",
    "waterline-g3": "item/gregtech/gt.blockmachines~9405.png",
    "waterline-g4": "item/gregtech/gt.blockmachines~9406.png",
    "waterline-g5": "item/gregtech/gt.blockmachines~9408.png",
    "waterline-g6": "item/gregtech/gt.blockmachines~9409.png",
    "waterline-g7": "item/gregtech/gt.blockmachines~9412.png",
    "waterline-g8": "item/gregtech/gt.blockmachines~9414.png",
    "xl-sc-steam-turbine": "item/gregtech/gt.blockmachines~15526.png",
}

OPTION_ICON_ZIP: dict[str, dict[str, str]] = {
    "heating_coils": {
        "cupronickel": "item/gregtech/gt.blockcasings5~0.png",
        "kanthal": "item/gregtech/gt.blockcasings5~1.png",
        "nichrome": "item/gregtech/gt.blockcasings5~2.png",
        "tpv_alloy": "item/gregtech/gt.blockcasings5~3.png",
        "hss_g": "item/gregtech/gt.blockcasings5~4.png",
        "naquadah": "item/gregtech/gt.blockcasings5~5.png",
        "naquadah_alloy": "item/gregtech/gt.blockcasings5~6.png",
        "electrum_flux": "item/gregtech/gt.blockcasings5~7.png",
        "awakened_draconium": "item/gregtech/gt.blockcasings5~8.png",
        "hss_s": "item/gregtech/gt.blockcasings5~9.png",
        "trinium": "item/gregtech/gt.blockcasings5~10.png",
        "infinity": "item/gregtech/gt.blockcasings5~11.png",
        "hypogen": "item/gregtech/gt.blockcasings5~12.png",
        "eternal": "item/gregtech/gt.blockcasings5~13.png",
    },
    "chemplant_solid_casings": {
        "bronze": "item/miscutils/gtplusplus.blockspecialcasings.2~0.png",
        "steel": "item/gregtech/gt.blockcasings2~0.png",
        "aluminium": "item/miscutils/gtplusplus.blockspecialcasings.2~1.png",
        "stainless": "item/gregtech/gt.blockcasings4~1.png",
        "titanium": "item/gregtech/gt.blockcasings4~2.png",
        "tungstensteel": "item/gregtech/gt.blockcasings4~0.png",
        "laurenium": "item/miscutils/gtplusplus.blockspecialcasings.2~2.png",
        "botmium": "item/miscutils/gtplusplus.blockspecialcasings.2~3.png",
    },
    "chemplant_pipe_casings": {
        "bronze": "item/gregtech/gt.blockcasings2~12.png",
        "steel": "item/gregtech/gt.blockcasings2~13.png",
        "titanium": "item/gregtech/gt.blockcasings2~14.png",
        "tungstensteel": "item/gregtech/gt.blockcasings2~15.png",
    },
}

OPTION_ICON_RES: dict[str, dict[str, str]] = {
    "dtpf_catalysts": {
        "dtcc": "fluid-excited-dtcc",
        "dtpc": "fluid-excited-dtpc",
        "dtrc": "fluid-excited-dtrc",
        "dtec": "fluid-excited-dtec",
        "dtsc": "fluid-excited-dtsc",
    },
    "gf_fuel_types": {
        "dtr": "fluid-dtr",
        "raw_star_matter": "fluid-raw-star-matter",
        "mhd_csm": "fluid-molten-mhdcsm",
    },
}


def png_dims(data: bytes) -> tuple[int, int]:
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Invalid PNG header")
    return struct.unpack(">II", data[16:24])


def write_png_square64(data: bytes, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    w, h = png_dims(data)
    if w == h and 1 <= w <= 64:
        dst.write_bytes(data)
        return
    # Resize/pad transparently to <= 64x64 square PNG via ImageMagick
    tmp = dst.with_suffix(".tmp.png")
    tmp.write_bytes(data)
    try:
        subprocess.run(
            [
                "magick",
                str(tmp),
                "-background",
                "none",
                "-gravity",
                "center",
                "-resize",
                "64x64>",
                "-extent",
                "64x64",
                str(dst),
            ],
            check=True,
            capture_output=True,
        )
    finally:
        tmp.unlink(missing_ok=True)
    w2, h2 = png_dims(dst.read_bytes())
    if w2 != h2 or not (1 <= w2 <= 64):
        raise ValueError(f"Resized PNG failed V-ICON-1 ({w2}x{h2}): {dst}")


def fetch_aspect_png(aspect_name: str) -> bytes | None:
    """Fetch File:Aspect-<Name>.png from GTNH Wiki (cached locally)."""
    WIKI_CACHE.mkdir(parents=True, exist_ok=True)
    cap = aspect_name[:1].upper() + aspect_name[1:].lower()
    cache_file = WIKI_CACHE / f"Aspect-{cap}.png"
    if cache_file.exists() and cache_file.stat().st_size > 24:
        return cache_file.read_bytes()

    url = f"https://wiki.gtnewhorizons.com/wiki/Special:FilePath/Aspect-{cap}.png"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "FactoryPlannerGameDataBot/1.0 (+https://wiki.gtnewhorizons.com/)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = resp.read()
        png_dims(data)
        cache_file.write_bytes(data)
        return data
    except (urllib.error.URLError, ValueError, TimeoutError) as exc:
        print(f"  WARN: failed to fetch {url}: {exc}", file=sys.stderr)
        return None


def main() -> int:
    print("[1/5] Loading NESQL metadata and emitted package entities...")
    nesql = load_nesql(NESQL_SCRIPT)
    reg = ResourceRegistry(nesql)
    zf = zipfile.ZipFile(IMAGE_ZIP, "r")
    zip_set = set(zf.namelist())

    # Build fallback index for items: (mod_clean, name_lower, dmg) & (mod_clean, name_lower)
    by_mod_name_dmg: dict[tuple[str, str, str], str] = {}
    by_mod_name: dict[tuple[str, str], str] = {}
    for p in zip_set:
        if not p.startswith("item/") or p.endswith("/"):
            continue
        parts = p.split("/")
        if len(parts) < 3:
            continue
        mod_clean = parts[1].replace("|", "").lower()
        fname = "/".join(parts[2:])[:-4]
        sub = fname.split("~")
        name_l = sub[0].lower()
        dmg_s = sub[1] if len(sub) > 1 else "0"
        by_mod_name_dmg.setdefault((mod_clean, name_l, dmg_s), p)
        by_mod_name.setdefault((mod_clean, name_l), p)

    emitted_resources: dict[str, dict] = {}
    for fn in sorted(glob.glob(str(PKG_DIR / "resources" / "*.json"))):
        for r in json.loads(Path(fn).read_text(encoding="utf-8"))["resources"]:
            emitted_resources[r["id"]] = r

    machines = json.loads((PKG_DIR / "machines.json").read_text(encoding="utf-8"))["machines"]

    if ICON_OUT.exists():
        shutil.rmtree(ICON_OUT)
    (ICON_OUT / "resources").mkdir(parents=True, exist_ok=True)
    (ICON_OUT / "machines").mkdir(parents=True, exist_ok=True)

    # 2. Map & stage resource icons
    print("[2/5] Staging resource icons from image.zip + mod-src...")
    res_to_zip: dict[str, str] = {}
    for iid, rec in nesql.items.items():
        rid = reg.get_or_register_item(iid)
        if not rid or rid not in emitted_resources or rid in res_to_zip:
            continue
        img, iname, dmg, _loc, mod, _nbt, _unloc = rec
        mod_clean = mod.replace("|", "").lower()
        if img and img in zip_set:
            res_to_zip[rid] = img
        elif (mod_clean, iname.lower(), str(dmg)) in by_mod_name_dmg:
            res_to_zip[rid] = by_mod_name_dmg[(mod_clean, iname.lower(), str(dmg))]
        elif (mod_clean, iname.lower()) in by_mod_name:
            res_to_zip[rid] = by_mod_name[(mod_clean, iname.lower())]

    for fid, rec in nesql.fluids.items():
        rid = reg.get_or_register_fluid(fid)
        if not rid or rid not in emitted_resources or rid in res_to_zip:
            continue
        img = rec[0]
        if img and img in zip_set:
            res_to_zip[rid] = img

    # Special resources
    res_to_zip["mana-botania"] = "item/Botania/manaTablet~0~mZFLkyvTOlC5g8XnyQrpOw==.png"
    res_to_zip["item-turbine-rotor"] = "item/gregtech/gt.metatool.01~174.png"

    staged_res = 0
    for rid, zp in res_to_zip.items():
        if rid in emitted_resources:
            write_png_square64(zf.read(zp), ICON_OUT / "resources" / f"{rid}.png")
            staged_res += 1

    if "eu" in emitted_resources:
        write_png_square64(EU_TEXTURE.read_bytes(), ICON_OUT / "resources" / "eu.png")
        staged_res += 1

    # 3. Fetch & stage Thaumcraft aspect icons (essentia-* and vis-*)
    aspect_rids: list[tuple[str, str]] = []
    for rid, r in emitted_resources.items():
        if rid.startswith("essentia-"):
            aspect_rids.append((rid, rid[len("essentia-"):]))
        elif rid.startswith("vis-"):
            aspect_rids.append((rid, rid[len("vis-"):]))

    print(f"[3/5] Fetching/staging {len(aspect_rids)} Thaumcraft aspect icons from GTNH Wiki...")
    unique_names = sorted({name for _, name in aspect_rids})
    aspect_bytes: dict[str, bytes] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futs = {pool.submit(fetch_aspect_png, n): n for n in unique_names}
        for fut in concurrent.futures.as_completed(futs):
            n = futs[fut]
            data = fut.result()
            if data:
                aspect_bytes[n] = data

    staged_aspects = 0
    missing_aspects: list[str] = []
    for rid, name in aspect_rids:
        if name in aspect_bytes:
            write_png_square64(aspect_bytes[name], ICON_OUT / "resources" / f"{rid}.png")
            staged_res += 1
            staged_aspects += 1
        else:
            missing_aspects.append(rid)

    # 4. Stage machine icons (prioritize GregTech family sprites over other mods)
    print(f"[4/5] Staging {len(machines)} machine icons...")
    gt_mod_prefixes = (
        "item/gregtech/",
        "item/miscutils/",
        "item/bartworks/",
        "item/GoodGenerator/",
        "item/tectech/",
        "item/kubatech/",
        "item/cropsnh/",
    )
    by_loc: dict[str, list[str]] = {}
    for _iid, rec in nesql.items.items():
        img, _iname, _dmg, loc, _mod, _nbt, _unloc = rec
        if img and img in zip_set:
            by_loc.setdefault(loc.strip().lower(), []).append(img)

    def _pick_best(name_keys: list[str], prefer_gt: bool) -> str | None:
        if prefer_gt:
            for k in name_keys:
                for p in by_loc.get(k, ()):
                    if p.startswith(gt_mod_prefixes):
                        return p
        for k in name_keys:
            cands = by_loc.get(k)
            if cands:
                return cands[0]
        return None

    staged_machines = 0
    missing_machines: list[str] = []
    for m in machines:
        mid, name = m["id"], m["name"]
        nl = name.lower()
        zp = MACHINE_ICON_OVERRIDES.get(mid)
        if not zp or zp not in zip_set:
            prefer_gt = mid.startswith(("electric-", "steam-", "gen-", "industrial-", "large-", "mega-", "xl-", "waterline-")) or m.get("profile", "").startswith(("gt_", "cropsnh_"))
            keys = [
                "basic " + nl,
                nl.replace("electric ", "basic "),
                nl,
                nl.replace("steam ", "bronze "),
                nl + " (lv)",
                nl + " i",
                nl + " mk i",
            ]
            zp = _pick_best(keys, prefer_gt=prefer_gt)
        if zp and zp in zip_set:
            write_png_square64(zf.read(zp), ICON_OUT / "machines" / f"{mid}.png")
            staged_machines += 1
        else:
            missing_machines.append(mid)

    # 5. Stage unwaived option_set icons
    print("[5/5] Staging unwaived option_set icons...")
    staged_opts = 0
    for opt_set, mapping in OPTION_ICON_ZIP.items():
        for opt_id, zp in mapping.items():
            write_png_square64(zf.read(zp), ICON_OUT / "options" / opt_set / f"{opt_id}.png")
            staged_opts += 1
    for opt_set, mapping in OPTION_ICON_RES.items():
        for opt_id, rid in mapping.items():
            src = ICON_OUT / "resources" / f"{rid}.png"
            dst = ICON_OUT / "options" / opt_set / f"{opt_id}.png"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            staged_opts += 1

    missing_res = [
        rid for rid in sorted(emitted_resources) if not (ICON_OUT / "resources" / f"{rid}.png").exists()
    ]
    print(
        f"Done! Staged resources={staged_res}/{len(emitted_resources)} (aspects={staged_aspects}), "
        f"machines={staged_machines}/{len(machines)}, options={staged_opts}."
    )
    if missing_res:
        print(f"Missing resources ({len(missing_res)}): {missing_res[:20]}")
    if missing_machines:
        print(f"Missing machines ({len(missing_machines)}): {missing_machines}")
    if missing_aspects:
        print(f"Missing aspects ({len(missing_aspects)}): {missing_aspects}")
    return 0 if not (missing_res or missing_machines) else 1


if __name__ == "__main__":
    raise SystemExit(main())
