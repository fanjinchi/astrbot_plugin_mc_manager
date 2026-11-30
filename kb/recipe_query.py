"""配方查询与对外文案：物品解析、howto/uses 查询、分组摘要。"""

import json
import sqlite3
from contextlib import closing

from . import store

_MACHINE_LABELS = {
    "minecraft:crafting_shaped": "工作台",
    "minecraft:crafting_shapeless": "工作台",
    "minecraft:smelting": "熔炉",
    "minecraft:blasting": "高炉",
    "minecraft:smoking": "烟熏炉",
    "minecraft:campfire_cooking": "营火",
    "minecraft:stonecutting": "切石机",
    "minecraft:smithing": "锻造台",
    "minecraft:smithing_transform": "锻造台",
    "minecraft:smithing_trim": "锻造台",
    "create:crushing": "粉碎轮",
    "create:mixing": "搅拌机",
    "create:pressing": "压片机",
    "create:sequenced_assembly": "序列组装",
    "create:filling": "注液器",
    "create:deploying": "机械手",
    "create:item_application": "机械手",
    "create:splashing": "洗涤机",
    "create:haunting": "缠魂",
    "create:compacting": "压块机",
    "create:cutting": "锯",
    "create:millstone": "石磨",
    "farmersdelight:cooking": "厨锅",
    "farmersdelight:cutting": "砧板",
    "kaleidoscope_cookery:pot": "炒锅",
    "farm_and_charm:stove": "炉灶",
    "apotheosis:salvaging": "回收台",
    "touhou_little_maid:altar_crafting": "祭坛",
    "aether:repairing": "修理",
    "meadow:woodcutting": "锯木机",
    "kaleidoscope_tavern:pressing_tub": "压榨桶",
    "youkaisfeasts:immediate_soup": "汤锅",
    "ad_astra:oxygen_conversion": "氧气装载机",
    "ad_astra:fuel_conversion": "燃油精炼机",
    "ad_astra:cryo_fuel_conversion": "低温冷冻机",
    "ad_astra:refining": "燃油精炼机",
    "ad_astra:cryo_freezing": "低温冷冻机",
    "ae2:entropy": "熵变器相变",
}

_DIRECTION_LABEL = {"howto": "怎么做", "uses": "用途"}
_AD_ASTRA_CONVERSION_TYPES = {
    "ad_astra:fuel_conversion",
    "ad_astra:oxygen_conversion",
    "ad_astra:cryo_fuel_conversion",
}


def _connect(db_path):
    return sqlite3.connect(db_path)


def _machine_label(recipe_type):
    return _MACHINE_LABELS.get(recipe_type, recipe_type)


def resolve_item(db_path, keyword):
    """-> (item_id, candidates)；candidates 非空表示需要 LLM 追问。"""
    kw = (keyword or "").strip()
    if not kw:
        return None, []
    if ":" in kw:
        return kw, []
    rows = store.search(db_path, kw, limit=10)
    if not rows:
        return None, []
    kw_lower = kw.lower()
    exact = [
        r
        for r in rows
        if r["item_id"] == kw
        or (r.get("name_zh") or "") == kw
        or (r.get("name_en") or "").lower() == kw_lower
    ]
    if len(exact) == 1:
        return exact[0]["item_id"], []
    if len(exact) > 1:
        return None, exact
    if len(rows) == 1:
        return rows[0]["item_id"], []
    return None, rows


def search(db_path, keyword, direction="howto", limit=8):
    direction = "uses" if str(direction or "").strip().lower() == "uses" else "howto"
    try:
        limit = max(1, min(int(limit), 20))
    except (TypeError, ValueError):
        limit = 8
    try:
        item_id, candidates = resolve_item(db_path, keyword)
        if candidates:
            return format_candidates(keyword, candidates)
        if not item_id:
            return format_not_found(keyword)
        if direction == "howto":
            rows = _howto(db_path, item_id)
        else:
            rows = _uses(db_path, item_id)
        if not rows:
            return format_no_recipes(keyword, direction, _unparsed_count(db_path))
        selected, total, types = _group(rows)
        selected = selected[:limit]
        return format_recipes(
            db_path,
            keyword,
            direction,
            selected,
            total,
            types,
            limit,
            _unparsed_count(db_path),
            _kubejs_hint(db_path),
        )
    except sqlite3.Error:
        return (
            "配方知识库尚未构建或版本过旧，请让管理员运行 /mc_kb_rebuild 重建后再查询。"
        )


def _howto(db_path, item_id):
    sql = """
    SELECT DISTINCT r.id, r.recipe_id, r.recipe_type, r.time_ticks, r.xp, r.conditional, r.parsed, r.raw_json
    FROM recipe r JOIN recipe_output o ON o.recipe_pk = r.id
    WHERE (o.kind IN ('item', 'block', 'fluid', 'gas', 'slurry') AND o.ref = ?)
       OR (o.kind = 'tag' AND o.ref IN (SELECT tag FROM item_tag WHERE item_id = ?))
       OR (o.kind = 'fluid_tag' AND o.ref IN (SELECT tag FROM fluid_tag WHERE fluid_id = ?))
       OR (o.kind = 'gas_tag' AND o.ref IN (SELECT tag FROM gas_tag WHERE gas_id = ?))
    """
    params = (item_id, item_id, item_id, item_id)
    with closing(_connect(db_path)) as conn:
        return [_row(r) for r in conn.execute(sql, params).fetchall()]


def _uses(db_path, item_id):
    sql = """
    SELECT DISTINCT r.id, r.recipe_id, r.recipe_type, r.time_ticks, r.xp, r.conditional, r.parsed, r.raw_json
    FROM recipe r JOIN recipe_input i ON i.recipe_pk = r.id
    WHERE (i.kind IN ('item', 'block', 'fluid', 'gas', 'slurry') AND i.ref = ?)
       OR (i.kind = 'tag' AND i.ref IN (SELECT tag FROM item_tag WHERE item_id = ?))
       OR (i.kind = 'fluid_tag' AND i.ref IN (SELECT tag FROM fluid_tag WHERE fluid_id = ?))
       OR (i.kind = 'gas_tag' AND i.ref IN (SELECT tag FROM gas_tag WHERE gas_id = ?))
    """
    params = (item_id, item_id, item_id, item_id)
    with closing(_connect(db_path)) as conn:
        return [_row(r) for r in conn.execute(sql, params).fetchall()]


def _row(row):
    return {
        "id": row[0],
        "recipe_id": row[1],
        "recipe_type": row[2],
        "time_ticks": row[3],
        "xp": row[4],
        "conditional": row[5],
        "parsed": row[6],
        "raw_json": row[7],
    }


def _group(rows):
    total = len(rows)
    types = len({r["recipe_type"] for r in rows})
    by_type = {}
    for row in rows:
        by_type.setdefault(row["recipe_type"], []).append(row)
    ordered = sorted(by_type.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    selected = []
    for _type, items in ordered:
        items.sort(
            key=lambda r: (
                r["time_ticks"] is None,
                r["time_ticks"] or 0,
                r["recipe_id"],
            )
        )
        selected.extend(items[:2])
    return selected, total, types


def _details(db_path, recipe_pks):
    if not recipe_pks:
        return {}
    marks = ",".join("?" * len(recipe_pks))
    out = {pk: {"inputs": [], "outputs": []} for pk in recipe_pks}
    with closing(_connect(db_path)) as conn:
        for pk, role, kind, ref, count in conn.execute(
            "SELECT recipe_pk, role, kind, ref, count FROM recipe_input "
            "WHERE recipe_pk IN (%s) ORDER BY recipe_pk, slot" % marks,
            recipe_pks,
        ):
            out[pk]["inputs"].append(
                {"role": role, "kind": kind, "ref": ref, "count": count}
            )
        for pk, kind, ref, cmin, cmax, chance in conn.execute(
            "SELECT recipe_pk, kind, ref, count_min, count_max, chance FROM recipe_output "
            "WHERE recipe_pk IN (%s) ORDER BY recipe_pk, slot" % marks,
            recipe_pks,
        ):
            out[pk]["outputs"].append(
                {
                    "kind": kind,
                    "ref": ref,
                    "count_min": cmin,
                    "count_max": cmax,
                    "chance": chance,
                }
            )
    return out


def _names(db_path, item_ids):
    ids = sorted({i for i in item_ids if i})
    if not ids:
        return {}
    marks = ",".join("?" * len(ids))
    with closing(_connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT item_id, name_zh, name_en FROM items WHERE item_id IN (%s)" % marks,
            ids,
        ).fetchall()
    return {row[0]: (row[1] or row[2] or row[0]) for row in rows}


def _tag_info(db_path, tag):
    with closing(_connect(db_path)) as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM item_tag WHERE tag = ?", (tag,)
        ).fetchone()[0]
        rows = conn.execute(
            "SELECT item_id FROM item_tag WHERE tag = ? ORDER BY item_id LIMIT 3",
            (tag,),
        ).fetchall()
    return count, [row[0] for row in rows]


def _unparsed_count(db_path):
    with closing(_connect(db_path)) as conn:
        return conn.execute("SELECT COUNT(*) FROM recipe WHERE parsed = 0").fetchone()[
            0
        ]


def _kubejs_hint(db_path):
    meta = store.load_meta(db_path) or {}
    return bool((meta.get("stats") or {}).get("kubejs_hint"))


def _ref_text(db_path, kind, ref, names, tag_cache):
    if kind == "tag":
        if ref not in tag_cache:
            tag_cache[ref] = _tag_info(db_path, ref)
        count, examples = tag_cache[ref]
        if count:
            sample = "、".join(names.get(i, i) for i in examples)
            return "#%s（如 %s 等 %d 种）" % (ref, sample, count)
        return "#%s" % ref
    if kind == "fluid_tag":
        return f"#{ref}（流体标签）"
    if kind == "gas_tag":
        return f"#{ref}（气体标签）"
    if kind == "block":
        return f"{names.get(ref, ref)}（方块）"
    if kind == "fluid":
        return f"{names.get(ref, ref)}（流体）"
    if kind == "gas":
        return f"{ref}（气体）"
    if kind == "slurry":
        return f"{ref}（泥浆）"
    return names.get(ref, ref)


def _count_text(count_min, count_max, kind="item"):
    if kind == "block" and count_min <= 0:
        return "数量未知"
    if kind in ("fluid", "fluid_tag", "gas", "gas_tag", "slurry"):
        if count_min <= 0:
            return "数量未知"
        if count_min == count_max:
            return f"{count_min} mB"
        return f"{count_min}~{count_max} mB"
    if count_min == count_max:
        return "×%d" % count_min
    return "×%d~%d" % (count_min, count_max)


def _format_recipe(db_path, row, detail, names, tag_cache):
    inputs = detail.get("inputs") or []
    outputs = detail.get("outputs") or []
    parts = []
    for role in ("input", "tool", "container"):
        group = [i for i in inputs if i["role"] == role]
        if not group:
            continue
        label = {"input": "输入", "tool": "工具", "container": "容器"}[role]
        text = "、".join(
            "%s %s"
            % (
                _ref_text(db_path, i["kind"], i["ref"], names, tag_cache),
                _count_text(i["count"], i["count"], i["kind"]),
            )
            for i in group
        )
        parts.append("%s：%s" % (label, text))
    if outputs:
        formatted = []
        for o in outputs:
            count_text = _count_text(o["count_min"], o["count_max"], o["kind"])
            chance_text = f"（{round(o['chance'] * 100)}%）" if o["chance"] < 1 else ""
            if (
                row["recipe_type"].startswith("thermal:")
                and o["kind"] == "item"
                and o["chance"] > 1
                and o["count_min"] == o["count_max"]
            ):
                count = o["count_min"]
                guaranteed = int(o["chance"]) * count
                bonus_chance = o["chance"] - int(o["chance"])
                count_text = f"×{guaranteed}"
                chance_text = (
                    f"，{round(bonus_chance * 100)}% 概率追加 ×{count}"
                    if bonus_chance > 0
                    else ""
                )
            formatted.append(
                f"{_ref_text(db_path, o['kind'], o['ref'], names, tag_cache)} "
                f"{count_text}{chance_text}"
            )
        parts.append(f"输出：{'、'.join(formatted)}")
    else:
        parts.append("输出：暂未解析（以游戏内 JEI 为准）")
    line = "- " + " → ".join(parts)
    if row.get("time_ticks"):
        line += "（%d tick）" % row["time_ticks"]
    if row.get("xp"):
        line += "（%g 经验）" % row["xp"]
    if row.get("conditional") == "unknown":
        line += "（条件配方，以游戏内为准）"
    if row["recipe_type"] in _AD_ASTRA_CONVERSION_TYPES:
        try:
            raw = json.loads(row.get("raw_json") or "{}")
        except (TypeError, json.JSONDecodeError):
            raw = {}
        ratio = raw.get("conversion_ratio", 1.0)
        if isinstance(ratio, (int, float)):
            if row["recipe_type"] == "ad_astra:cryo_fuel_conversion":
                line += (
                    f"（比例转化 ratio={ratio:g}；每个物品产出 "
                    f"{int(1000 * ratio)} mB，向下取整）"
                )
            else:
                batch_output = int(20 * ratio)
                line += (
                    f"（比例转化 ratio={ratio:g}；每 20 mB 输入产出 "
                    f"{batch_output} mB，向下取整；参考 1000 mB → "
                    f"{50 * batch_output} mB）"
                )
    if row["recipe_type"] == "ae2:entropy":
        try:
            raw = json.loads(row.get("raw_json") or "{}")
        except (TypeError, json.JSONDecodeError):
            raw = {}
        mode = {"cool": "冷却", "heat": "加热"}.get(raw.get("mode"))
        line += f"（{mode}相变）" if mode else "（相变，模式未知）"
        has_properties = any(
            isinstance(raw.get(side), dict)
            and any(
                isinstance(value, dict) and "properties" in value
                for value in raw[side].values()
            )
            for side in ("input", "output")
        )
        if has_properties:
            line += "（含状态约束，以 JEI 为准）"
    if row.get("recipe_type") in (
        "pneumaticcraft:thermo_plant",
        "pneumaticcraft:fluid_mixer",
        "pneumaticcraft:refinery",
    ):
        line += "（压力/温度等条件以 JEI 为准）"
    return line


def format_recipes(
    db_path, keyword, direction, selected, total, types, limit, unparsed, kubejs_hint
):
    label = _DIRECTION_LABEL.get(direction, direction)
    lines = ["找到 %d 条「%s」相关配方（%s）：" % (total, keyword, label)]
    lines.append("共 %d 条，涉及 %d 类机器，这里每类给 2 条：" % (total, types))
    pks = [row["id"] for row in selected]
    details = _details(db_path, pks)
    refs = set()
    for detail in details.values():
        for inp in detail["inputs"]:
            if inp["kind"] in ("item", "block", "fluid"):
                refs.add(inp["ref"])
        for out in detail["outputs"]:
            if out["kind"] in ("item", "block", "fluid"):
                refs.add(out["ref"])
    names = _names(db_path, refs)
    tag_cache = {}
    current_type = None
    for row in selected:
        if row["recipe_type"] != current_type:
            current_type = row["recipe_type"]
            lines.append("")
            lines.append("【%s】%s" % (_machine_label(current_type), current_type))
        lines.append(
            _format_recipe(db_path, row, details.get(row["id"], {}), names, tag_cache)
        )
    if total > len(selected):
        lines.append("")
        lines.append("（只显示前 %d 条，可用更精确的关键词）" % len(selected))
    if unparsed:
        lines.append(
            "（另有 %d 条配方因类型未解析，未参与匹配；以游戏内 JEI 为准）" % unparsed
        )
    if kubejs_hint:
        lines.append("（静态扫描结果，KubeJS 增删以游戏内 JEI 为准）")
    return "\n".join(lines)


def format_candidates(keyword, rows):
    lines = ["「%s」匹配到多个物品，请用完整 ID 重试：" % keyword]
    for row in rows[:10]:
        names = [n for n in (row.get("name_zh"), row.get("name_en")) if n]
        label = " / ".join(names) if names else "（无译名）"
        lines.append(
            "- %s — %s（%s）"
            % (row["item_id"], label, row.get("mod_name") or row.get("namespace") or "")
        )
    return "\n".join(lines)


def format_not_found(keyword):
    return (
        "未找到物品「%s」。请先用 search_mc_items 查询完整 ID，"
        "或直接提供带命名空间的 ID（如 minecraft:iron_ingot）。" % keyword
    )


def format_no_recipes(keyword, direction, unparsed):
    label = _DIRECTION_LABEL.get(direction, direction)
    lines = ["没有找到「%s」的配方（%s）。" % (keyword, label)]
    if unparsed:
        lines.append(
            "（库中另有 %d 条配方因类型未解析，可能包含相关配方；以游戏内 JEI 为准）"
            % unparsed
        )
    return "\n".join(lines)
