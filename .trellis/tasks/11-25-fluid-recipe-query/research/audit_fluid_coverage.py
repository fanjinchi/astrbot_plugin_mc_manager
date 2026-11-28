#!/usr/bin/env python3
"""只读审计配方流体字段与当前抽取覆盖，不写服务端或线上 items.db。"""

import argparse
import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(
    0,
    os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    ),
)

from kb import recipes  # noqa: E402

FLUID_KEYS = {
    "fluidTag",
    "fluid_tag",
    "fluidInput",
    "fluid_input",
    "inputFluid",
    "inputfluid",
    "secondary_input",
    "fluidOutput",
    "fluid_output",
    "outputFluid",
    "resultfluid",
    "mix",
    "gasInput",
    "gasOutput",
    "slurryInput",
}
FOLLOW_UP = {
    "thermal:insolator": "隐式水与 water_mod 留 #12",
    "ad_astra:fuel_conversion": "conversion_ratio 留 #13",
    "ad_astra:oxygen_conversion": "conversion_ratio 留 #13",
    "ad_astra:cryo_fuel_conversion": "conversion_ratio 留 #13",
    "ae2:entropy": "相变/无固定 mB 留 #13",
}


def walk_fluid_keys(obj, keys):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in FLUID_KEYS:
                keys[key] += 1
            if isinstance(value, str) and "FluidName" in value:
                keys["<SNBT>"] += 1
            walk_fluid_keys(value, keys)
    elif isinstance(obj, list):
        for value in obj:
            walk_fluid_keys(value, keys)


def audit(server):
    raw_keys = defaultdict(Counter)
    raw_types = Counter()
    excluded = Counter()
    sink = recipes._Sink()
    for source, names, read in recipes._iter_sources(server, sink):
        for name in names:
            if not recipes.RECIPE_RE.match(name):
                continue
            try:
                obj = recipes._loads(read(name))
            except Exception:
                continue
            if not isinstance(obj, dict):
                continue
            kind = obj.get("type")
            if not isinstance(kind, str):
                continue
            raw_types[kind] += 1
            if recipes._is_data_table(kind):
                excluded[kind] += 1
            keys = Counter()
            walk_fluid_keys(obj, keys)
            if keys:
                raw_keys[kind].update(keys)

    result = recipes.scan(server)
    final_types = defaultdict(Counter)
    suspicious = []
    for rec in result.recipes.values():
        kind = rec["recipe_type"]
        final_types[kind]["recipes"] += 1
        final_types[kind]["unparsed"] += not rec["parsed"]
        kinds = {slot["kind"] for slot in rec["inputs"] + rec["outputs"]}
        for resource_kind in kinds:
            final_types[kind][resource_kind] += 1
        has_fluid_output = any(
            slot["kind"] in ("fluid", "fluid_tag") for slot in rec["outputs"]
        )
        if has_fluid_output and not rec["inputs"]:
            suspicious.append((kind, rec["recipe_id"]))
    return raw_types, raw_keys, excluded, result, final_types, suspicious


def render(server, data):
    raw_types, raw_keys, excluded, result, final_types, suspicious = data
    lines = [f"# 流体配方覆盖审计：{os.path.basename(server)}", ""]
    lines.append("原始计数包含同名覆盖前的来源；最终计数是覆盖/死配方/数据表过滤后的逻辑配方。")
    lines.append("")
    lines.append("## 总览")
    lines.append("")
    lines.append(f"- 最终逻辑配方：{len(result.recipes)}")
    lines.append(f"- 物品 tag 成员：{len(result.item_tags)}；流体 tag 成员：{len(result.fluid_tags)}；气体 tag 成员：{len(result.gas_tags)}")
    for kind in ("item", "tag", "fluid", "fluid_tag", "gas", "gas_tag", "slurry"):
        count = sum(1 for rec in result.recipes.values() for slot in rec["inputs"] + rec["outputs"] if slot["kind"] == kind)
        lines.append(f"- `{kind}` 槽位：{count}")
    lines.append("")
    lines.append("## 含流体/化学品字段的类型")
    lines.append("")
    lines.append("| 类型 | 原始字段 | 最终逻辑配方 | fluid/fluid_tag | gas/gas_tag/slurry | parsed=0 |")
    lines.append("|---|---|---:|---:|---:|---:|")
    for kind in sorted(raw_keys):
        keys = ",".join(f"{key}:{count}" for key, count in sorted(raw_keys[kind].items()))
        final = final_types[kind]
        lines.append(
            f"| `{kind}` | {keys} | {final['recipes']} | {final['fluid'] + final['fluid_tag']} | {final['gas'] + final['gas_tag'] + final['slurry']} | {final['unparsed']} |"
        )
    lines.append("")
    lines.append("## 疑似有输出但缺输入（需人工区分合法世界转化与缺口）")
    lines.append("")
    if suspicious:
        for kind, recipe_id in suspicious[:50]:
            lines.append(f"- `{kind}`：`{recipe_id}`")
        if len(suspicious) > 50:
            lines.append(f"- 其余 {len(suspicious) - 50} 条省略。")
    else:
        lines.append("无。")
    lines.append("")
    lines.append("## 显式排除的数据表（原始出现次数）")
    lines.append("")
    for kind, count in sorted(excluded.items()):
        lines.append(f"- `{kind}`：{count}")
    lines.append("")
    lines.append("## 已登记的后续语义")
    lines.append("")
    for kind, count in sorted(raw_types.items()):
        if kind in FOLLOW_UP:
            lines.append(f"- `{kind}`（原始 {count}）：{FOLLOW_UP[kind]}")
    lines.append("- Thermal `chance>1` 保底+概率：见 #12；当前未在本任务改写。")
    lines.append("- MI/GTCEu/Tech Reborn/Ender IO 等未安装模组：见 #10 后续清单。")
    lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("server", help="MC 服务端目录，只读")
    parser.add_argument("--output", help="可选 Markdown 输出路径")
    args = parser.parse_args()
    text = render(args.server, audit(args.server))
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        print(text)


if __name__ == "__main__":
    main()
