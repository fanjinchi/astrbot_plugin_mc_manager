#!/usr/bin/env python3
"""只读核对 Thermal 原始 chance/count 与最终扫描结果。"""

import argparse
import os
import sys
from collections import Counter

sys.path.insert(
    0,
    os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    ),
)

from kb import recipes  # noqa: E402

BASELINE = {
    "thermal:sawmill": 29,
    "thermal:centrifuge": 7,
    "thermal:insolator": 201,
    "thermal:pulverizer": 43,
    "thermal:smelter": 29,
    "thermal:refinery": 1,
}
OUTPUT_KEYS = ("result", "results", "output", "outputs")


def raw_outputs(leaf):
    for key in OUTPUT_KEYS:
        value = leaf.get(key)
        entries = value if isinstance(value, list) else [value]
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            ref = entry.get("item") or entry.get("id")
            try:
                chance = float(entry.get("chance", 1.0))
            except (TypeError, ValueError):
                continue
            if isinstance(ref, str) and chance > 1:
                yield ref, int(entry.get("count", 1)), chance


def raw_expected(server):
    sink = recipes._Sink()
    installed = recipes._collect_installed_mods(server, sink)
    leaves_by_id = {}
    multi_leaf = {}
    for _, names, read in recipes._iter_sources(server, sink):
        for name in names:
            match = recipes.RECIPE_RE.match(name)
            if not match:
                continue
            recipe_id = f"{match.group(1)}:{match.group(2)}"
            leaves_by_id.pop(recipe_id, None)
            for idx in range(multi_leaf.pop(recipe_id, 0)):
                leaves_by_id.pop(f"{recipe_id}#{idx + 1}", None)
            try:
                obj = recipes._loads(read(name))
            except Exception:
                continue
            if not isinstance(obj, dict):
                continue
            leaves = list(recipes._leaves(obj, installed))
            for idx, (leaf, _) in enumerate(leaves):
                kind = leaf.get("type")
                if not isinstance(kind, str) or not kind.startswith("thermal:"):
                    continue
                rid = recipe_id if len(leaves) == 1 else f"{recipe_id}#{idx + 1}"
                leaves_by_id[rid] = leaf
            if len(leaves) > 1:
                multi_leaf[recipe_id] = len(leaves)
    return Counter(
        (rid, ref, count, chance)
        for rid, leaf in leaves_by_id.items()
        for ref, count, chance in raw_outputs(leaf)
    )


def actual_outputs(scan):
    return Counter(
        (rec["recipe_id"], out["ref"], out["count_min"], out["chance"])
        for rec in scan.recipes.values()
        if rec["recipe_type"].startswith("thermal:")
        for out in rec["outputs"]
        if out["kind"] == "item" and out["chance"] > 1
    )


def by_type(entries, scan):
    counts = Counter()
    for (recipe_id, _, _, _), count in entries.items():
        counts[scan.recipes[recipe_id]["recipe_type"]] += count
    return counts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("server", help="MC 服务端目录，只读")
    args = parser.parse_args()
    scan = recipes.scan(args.server)
    expected = raw_expected(args.server)
    actual = actual_outputs(scan)
    missing = expected - actual
    unexpected = actual - expected
    counts = by_type(actual, scan)
    print(f"Thermal chance>1 输出槽位：{sum(counts.values())}")
    for kind in sorted(counts):
        baseline = BASELINE.get(kind)
        suffix = "" if baseline is None else f"（既有基线 {baseline}）"
        print(f"- {kind}: {counts[kind]}{suffix}")
    print(
        f"与原始 JSON 对比：缺失 {sum(missing.values())}，"
        f"额外 {sum(unexpected.values())}"
    )
    for label, entries in (("缺失", missing), ("额外", unexpected)):
        for entry, count in list(entries.items())[:20]:
            print(f"{label}：{entry} ×{count}")
    insolator = [
        rec
        for rec in scan.recipes.values()
        if rec["recipe_type"] == "thermal:insolator"
    ]
    missing_water = [
        rec["recipe_id"]
        for rec in insolator
        if not any(i["kind"] in ("fluid", "fluid_tag") for i in rec["inputs"])
    ]
    print(f"Insolator：{len(insolator)} 条；无流体输入 {len(missing_water)} 条")
    return 1 if missing or unexpected or missing_water else 0


if __name__ == "__main__":
    raise SystemExit(main())
