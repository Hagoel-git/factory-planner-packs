#!/usr/bin/env python3
"""Download 64x64 Satisfactory icon PNGs into .tmp_icons/ using SFTools public API."""

from __future__ import annotations

import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

API = "https://api.new.satisfactorytools.com"
WIKI_IMAGES = "https://satisfactory.wiki.gg/images"
ICON_HASH_RE = re.compile(r"^[A-Za-z0-9_-]+$")
SIZE = 64
MACHINE_SIZE = 128

REPO_ROOT = Path(__file__).resolve().parents[3]
REPORT_PATH = REPO_ROOT / "converters" / "satisfactory" / "report.json"

BELT_TIER_CLASSES = {
    f"mk{i}": f"Desc_ConveyorBeltMk{i}_C" for i in range(1, 7)
}

WIKI_MACHINE_FILES = {
    "assembler-mk1": "Assembler.png",
    "blender": "Blender.png",
    "constructor-mk1": "Constructor.png",
    "converter": "Converter.png",
    "foundry-mk1": "Foundry.png",
    "fracking-extractor": "Resource_Well_Extractor.png",
    "generator-biomass-automated": "Biomass_Burner.png",
    "generator-coal": "Coal-Powered_Generator.png",
    "generator-fuel": "Fuel-Powered_Generator.png",
    "generator-geo-thermal": "Geothermal_Generator.png",
    "generator-nuclear": "Nuclear_Power_Plant.png",
    "hadron-collider": "Particle_Accelerator.png",
    "manufacturer-mk1": "Manufacturer.png",
    "miner-mk1": "Miner_Mk.1.png",
    "miner-mk2": "Miner_Mk.2.png",
    "miner-mk3": "Miner_Mk.3.png",
    "oil-pump": "Oil_Extractor.png",
    "oil-refinery": "Refinery.png",
    "packager": "Packager.png",
    "quantum-encoder": "Quantum_Encoder.png",
    "resource-sink": "AWESOME_Sink.png",
    "smelter-mk1": "Smelter.png",
    "space-elevator": "Space_Elevator.png",
    "water-pump": "Water_Extractor.png",
}


def build_to_desc(cls: str) -> str:
    return f"Desc_{cls[6:]}" if cls.startswith("Build_") else cls


def write_purity_badge_png(dest: Path, pips: int, rgb: tuple[int, int, int]) -> None:
    """Generate a deterministic 64x64 RGBA PNG badge with 1-3 purity pips using stdlib only."""
    w = h = SIZE
    bg = (28, 32, 38, 220)
    border = (rgb[0], rgb[1], rgb[2], 255)
    centers = {
        1: [(32.0, 32.0)],
        2: [(22.0, 32.0), (42.0, 32.0)],
        3: [(32.0, 21.0), (21.0, 41.0), (43.0, 41.0)],
    }[pips]

    rows = bytearray()
    for y in range(h):
        rows.append(0)  # PNG filter type 0
        for x in range(w):
            dx = abs(x + 0.5 - 32.0)
            dy = abs(y + 0.5 - 32.0)
            # Rounded square distance (half-size 28, corner radius 10)
            qx = max(dx - 18.0, 0.0)
            qy = max(dy - 18.0, 0.0)
            sd = (qx * qx + qy * qy) ** 0.5 - 10.0
            if sd > 1.0:
                rows.extend((0, 0, 0, 0))
                continue
            r, g, b, a = bg
            if sd > -1.5:
                r, g, b, a = border
            else:
                for cx, cy in centers:
                    dist = ((x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2) ** 0.5
                    if dist <= 7.5:
                        t = max(0.0, 1.0 - (dist / 7.5) ** 2)
                        r = min(255, int(rgb[0] + (255 - rgb[0]) * 0.35 * t))
                        g = min(255, int(rgb[1] + (255 - rgb[1]) * 0.35 * t))
                        b = min(255, int(rgb[2] + (255 - rgb[2]) * 0.35 * t))
                        a = 255
                        break
            if sd > 0.0:
                a = int(a * max(0.0, 1.0 - sd))
            rows.extend((r, g, b, a))

    def chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(rows), 9)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(png)


def write_power_icon_png(dest: Path) -> None:
    """Generate a deterministic 64x64 RGBA electric power lightning-bolt PNG using stdlib only."""
    w = h = SIZE
    bg = (28, 32, 38, 228)
    border = (245, 184, 65, 255)
    # Lightning bolt polygon (clockwise, 64x64 space)
    poly = [
        (36.0, 10.0),
        (19.0, 35.0),
        (31.0, 35.0),
        (26.0, 54.0),
        (45.0, 28.0),
        (33.0, 28.0),
    ]

    def inside_poly(px: float, py: float) -> bool:
        inside = False
        n = len(poly)
        j = n - 1
        for i in range(n):
            xi, yi = poly[i]
            xj, yj = poly[j]
            if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / (yj - yi) + xi):
                inside = not inside
            j = i
        return inside

    rows = bytearray()
    for y in range(h):
        rows.append(0)
        for x in range(w):
            dx = abs(x + 0.5 - 32.0)
            dy = abs(y + 0.5 - 32.0)
            qx = max(dx - 18.0, 0.0)
            qy = max(dy - 18.0, 0.0)
            sd = (qx * qx + qy * qy) ** 0.5 - 10.0
            if sd > 1.0:
                rows.extend((0, 0, 0, 0))
                continue
            r, g, b, a = bg
            if sd > -1.5:
                r, g, b, a = border
            else:
                # 2x2 supersampling for crisp anti-aliased bolt edges
                hits = 0
                for sx in (0.25, 0.75):
                    for sy in (0.25, 0.75):
                        if inside_poly(x + sx, y + sy):
                            hits += 1
                if hits > 0:
                    cov = hits / 4.0
                    # Warm gold gradient from top to bottom
                    t = max(0.0, min(1.0, (y - 10.0) / 44.0))
                    br = int(255 - 15 * t)
                    bg_c = int(218 - 48 * t)
                    bb = int(95 - 45 * t)
                    r = int(r * (1.0 - cov) + br * cov)
                    g = int(g * (1.0 - cov) + bg_c * cov)
                    b = int(b * (1.0 - cov) + bb * cov)
                    a = int(a * (1.0 - cov) + 255 * cov)
            if sd > 0.0:
                a = int(a * max(0.0, 1.0 - sd))
            rows.extend((r, g, b, a))

    def chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(rows), 9)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(png)


def install_ui_icons(base_png: Path, out_dir: Path) -> int:
    """Install 64x64 ui/somersloop.png from the cached base Somersloop PNG."""
    dest = out_dir / "ui" / "somersloop.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(base_png, dest)
    return 1


def generate_local_option_badges(out_dir: Path) -> int:
    """Generate deterministic node_purity badges, synthetic power icon, and ui/somersloop.png."""
    purity_specs = {
        "impure": (1, (224, 128, 56)),
        "normal": (2, (90, 195, 225)),
        "pure": (3, (195, 110, 245)),
    }
    for key, (pips, rgb) in purity_specs.items():
        write_purity_badge_png(out_dir / "options" / "node_purity" / f"{key}.png", pips, rgb)
    write_power_icon_png(out_dir / "resources" / "power.png")
    count = len(purity_specs) + 1
    sloop_base = out_dir.parent / "_somersloop_base.png"
    if sloop_base.exists() and sloop_base.stat().st_size > 0:
        count += install_ui_icons(sloop_base, out_dir)
    return count


def fetch_json(url: str) -> object:
    req = urllib.request.Request(url, headers={"User-Agent": "factory-planner-packs/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def png_dimensions(path: Path) -> tuple[int, int] | None:
    if not path.exists() or path.stat().st_size < 24:
        return None
    hdr = path.read_bytes()[:24]
    if hdr[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", hdr[16:24])


def fetch_machine_icons_128_from_wiki(out_dir: Path) -> None:
    """Download high-res machine PNGs from satisfactory.wiki.gg and downscale to 128x128."""
    if not shutil.which("magick"):
        raise RuntimeError("ImageMagick 'magick' is required to resize machine icons to 128x128")
    machines_dir = out_dir / "machines"
    machines_dir.mkdir(parents=True, exist_ok=True)

    failed: list[tuple[str, str]] = []
    downloaded = 0
    skipped = 0

    for mid, filename in sorted(WIKI_MACHINE_FILES.items()):
        dest = machines_dir / f"{mid}.png"
        if png_dimensions(dest) == (MACHINE_SIZE, MACHINE_SIZE):
            skipped += 1
            continue
        url = f"{WIKI_IMAGES}/{urllib.parse.quote(filename)}"
        last_err = None
        for attempt in range(4):
            if attempt > 0:
                time.sleep(2.0 * attempt)
            try:
                with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
                    tmp_path = Path(tf.name)
                try:
                    subprocess.run(
                        ["curl", "-fsSL", "-o", str(tmp_path), url],
                        check=True,
                        capture_output=True,
                    )
                    subprocess.run(
                        [
                            "magick",
                            str(tmp_path),
                            "-resize", f"{MACHINE_SIZE}x{MACHINE_SIZE}",
                            "-gravity", "center",
                            "-background", "none",
                            "-extent", f"{MACHINE_SIZE}x{MACHINE_SIZE}",
                            "-strip",
                            str(dest),
                        ],
                        check=True,
                        capture_output=True,
                    )
                finally:
                    tmp_path.unlink(missing_ok=True)
                downloaded += 1
                last_err = None
                time.sleep(0.8)
                break
            except subprocess.CalledProcessError as exc:
                err = (exc.stderr or b"").decode("utf-8", errors="replace").strip()
                last_err = f"{url}: {err or exc}"
        if last_err:
            failed.append((mid, last_err))

    print(
        f"Machine icons {MACHINE_SIZE}x{MACHINE_SIZE}: "
        f"{downloaded} downloaded, {skipped} already {MACHINE_SIZE}x{MACHINE_SIZE}, {len(failed)} failed."
    )
    if failed:
        for mid, err in failed:
            print(f"  FAILED {mid}: {err}")
        raise SystemExit(1)


def main() -> None:
    report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    pkg_ver = report["data_version"]
    out_dir = REPO_ROOT / ".tmp_icons" / "satisfactory" / pkg_ver

    badges = generate_local_option_badges(out_dir)
    if "--badges-only" in sys.argv:
        print(f"Generated {badges} local option/UI PNGs into {out_dir}.")
        return
    if "--machines-128" in sys.argv:
        fetch_machine_icons_128_from_wiki(out_dir)
        return

    versions = fetch_json(f"{API}/v1/versions")
    assert isinstance(versions, list)
    version = next(
        v
        for v in versions
        if v.get("official") and not v.get("ficsmas") and not v.get("experimental")
    )
    doc = fetch_json(f"{API}/{version['dataPath']}")
    assert isinstance(doc, dict)
    data = doc["data"]

    items_by_cls = data.get("items", {})
    buildings_by_cls = data.get("buildings", {})

    targets: list[tuple[str, Path]] = []
    missing_hashes: list[str] = []

    def queue_icon(icon_hash: object, dest: Path, label: str) -> None:
        if isinstance(icon_hash, str) and ICON_HASH_RE.match(icon_hash):
            targets.append((icon_hash, dest))
        else:
            missing_hashes.append(label)

    # Resources
    for rid, cls in sorted(report["icon_class_map"]["resources"].items()):
        entry = items_by_cls.get(cls) or buildings_by_cls.get(cls) or {}
        queue_icon(entry.get("icon"), out_dir / "resources" / f"{rid}.png", f"resource:{rid} ({cls})")

    # Synthetic power resource icon is generated locally in generate_local_option_badges()

    # Machines (SFTools keys buildings by Desc_*_C)
    for mid, cls in sorted(report["icon_class_map"]["machines"].items()):
        dcls = build_to_desc(cls)
        entry = buildings_by_cls.get(dcls) or buildings_by_cls.get(cls) or items_by_cls.get(cls) or {}
        queue_icon(entry.get("icon"), out_dir / "machines" / f"{mid}.png", f"machine:{mid} ({dcls})")

    # Belt tier option icons
    for key, cls in sorted(BELT_TIER_CLASSES.items()):
        entry = buildings_by_cls.get(cls) or {}
        queue_icon(entry.get("icon"), out_dir / "options" / "belt_tiers" / f"{key}.png", f"option:belt_tiers/{key} ({cls})")

    # UI Somersloop icon (Desc_WAT1_C) stored outside <pkg_ver>/ and copied to ui/somersloop.png
    sloop_base = out_dir.parent / "_somersloop_base.png"
    sloop_entry = items_by_cls.get("Desc_WAT1_C") or {}
    queue_icon(sloop_entry.get("icon"), sloop_base, "ui:somersloop (Desc_WAT1_C)")

    def download(item: tuple[str, Path]) -> tuple[Path, str | None]:
        icon_hash, dest = item
        if dest.exists() and dest.stat().st_size > 0:
            return dest, None
        dest.parent.mkdir(parents=True, exist_ok=True)
        url = f"{API}/data/images/{SIZE}/{icon_hash}.png"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "factory-planner-packs/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                dest.write_bytes(resp.read())
            return dest, None
        except (urllib.error.URLError, TimeoutError) as exc:
            return dest, f"{url}: {exc}"

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(download, targets))

    failed = [(str(p), err) for p, err in results if err]
    print(
        f"SFTools version={version.get('version')} dataPath={version.get('dataPath')}\n"
        f"Queued {len(targets)} icons ({len(missing_hashes)} missing hashes, {len(failed)} download errors)."
    )
    if missing_hashes:
        print("Missing hashes:", missing_hashes)
    if failed:
        print("Download errors:", failed[:10])
        raise SystemExit(1)

    if sloop_base.exists() and sloop_base.stat().st_size > 0:
        install_ui_icons(sloop_base, out_dir)


if __name__ == "__main__":
    main()
