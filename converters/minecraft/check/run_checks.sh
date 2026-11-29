#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$REPO_ROOT"

mkdir -p check_out

echo "=== [1/3] Layer A: Data Round-Trip Check ==="
python3 converters/minecraft/check/check_data.py

echo "=== [2/3] Layer B: Generate Base-Tier Oracle Cases ==="
python3 converters/minecraft/check/gen_base_cases.py

echo "=== [3/3] Layer B: Evaluate Cases with gamedata_tool ==="
set +e
gamedata_tool eval packs/minecraft/gtnh-2.9.2 --cases check_out/cases_base --json > check_out/eval_base.json
EVAL_RC=$?
set -e

python3 - <<'PY'
import json
from collections import defaultdict
from pathlib import Path

eval_path = Path("check_out/eval_base.json")
meta_path = Path("check_out/cases_base_meta.json")
summary_path = Path("check_out/summary.md")

data = json.loads(eval_path.read_text(encoding="utf-8"))
meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

# Support both {"cases": [...]} and {"results": [...]} or raw list
results = data if isinstance(data, list) else (data.get("cases") or data.get("results") or [])

by_profile = defaultdict(lambda: {"pass": 0, "fail": 0, "failures": []})
by_map = defaultdict(lambda: {"pass": 0, "fail": 0})

for r in results:
    name = r.get("name", "")
    parts = name.split("::")
    map_name = parts[0] if len(parts) >= 3 else "unknown"
    profile = parts[1] if len(parts) >= 3 else r.get("profile", "unknown")
    passed = bool(r.get("passed", r.get("ok", r.get("status") == "PASS")))
    if passed:
        by_profile[profile]["pass"] += 1
        by_map[map_name]["pass"] += 1
    else:
        by_profile[profile]["fail"] += 1
        by_map[map_name]["fail"] += 1
        if len(by_profile[profile]["failures"]) < 5:
            by_profile[profile]["failures"].append(r)

md = [
    "# GTNH 2.9.2 Accuracy Check Summary",
    "",
    f"- **Total Layer B cases:** {len(results)}",
    f"- **Passed:** {sum(v['pass'] for v in by_profile.values())}",
    f"- **Failed:** {sum(v['fail'] for v in by_profile.values())}",
    "",
    "## Per-Profile Results",
    "",
    "| Profile | Pass | Fail |",
    "|---|---:|---:|",
]
for prof, v in sorted(by_profile.items()):
    md.append(f"| `{prof}` | {v['pass']} | {v['fail']} |")

skipped = meta.get("skipped_profiles_needs_layer_cd", [])
if skipped:
    md.extend(["", f"**Skipped profiles (needs Layer C/D, {len(skipped)}):** " + ", ".join(f"`{p}`" for p in skipped)])

md.extend(["", "## Per-Map Results (Failures Only)", ""])
bad_maps = [(m, v) for m, v in sorted(by_map.items()) if v["fail"] > 0]
if bad_maps:
    md.append("| Recipe Map | Pass | Fail |")
    md.append("|---|---:|---:|")
    for m, v in bad_maps:
        md.append(f"| `{m}` | {v['pass']} | {v['fail']} |")
else:
    md.append("All evaluated maps passed 100%.")

failing_profiles = [(p, v) for p, v in sorted(by_profile.items()) if v["fail"] > 0]
if failing_profiles:
    md.extend(["", "## First 5 Failures per Failing Profile", ""])
    for prof, v in failing_profiles:
        md.append(f"### `{prof}` ({v['fail']} failed)")
        md.append("")
        for f in v["failures"]:
            md.append(f"- **{f.get('name', f.get('recipe'))}** (`{f.get('machine')}`)")
            diffs = f.get("diffs") or f.get("failures") or f.get("mismatches") or f.get("errors") or []
            if diffs:
                for d in diffs[:5]:
                    md.append(f"  - `{d}`")
            else:
                md.append(f"  - `{json.dumps(f)[:240]}`")
        md.append("")

summary_path.write_text("\n".join(md) + "\n", encoding="utf-8")
print(f"Summary written to {summary_path}")
for prof, v in sorted(by_profile.items()):
    print(f"  {prof:24s} pass={v['pass']:4d} fail={v['fail']:4d}")
PY

exit $EVAL_RC
