#!/usr/bin/env python3
"""Stage authentic GTNH 2.9.3 <= 64x64 square PNG icons into .tmp_icons/minecraft/gtnh-2.9.3/.

Sources (zero fabricated placeholder icons):
  1. raw/minecraft/GTNH-2.9.3/nesql-repository/image.zip (64x64 native game sprites)
  2. raw/minecraft/GTNH-2.9.3/mod-src/ (authentic GT5u textures, e.g. OVERLAY_ENERGY_IN.png)
  3. https://wiki.gtnewhorizons.com/wiki/Special:FilePath/Aspect-<Name>.png (Thaumcraft aspects, D61)
     cached under .tmp_icons/minecraft/_wiki_aspect_cache/ so reruns work offline.

Also stages dynamic per-tier machine icons (`machines/<id>_<opt>.png`) for all profiles
with `icon_param` (`voltage_tier`, `generator_tier`, `steam_tier`, `cm_tier`, `fusion_mk`,
`compact_mk`, `drill_mk`, `oil_drill_mk`, `void_miner_mk`, `se_assembler_tier`, `se_miner_tier`).
"""
from __future__ import annotations

import concurrent.futures
import glob
import io
import json
import re
import shutil
import struct
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[3]
MC_DIR = REPO_ROOT / "converters" / "minecraft"
sys.path.insert(0, str(MC_DIR))

from convert.ids import ResourceRegistry  # noqa: E402
from convert.nesql import load_nesql  # noqa: E402

RAW_DIR = REPO_ROOT / "raw" / "minecraft" / "GTNH-2.9.3"
NESQL_SCRIPT = RAW_DIR / "nesql-repository" / "nesql-db.script"
IMAGE_ZIP = RAW_DIR / "nesql-repository" / "image.zip"
PKG_DIR = REPO_ROOT / "packs" / "minecraft" / "gtnh-2.9.3"
ICON_OUT = REPO_ROOT / ".tmp_icons" / "minecraft" / "gtnh-2.9.3"
WIKI_CACHE = REPO_ROOT / ".tmp_icons" / "minecraft" / "_wiki_aspect_cache"

EU_TEXTURE = (
    RAW_DIR
    / "mod-src"
    / "GT5-Unofficial-5.09.54.279"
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

TIER_KEYS = [
    "ulv", "lv", "mv", "hv", "ev", "iv", "luv", "zpm", "uv",
    "uhv", "uev", "uiv", "umv", "uxv", "max",
]

# Explicit authentic image.zip paths for machines whose display names differ from NESQL item titles
# or could collide with non-GT mods (e.g. Witchery Distillery, Railcraft Steam Oven, IC2 Geothermal).
MACHINE_ICON_OVERRIDES: dict[str, str] = {
    "alchemic-chemistry-set": "item/AWWayofTime/blockWritingTable~0.png",
    "alveary": "item/Forestry/alveary~0.png",
    "apiary": "item/Forestry/apiculture~0.png",
    "autocrafting-table": "item/avaritiaddons/ExtremeAutoCrafter~0.png",
    "blood-altar": "item/AWWayofTime/Altar~0.png",
    "blood-binding-ritual": "item/AWWayofTime/masterStone~0.png",
    "botania-dandelifeon": "item/Botania/specialFlower~0~tZ-PZugoPY2Gfg4VGn2mnQ==.png",
    "botania-daybloom": "item/Botania/specialFlower~0~N2t8qhESNTmbmB1Wgh7vgA==.png",
    "botania-elven-portal": "item/Botania/alfheimPortal~0.png",
    "botania-endoflame": "item/Botania/specialFlower~0~YORa3DkTNTqXS1dYELmUww==.png",
    "botania-entropinnyum": "item/Botania/specialFlower~0~lQYvNgDDO3abHgjBSbr8dw==.png",
    "botania-gourmaryllis": "item/Botania/specialFlower~0~DT9qXi35M1aisobWGK0esg==.png",
    "botania-hydroangeas": "item/Botania/specialFlower~0~cJexmuU4PBiXVXpHUEjLvQ==.png",
    "botania-kekimurus": "item/Botania/specialFlower~0~kGzkHxbUP2iq8nVW7OkGYQ==.png",
    "botania-mana-fluxfield": "item/Botania/rfGenerator~0.png",
    "botania-mana-pool": "item/Botania/pool~0.png",
    "botania-munchdew": "item/Botania/specialFlower~0~RYK_97FXNGmTxUuJCiYWqw==.png",
    "botania-narslimmus": "item/Botania/specialFlower~0~oFyZX3uAPAiLw3Pcen4qXg==.png",
    "botania-nightshade": "item/Botania/specialFlower~0~hziQcoduPt6JpvbK2rbVqA==.png",
    "botania-petal-apothecary": "item/Botania/altar~0.png",
    "botania-pure-daisy": "item/Botania/specialFlower~0~BVmnjzvOML-Ap_zxeMIMOw==.png",
    "botania-rafflowsia": "item/Botania/specialFlower~0~FZBdcRUbOqOcWjol9kBW-A==.png",
    "botania-rosa-arcana": "item/Botania/specialFlower~0~DA0qqhVaMJqBmKd49qLBNg==.png",
    "botania-runic-altar": "item/Botania/runeAltar~0.png",
    "botania-spectrolus": "item/Botania/specialFlower~0~JkFwSVcMMT2VmRM_GsD7bA==.png",
    "botania-terra-plate": "item/Botania/terraPlate~0.png",
    "botania-thermalily": "item/Botania/specialFlower~0~8LrBe3WSNByY4BzuhnDy6Q==.png",
    "compact-fusion-reactor": "item/gregtech/gt.blockmachines~32019.png",
    "condensate-assembler": "item/gregtech/gt.blockmachines~15476.png",
    "condensate-entangler": "item/gregtech/gt.blockmachines~15760.png",
    "crafting-table": "item/minecraft/crafting_table~0.png",
    "electric-circuit-assembler": "item/gregtech/gt.blockmachines~1180.png",
    "electric-distillery": "item/gregtech/gt.blockmachines~531.png",
    "electric-industrial-chisel": "item/gregtech/gt.blockmachines~31066.png",
    "electric-laser-engraver": "item/gregtech/gt.blockmachines~591.png",
    "electric-polarizer": "item/gregtech/gt.blockmachines~551.png",
    "electric-simple-washer": "item/gregtech/gt.blockmachines~31017.png",
    "electric-uu-amplifier": "item/gregtech/gt.blockmachines~471.png",
    "essentia-centrifuge": "item/Thaumcraft/blockTube~2.png",
    "extreme-crafting-table": "item/Avaritia/Dire_Crafting~0.png",
    "fluid-drilling-rig": "item/gregtech/gt.blockmachines~1157.png",
    "fluid-tank": "item/gregtech/gt.blockmachines~130.png",
    "fusion-reactor": "item/gregtech/gt.blockmachines~1193.png",
    "gen-acid": "item/gregtech/gt.blockmachines~12793.png",
    "gen-diesel": "item/gregtech/gt.blockmachines~1110.png",
    "gen-gas": "item/gregtech/gt.blockmachines~1115.png",
    "gen-geothermal": "item/gregtech/gt.blockmachines~830.png",
    "gen-magic": "item/gregtech/gt.blockmachines~1123.png",
    "gen-naquadah": "item/gregtech/gt.blockmachines~1190.png",
    "gen-plasma": "item/gregtech/gt.blockmachines~1196.png",
    "gen-rocket": "item/gregtech/gt.blockmachines~793.png",
    "gen-rtg": "item/gregtech/gt.blockmachines~869.png",
    "godforge-smelting": "item/gregtech/gt.blockmachines~15412.png",
    "industrial-apiary": "item/gregtech/gt.blockmachines~9399.png",
    "mega-apiary": "item/gregtech/gt.blockmachines~14202.png",
    "gen-semifluid": "item/gregtech/gt.blockmachines~837.png",
    "gen-steam": "item/gregtech/gt.blockmachines~1120.png",
    "godforge-exotic": "item/gregtech/gt.blockmachines~15415.png",
    "godforge-molten": "item/gregtech/gt.blockmachines~15413.png",
    "godforge-plasma": "item/gregtech/gt.blockmachines~15414.png",
    "industrial-arc-furnace": "item/gregtech/gt.blockmachines~651.png",
    "industrial-dehydrator": "item/gregtech/gt.blockmachines~995.png",
    "industrial-sifting-machine": "item/gregtech/gt.blockmachines~15542.png",
    "industrial-thermal-centrifuge": "item/gregtech/gt.blockmachines~381.png",
    "infinite-fluid-drilling-rig": "item/gregtech/gt.blockmachines~148.png",
    "isotope-decay-chamber": "item/gregtech/gt.blockmachines~15751.png",
    "large-engraving-laser": "item/gregtech/gt.blockmachines~10930.png",
    "large-processing-factory": "item/gregtech/gt.blockmachines~461.png",
    "large-rocket-engine": "item/gregtech/gt.blockmachines~795.png",
    "lava-boiler": "item/gregtech/gt.blockmachines~102.png",
    "mega-blast-furnace": "item/gregtech/gt.blockmachines~12730.png",
    "nanochip-complex": "item/gregtech/gt.blockmachines~9504.png",
    "ore-drilling-plant": "item/gregtech/gt.blockmachines~1158.png",
    "ore-washing-plant-multi": "item/gregtech/gt.blockmachines~15550.png",
    "railcraft-liquid-boiler": "item/Railcraft/machine.beta~6.png",
    "railcraft-solid-boiler": "item/Railcraft/machine.beta~5.png",
    "runic-matrix": "item/Thaumcraft/blockStoneDevice~2.png",
    "small-coal-boiler": "item/gregtech/gt.blockmachines~100.png",
    "solar-boiler": "item/gregtech/gt.blockmachines~105.png",
    "space-assembler": "item/gregtech/gt.blockmachines~14004.png",
    "space-miner": "item/gregtech/gt.blockmachines~14007.png",
    "space-pump": "item/gregtech/gt.blockmachines~14010.png",
    "steam-centrifuge": "item/gregtech/gt.blockmachines~31080.png",
    "steam-foundry": "item/gregtech/gt.blockmachines~31086.png",
    "steam-mixer": "item/gregtech/gt.blockmachines~31084.png",
    "steam-ore-washer": "item/gregtech/gt.blockmachines~31082.png",
    "steam-oven": "item/gregtech/gt.blockmachines~31087.png",
    "steam-squash-o-matic": "item/gregtech/gt.blockmachines~31078.png",
    "void-miner": "item/gregtech/gt.blockmachines~12741.png",
    "waterline-g1": "item/gregtech/gt.blockmachines~9403.png",
    "waterline-g2": "item/gregtech/gt.blockmachines~9404.png",
    "waterline-g3": "item/gregtech/gt.blockmachines~9405.png",
    "waterline-g4": "item/gregtech/gt.blockmachines~9406.png",
    "waterline-g5": "item/gregtech/gt.blockmachines~9408.png",
    "waterline-g6": "item/gregtech/gt.blockmachines~9409.png",
    "waterline-g7": "item/gregtech/gt.blockmachines~9412.png",
    "waterline-g8": "item/gregtech/gt.blockmachines~9414.png",
    "witchery-oven": "item/witchery/witchesovenidle~0.png",
    "xl-sc-steam-turbine": "item/gregtech/gt.blockmachines~15526.png",
}

# Mapping from machine ID -> (NESQL unloc family prefix, tier_offset)
# where option tier index = raw_tier + tier_offset (0=ulv, 1=lv, ..., 14=max).
TIERED_UNLOC_FAMILY: dict[str, tuple[str, int]] = {
    "crop-manager": ("gt.blockmachines.basicmachine.cropmanager", 0),
    "electric-alloy-smelter": ("gt.blockmachines.basicmachine.alloysmelter", 0),
    "electric-arc-furnace": ("gt.blockmachines.basicmachine.arcfurnace", 0),
    "electric-assembler": ("gt.blockmachines.basicmachine.assembler", 0),
    "electric-autoclave": ("gt.blockmachines.basicmachine.autoclave", 0),
    "electric-bender": ("gt.blockmachines.basicmachine.bender", 0),
    "electric-brewery": ("gt.blockmachines.basicmachine.brewery", 0),
    "electric-canner": ("gt.blockmachines.basicmachine.canner", 0),
    "electric-centrifuge": ("gt.blockmachines.basicmachine.centrifuge", 0),
    "electric-chemical-bath": ("gt.blockmachines.basicmachine.chemicalbath", 0),
    "electric-chemical-reactor": ("gt.blockmachines.basicmachine.chemicalreactor", 0),
    "electric-circuit-assembler": ("gt.blockmachines.basicmachine.circuitassembler", 0),
    "electric-compressor": ("gt.blockmachines.basicmachine.compressor", 0),
    "electric-cutting-machine": ("gt.blockmachines.basicmachine.cutter", 0),
    "electric-distillery": ("gt.blockmachines.basicmachine.distillery", 0),
    "electric-electrolyzer": ("gt.blockmachines.basicmachine.electrolyzer", 0),
    "electric-em-separator": ("gt.blockmachines.basicmachine.electromagneticseparator", 0),
    "electric-extractor": ("gt.blockmachines.basicmachine.extractor", 0),
    "electric-extruder": ("gt.blockmachines.basicmachine.extruder", 0),
    "electric-fermenter": ("gt.blockmachines.basicmachine.fermenter", 0),
    "electric-fluid-canner": ("gt.blockmachines.basicmachine.fluidcanner", 0),
    "electric-fluid-extractor": ("gt.blockmachines.basicmachine.fluidextractor", 0),
    "electric-fluid-heater": ("gt.blockmachines.basicmachine.fluidheater", 0),
    "electric-fluid-solidifier": ("gt.blockmachines.basicmachine.fluidsolidifier", 0),
    "electric-forge-hammer": ("gt.blockmachines.basicmachine.hammer", 0),
    "electric-forming-press": ("gt.blockmachines.basicmachine.press", 0),
    "electric-furnace": ("gt.blockmachines.basicmachine.e_furnace", 0),
    "electric-industrial-chisel": ("gt.blockmachines.chisel", 0),
    "electric-laser-engraver": ("gt.blockmachines.basicmachine.laserengraver", 0),
    "electric-lathe": ("gt.blockmachines.basicmachine.lathe", 0),
    "electric-macerator": ("gt.blockmachines.basicmachine.macerator", 0),
    "electric-mass-fabricator": ("gt.blockmachines.basicmachine.massfab", 0),
    "electric-mixer": ("gt.blockmachines.basicmachine.mixer", 0),
    "electric-ore-washer": ("gt.blockmachines.basicmachine.orewasher", 0),
    "electric-packager": ("gt.blockmachines.basicmachine.boxinator", 0),
    "electric-polarizer": ("gt.blockmachines.basicmachine.polarizer", 0),
    "electric-printer": ("gt.blockmachines.basicmachine.printer", 0),
    "electric-replicator": ("gt.blockmachines.basicmachine.replicator", 0),
    "electric-rock-breaker": ("gt.blockmachines.basicmachine.rockbreaker", 0),
    "electric-scanner": ("gt.blockmachines.basicmachine.scanner", 0),
    "electric-sifter": ("gt.blockmachines.basicmachine.sifter", 0),
    "electric-simple-washer": ("gt.blockmachines.simplewasher.01", 0),
    "electric-thermal-centrifuge": ("gt.blockmachines.basicmachine.thermalcentrifuge", 0),
    "electric-unpackager": ("gt.blockmachines.basicmachine.unboxinator", 0),
    "electric-uu-amplifier": ("gt.blockmachines.basicmachine.amplifab", 0),
    "electric-wiremill": ("gt.blockmachines.basicmachine.wiremill", 0),
    "gen-diesel": ("gt.blockmachines.basicgenerator.diesel", 0),
    "gen-gas": ("gt.blockmachines.basicgenerator.gasturbine", 0),
    "gen-geothermal": ("gt.blockmachines.advancedgenerator.geothermalfuel", 0),
    "gen-magic": ("gt.blockmachines.basicgenerator.magicenergyconverter", 0),
    "gen-naquadah": ("gt.blockmachines.basicgenerator.naquadah", 0),
    "gen-plasma": ("gt.blockmachines.basicgenerator.plasmagenerator", -1),
    "gen-rocket": ("gt.blockmachines.advancedgenerator.rocketfuel", 3),
    "gen-semifluid": ("gt.blockmachines.basicgenerator.semifluid", 0),
    "gen-steam": ("gt.blockmachines.basicgenerator.steamturbine", 0),
}

# Explicit dynamic variant maps (machine_id -> {option_key: image.zip path})
# for Steam Bronze/HP, Fusion/Compact Fusion, Drills, Void Miner, Space Modules, Bio Lab, Acid Gen, Dehydrator
EXPLICIT_MACHINE_VARIANTS: dict[str, dict[str, str]] = {
    "small-coal-boiler": {
        "bronze": "item/gregtech/gt.blockmachines~100.png",
        "steel": "item/gregtech/gt.blockmachines~101.png",
    },
    "solar-boiler": {
        "bronze": "item/gregtech/gt.blockmachines~105.png",
        "steel": "item/gregtech/gt.blockmachines~114.png",
    },
    "steam-furnace": {
        "bronze": "item/gregtech/gt.blockmachines~103.png",
        "steel": "item/gregtech/gt.blockmachines~104.png",
    },
    "steam-macerator": {
        "bronze": "item/gregtech/gt.blockmachines~106.png",
        "steel": "item/gregtech/gt.blockmachines~107.png",
    },
    "steam-extractor": {
        "bronze": "item/gregtech/gt.blockmachines~109.png",
        "steel": "item/gregtech/gt.blockmachines~110.png",
    },
    "steam-forge-hammer": {
        "bronze": "item/gregtech/gt.blockmachines~112.png",
        "steel": "item/gregtech/gt.blockmachines~113.png",
    },
    "steam-compressor": {
        "bronze": "item/gregtech/gt.blockmachines~115.png",
        "steel": "item/gregtech/gt.blockmachines~116.png",
    },
    "steam-alloy-smelter": {
        "bronze": "item/gregtech/gt.blockmachines~118.png",
        "steel": "item/gregtech/gt.blockmachines~119.png",
    },
    "electric-bio-lab": {
        "hv": "item/gregtech/gt.blockmachines~12699.png",
        "ev": "item/gregtech/gt.blockmachines~12700.png",
        "iv": "item/gregtech/gt.blockmachines~12701.png",
        "luv": "item/gregtech/gt.blockmachines~12702.png",
        "zpm": "item/gregtech/gt.blockmachines~12703.png",
    },
    "electric-chemical-dehydrator": {
        "mv": "item/gregtech/gt.blockmachines~911.png",
        "hv": "item/gregtech/gt.blockmachines~912.png",
        "ev": "item/gregtech/gt.blockmachines~813.png",
        "iv": "item/gregtech/gt.blockmachines~814.png",
        "luv": "item/gregtech/gt.blockmachines~815.png",
        "zpm": "item/gregtech/gt.blockmachines~816.png",
    },
    "gen-acid": {
        "lv": "item/gregtech/gt.blockmachines~12793.png",
        "mv": "item/gregtech/gt.blockmachines~12726.png",
        "hv": "item/gregtech/gt.blockmachines~12727.png",
        "ev": "item/gregtech/gt.blockmachines~12728.png",
    },
    "fusion-reactor": {
        "mk1": "item/gregtech/gt.blockmachines~1193.png",
        "mk2": "item/gregtech/gt.blockmachines~1194.png",
        "mk3": "item/gregtech/gt.blockmachines~1195.png",
        "mk4": "item/gregtech/gt.blockmachines~965.png",
        "mk5": "item/gregtech/gt.blockmachines~975.png",
    },
    "compact-fusion-reactor": {
        "mk1": "item/gregtech/gt.blockmachines~32019.png",
        "mk2": "item/gregtech/gt.blockmachines~32020.png",
        "mk3": "item/gregtech/gt.blockmachines~32021.png",
        "mk4": "item/gregtech/gt.blockmachines~32022.png",
        "mk5": "item/gregtech/gt.blockmachines~32023.png",
    },
    "ore-drilling-plant": {
        "mk1": "item/gregtech/gt.blockmachines~1158.png",
        "mk2": "item/gregtech/gt.blockmachines~1177.png",
        "mk3": "item/gregtech/gt.blockmachines~1178.png",
        "mk4": "item/gregtech/gt.blockmachines~1179.png",
    },
    "fluid-drilling-rig": {
        "mk1": "item/gregtech/gt.blockmachines~1157.png",
        "mk2": "item/gregtech/gt.blockmachines~141.png",
        "mk3": "item/gregtech/gt.blockmachines~142.png",
        "mk4": "item/gregtech/gt.blockmachines~149.png",
    },
    "void-miner": {
        "mk1": "item/gregtech/gt.blockmachines~12741.png",
        "mk2": "item/gregtech/gt.blockmachines~12740.png",
        "mk3": "item/gregtech/gt.blockmachines~12739.png",
    },
    "space-assembler": {
        "mk1": "item/gregtech/gt.blockmachines~14004.png",
        "mk2": "item/gregtech/gt.blockmachines~14005.png",
        "mk3": "item/gregtech/gt.blockmachines~14006.png",
    },
    "space-miner": {
        "mk1": "item/gregtech/gt.blockmachines~14007.png",
        "mk2": "item/gregtech/gt.blockmachines~14008.png",
        "mk3": "item/gregtech/gt.blockmachines~14009.png",
    },
    "space-pump": {
        "mk1": "item/gregtech/gt.blockmachines~14010.png",
        "mk2": "item/gregtech/gt.blockmachines~14011.png",
        "mk3": "item/gregtech/gt.blockmachines~14014.png",
    },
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
    emitted_machine_ids = {m["id"] for m in machines}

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
    for rid in emitted_resources:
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

    # 4. Stage machine icons + per-tier dynamic variants (`machines/<id>_<opt>.png`)
    print(f"[4/5] Staging {len(machines)} machine icons + dynamic per-tier variants...")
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
    unloc_tiers: dict[str, dict[int, str]] = {}
    for _iid, rec in nesql.items.items():
        img, iname, _dmg, loc, _mod, _nbt, unloc = rec
        if img and img in zip_set:
            by_loc.setdefault(loc.strip().lower(), []).append(img)
            if iname == "gt.blockmachines":
                m_tier = re.search(r"^([a-z0-9_.]+)\.tier\.(\d+)$", unloc.lower())
                if m_tier:
                    unloc_tiers.setdefault(m_tier.group(1), {})[int(m_tier.group(2))] = img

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
    non_gt_warnings: list[tuple[str, str]] = []
    for m in machines:
        mid, name = m["id"], m["name"]
        nl = name.lower()
        prefer_gt = (
            mid.startswith(("electric-", "steam-", "gen-", "industrial-", "large-", "mega-", "xl-", "waterline-"))
            or m.get("profile", "").startswith(("gt_", "cropsnh_"))
        )
        zp = MACHINE_ICON_OVERRIDES.get(mid)
        if not zp or zp not in zip_set:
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
            if prefer_gt and mid != "ic2-nuclear-reactor" and not zp.startswith(gt_mod_prefixes):
                non_gt_warnings.append((mid, zp))
        else:
            missing_machines.append(mid)

    # Stage dynamic per-tier machine icon variants (`machines/<mid>_<opt>.png`)
    staged_variants = 0
    for mid, (fam_prefix, tier_offset) in sorted(TIERED_UNLOC_FAMILY.items()):
        if mid not in emitted_machine_ids:
            continue
        tmap = unloc_tiers.get(fam_prefix, {})
        for raw_t, zp in sorted(tmap.items()):
            eff_t = raw_t + tier_offset
            if 0 <= eff_t < len(TIER_KEYS) and zp in zip_set:
                opt_key = TIER_KEYS[eff_t]
                write_png_square64(zf.read(zp), ICON_OUT / "machines" / f"{mid}_{opt_key}.png")
                staged_variants += 1

    for mid, vmap in sorted(EXPLICIT_MACHINE_VARIANTS.items()):
        if mid not in emitted_machine_ids:
            continue
        for opt_key, zp in sorted(vmap.items()):
            if zp in zip_set:
                write_png_square64(zf.read(zp), ICON_OUT / "machines" / f"{mid}_{opt_key}.png")
                staged_variants += 1

    # Stage authentic Bronze/Steel variants for Steam multiblocks & bronze-only Steam machines
    # by swapping Bronze Plated Bricks casing pixels with Solid Steel Machine Casing pixels.
    bronze_casing_zp = "item/gregtech/gt.blockcasings~10.png"
    steel_casing_zp = "item/gregtech/gt.blockcasings2~0.png"
    if bronze_casing_zp in zip_set and steel_casing_zp in zip_set:
        bronze_casing_im = Image.open(io.BytesIO(zf.read(bronze_casing_zp))).convert("RGBA")
        steel_casing_im = Image.open(io.BytesIO(zf.read(steel_casing_zp))).convert("RGBA")
        steam_multi_icons: dict[str, str] = {
            "steam-grinder": "item/gregtech/gt.blockmachines~31041.png",
            "steam-squash-o-matic": "item/gregtech/gt.blockmachines~31078.png",
            "steam-separator": "item/gregtech/gt.blockmachines~31080.png",
            "steam-centrifuge": "item/gregtech/gt.blockmachines~31080.png",
            "steam-purifier": "item/gregtech/gt.blockmachines~31082.png",
            "steam-ore-washer": "item/gregtech/gt.blockmachines~31082.png",
            "steam-presser": "item/gregtech/gt.blockmachines~31083.png",
            "steam-blender": "item/gregtech/gt.blockmachines~31084.png",
            "steam-mixer": "item/gregtech/gt.blockmachines~31084.png",
            "steam-foundry": "item/gregtech/gt.blockmachines~31086.png",
            "steam-oven": "item/gregtech/gt.blockmachines~31087.png",
        }
        for mid, zp in sorted(steam_multi_icons.items()):
            if mid not in emitted_machine_ids or zp not in zip_set:
                continue
            raw_bronze = zf.read(zp)
            write_png_square64(raw_bronze, ICON_OUT / "machines" / f"{mid}_bronze.png")
            staged_variants += 1
            im = Image.open(io.BytesIO(raw_bronze)).convert("RGBA")
            w, h = im.size
            b_im = bronze_casing_im.resize((w, h), Image.NEAREST)
            s_im = steel_casing_im.resize((w, h), Image.NEAREST)
            px, bp, sp = im.load(), b_im.load(), s_im.load()
            out_im = im.copy()
            op = out_im.load()
            for yy in range(h):
                for xx in range(w):
                    r, g, b, a = px[xx, yy]
                    if a == 0:
                        continue
                    br, bg, bb, ba = bp[xx, yy]
                    if ba > 0 and (abs(r - br) + abs(g - bg) + abs(b - bb)) <= 20:
                        op[xx, yy] = sp[xx, yy]
            buf = io.BytesIO()
            out_im.save(buf, format="PNG")
            write_png_square64(buf.getvalue(), ICON_OUT / "machines" / f"{mid}_steel.png")
            staged_variants += 1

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
        f"machines={staged_machines}/{len(machines)} (+{staged_variants} dynamic tier variants), "
        f"options={staged_opts}."
    )
    if non_gt_warnings:
        print(f"WARN: GT machines with non-GT icons ({len(non_gt_warnings)}): {non_gt_warnings}")
    if missing_res:
        print(f"Missing resources ({len(missing_res)}): {missing_res[:20]}")
    if missing_machines:
        print(f"Missing machines ({len(missing_machines)}): {missing_machines}")
    if missing_aspects:
        print(f"Missing aspects ({len(missing_aspects)}): {missing_aspects}")
    return 0 if not (missing_res or missing_machines or non_gt_warnings) else 1


if __name__ == "__main__":
    raise SystemExit(main())
