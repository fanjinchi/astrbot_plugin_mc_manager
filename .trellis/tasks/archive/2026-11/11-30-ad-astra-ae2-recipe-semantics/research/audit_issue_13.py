#!/usr/bin/env python3
"""GitHub #13 的只读真实数据验收；只写临时数据库和指定报告。"""

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT_ROOT))

from kb import recipe_query, recipes, store  # noqa: E402

DEFAULT_DB = Path(
    "/home/guigui/code/AstrBot/data/plugin_data/astrbot_plugin_mc_manager/items.db"
)
CONVERSION_COUNTS = {
    "ad_astra:fuel_conversion": 1,
    "ad_astra:oxygen_conversion": 2,
    "ad_astra:cryo_fuel_conversion": 4,
}


def fingerprint(path):
    stat = path.stat()
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest(), stat.st_mtime_ns


def require_text(text, expected):
    for value in expected:
        assert value in text, f"查询缺少 {value!r}：\n{text}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("server", help="MC 服务端目录，只读")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="线上物品库，只读")
    parser.add_argument("--output", type=Path, help="可选报告输出路径")
    args = parser.parse_args()

    before = fingerprint(args.db)
    scan = recipes.scan(str(args.server))
    conversion = [
        rec
        for rec in scan.recipes.values()
        if rec["recipe_type"] in CONVERSION_COUNTS
    ]
    entropy = [
        rec for rec in scan.recipes.values() if rec["recipe_type"] == "ae2:entropy"
    ]
    assert Counter(rec["recipe_type"] for rec in conversion) == Counter(
        CONVERSION_COUNTS
    )
    assert len(entropy) == 10, len(entropy)
    for rec in conversion + entropy:
        assert rec["parsed"] == 1, rec["recipe_id"]
        assert rec["raw_json"], rec["recipe_id"]
        json.loads(rec["raw_json"])
        input_keys = [(i["role"], i["kind"], i["ref"]) for i in rec["inputs"]]
        assert len(input_keys) == len(set(input_keys)), rec["recipe_id"]
        assert rec["inputs"] and rec["outputs"], rec["recipe_id"]
    for rec in conversion:
        assert len(rec["outputs"]) == 1, rec["recipe_id"]
        assert rec["outputs"][0]["kind"] == "fluid", rec["recipe_id"]

    oil_members = sorted(
        fluid
        for tag, fluid in scan.fluid_tags
        if tag == "ad_astra_platform:oil"
    )
    assert oil_members, "Ad Astra 油流体标签没有成员"

    with tempfile.TemporaryDirectory(prefix="mc-manager-issue13-") as tmp:
        db_path = Path(tmp) / "items.db"
        shutil.copy2(args.db, db_path)
        store.write_recipes(
            db_path,
            list(scan.recipes.values()),
            scan.item_tags,
            scan.fluid_tags,
            scan.gas_tags,
        )
        queries = {
            "oil_to_fuel": recipe_query.search(
                db_path, oil_members[0], "uses", limit=20
            ),
            "water_to_oxygen": recipe_query.search(
                db_path, "ad_astra:oxygen", "howto", limit=20
            ),
            "ice_shard_to_cryo_fuel": recipe_query.search(
                db_path, "ad_astra:ice_shard", "uses", limit=20
            ),
            "flowing_water_to_snowball": recipe_query.search(
                db_path, "minecraft:snowball", "howto", limit=20
            ),
            "grass_to_dirt": recipe_query.search(
                db_path, "minecraft:dirt", "howto", limit=20
            ),
            "water_to_ice": recipe_query.search(
                db_path, "minecraft:ice", "howto", limit=20
            ),
            "ice_to_water": recipe_query.search(
                db_path, "minecraft:flowing_water", "howto", limit=20
            ),
            "water_to_air": recipe_query.search(
                db_path, "minecraft:air", "howto", limit=20
            ),
        }

    require_text(
        queries["oil_to_fuel"], ["ad_astra:fuel_conversion", "比例转化", "ratio=1"]
    )
    require_text(
        queries["water_to_oxygen"],
        ["ad_astra:oxygen_conversion", "ratio=0.05", "参考 1000 mB → 50 mB"],
    )
    require_text(
        queries["ice_shard_to_cryo_fuel"],
        ["ad_astra:cryo_fuel_conversion", "每个物品产出 25 mB"],
    )
    for name in (
        "flowing_water_to_snowball",
        "grass_to_dirt",
        "water_to_ice",
        "ice_to_water",
        "water_to_air",
    ):
        require_text(queries[name], ["ae2:entropy", "相变"])
    require_text(queries["flowing_water_to_snowball"], ["冷却", "雪球 ×1"])
    require_text(queries["grass_to_dirt"], ["草方块（方块）", "泥土（方块）"])
    require_text(queries["water_to_air"], ["空气（方块）"])
    for name in ("flowing_water_to_snowball", "water_to_air"):
        for unwanted in (" 0 mB", "1000 mB", "×0"):
            assert unwanted not in queries[name], (name, unwanted, queries[name])

    after = fingerprint(args.db)
    assert before == after, f"线上数据库发生变化：{before} -> {after}"
    lines = [
        "# GitHub #13 CTI 临时库验证",
        "",
        f"- 服务端：`{args.server}`（只读静态扫描）",
        f"- 配方总数：{len(scan.recipes)}",
        f"- Ad Astra conversion：{len(conversion)} / 7",
        "- AE2 entropy：10 / 10",
        f"- 油流体标签：{len(oil_members)} 个成员，查询成员 `{oil_members[0]}`",
        f"- 线上库 SHA256 前后一致：`{before[0]}`",
        f"- 线上库 mtime_ns 前后一致：`{before[1]}`",
        "- 线上库仅在临时目录副本中重建；未执行 RCON 或服务端写入。",
        "- 1.20.1 Ad Astra 为官方 JSON 离线契约验证，不在本 CTI 1.19.2 实测范围内。",
    ]
    for name, text in queries.items():
        lines.extend(("", f"## {name}", "", "```text", text, "```"))
    report = "\n".join(lines) + "\n"
    if args.output:
        args.output.write_text(report, encoding="utf-8")
    print("\n".join(lines[:11]))
    print("代表查询与线上库指纹校验：通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
