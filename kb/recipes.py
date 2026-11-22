"""配方知识库：离线扫描 mods/*.jar、world/datapacks 与 kubejs/data 的配方 JSON。

定位与 `items` 表一致：派生缓存，删掉 items.db 后重跑 /mc_kb_rebuild 可完整恢复。
只做静态扫描；KubeJS 运行时增删由查询文案降级（以游戏内 JEI 为准）。
"""

import glob
import json
import os
import re
import time
import zipfile
from collections import Counter

try:
    from astrbot.api import logger
except ImportError:  # 允许脱离 AstrBot 环境独立测试/复现（脚本直跑）
    import logging

    logger = logging.getLogger("mc_manager.kb.recipes")

from . import scanner, store

RECIPE_RE = re.compile(r"^data/([^/]+)/recipes?/(.+)\.json$")
TAG_RE = re.compile(
    r"^data/([^/]+)/tags/(items?|blocks?|fluids?|entity_types?)/(.+)\.json$"
)

# recipes/ 目录里混着的数据表（不是配方）；命中后直接跳过，避免 AI 把营养值表当配方。
_DATA_TABLE_TYPES = {
    "crockpot:food_values",
    "aether:item_placement_ban",
    "aether:block_placement_ban",
    "quark:mixed_exclusion",
    "apotheosis:keep_nbt_enchanting",
    "apotheosis:add_sockets",
    "apotheosis:spawner_modifier",
    "jeed:effect_provider",
    "jeed:potion_provider",
    "farmersdelight:food_serving",
    "crockpot:parrot_feeding",
    "createaddition:liquid_burning",
}

# 这些类型的顶层 input 是槽位列表（每个元素都要消耗），不是“任选其一”。
# 依据：JSON 里出现重复条目（4 个相同玻璃板/4 片相同茶叶），且模组 matches() 逐项扣材料。
_MULTI_SLOT_INPUT_TYPES = {
    "industrialforegoing:dissolution_chamber",
    "bloodmagic:alchemytable",
    "youkaisfeasts:kettle",
    "youkaisfeasts:cuisine_ordered",
    "youkaisfeasts:unordered_cooking",
    "youkaisfeasts:immediate_soup",
}

_TIME_KEYS = (
    "processingTime",
    "cookingtime",
    "cookingTime",
    "time",
    "duration",
    "ticks",
    "repairTime",
    "burnTime",
)
_XP_KEYS = ("experience", "xp", "exp")
_ENERGY_KEYS = ("energy", "fe_per_tick", "power", "energyRequired")


class RecipeScan:
    """一次配方扫描的结果。"""

    def __init__(self):
        self.recipes = {}  # recipe_id -> 记录（含 inputs / outputs）
        self.item_tags = []  # [(tag, item_id)]
        self.types_raw = set()  # 过滤前见过的全部 recipe type（含数据表/死配方）
        self.multi_leaf = {}  # 条件拆分成 #idx 的 recipe_id -> 叶子数（覆盖时删旧记录用）
        self.warnings = []
        self.stats = Counter()


class _Sink:
    """给 scanner._iter_jars 用的最小告警/计数接收器。"""

    def __init__(self):
        self.warnings = []
        self.stats = Counter()

    def warn(self, message):
        self.warnings.append(message)


# ------------------------------------------------------------------ 数据源


def _iter_sources(server_dir, sink):
    """yield (source_name, names, read)；顺序：原版/Forge 基础 → mods → datapack → kubejs。"""
    for pattern, label in (
        ("libraries/net/minecraft/server/*/server-*-extra.jar", "vanilla:server"),
        (
            "libraries/net/minecraftforge/forge/*/forge-*-universal.jar",
            "forge:universal",
        ),
        (
            "libraries/net/neoforged/neoforge/*/neoforge-*-universal.jar",
            "neoforge:universal",
        ),
    ):
        for path in sorted(glob.glob(os.path.join(server_dir, pattern))):
            try:
                z = zipfile.ZipFile(path)
            except Exception as exc:  # 坏基础包不能中断整次扫描
                sink.warn("无法打开基础数据 %s: %s" % (os.path.basename(path), exc))
                continue
            yield label + ":" + os.path.basename(path), z.namelist(), z.read

    for name, z in scanner._iter_jars(server_dir, sink):
        yield name, z.namelist(), z.read

    root = os.path.join(server_dir, "world", "datapacks")
    if os.path.isdir(root):
        for fn in sorted(os.listdir(root)):
            path = os.path.join(root, fn)
            if os.path.isfile(path) and fn.lower().endswith(".zip"):
                try:
                    z = zipfile.ZipFile(path)
                except Exception as exc:  # 坏 datapack 不能中断整次扫描
                    sink.warn("无法打开 datapack %s: %s" % (fn, exc))
                    continue
                yield "datapack:" + fn, z.namelist(), z.read
            elif os.path.isdir(path):
                names = []
                for dirpath, _, files in os.walk(path):
                    for f in files:
                        full = os.path.join(dirpath, f)
                        names.append(os.path.relpath(full, path).replace(os.sep, "/"))

                def _read(name, base=path):
                    with open(os.path.join(base, name), "rb") as fh:
                        return fh.read()

                yield "datapack:" + fn, names, _read

    kroot = os.path.join(server_dir, "kubejs", "data")
    if os.path.isdir(kroot):
        names = []
        for dirpath, _, files in os.walk(kroot):
            for f in files:
                full = os.path.join(dirpath, f)
                names.append(
                    "data/" + os.path.relpath(full, kroot).replace(os.sep, "/")
                )

        def _read(name, base=kroot):
            with open(os.path.join(base, name[len("data/") :]), "rb") as fh:
                return fh.read()

        yield "kubejs:data", names, _read


def _collect_installed_mods(server_dir, sink):
    """只读 mods.toml 的 [[mods]] 段 / fabric.mod.json 的 id，得到已安装 modId 集合。"""
    installed = set()
    for _name, z in scanner._iter_jars(server_dir, sink):
        try:
            names = z.namelist()
        except Exception:
            continue
        for n in names:
            if n.endswith("META-INF/mods.toml") or n.endswith(
                "META-INF/neoforge.mods.toml"
            ):
                try:
                    txt = z.read(n).decode("utf-8", "replace")
                except Exception:
                    continue
                for meta in scanner._parse_mods_toml(txt):
                    installed.add(meta["modId"])
                break
        for n in names:
            if n.endswith("fabric.mod.json"):
                try:
                    meta = scanner._parse_fabric_json(z.read(n))
                except Exception:
                    meta = None
                if meta:
                    installed.add(meta["modId"])
    return installed


def _loads(raw):
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return json.loads(raw.decode(enc))
        except Exception:
            continue
    return None


# ------------------------------------------------------------------ 条件求值


def _eval_conditions(conds, installed_mods):
    """返回 passed / failed / unknown；只判能静态判定的条件。"""
    if not conds:
        return "passed"
    if not isinstance(conds, list):
        return "unknown"
    results = [_eval_one(c, installed_mods) for c in conds]
    if "failed" in results:
        return "failed"
    if "unknown" in results:
        return "unknown"
    return "passed"


def _eval_one(cond, installed_mods):
    if not isinstance(cond, dict):
        return "unknown"
    kind = cond.get("type")
    if kind == "forge:false":
        return "failed"
    if kind == "forge:true":
        return "passed"
    if kind == "forge:mod_loaded":
        return "passed" if cond.get("modid") in installed_mods else "failed"
    if kind == "forge:not":
        inner = _eval_one(cond.get("value"), installed_mods)
        return {"passed": "failed", "failed": "passed"}.get(inner, "unknown")
    if kind in ("forge:and", "forge:or"):
        values = cond.get("values") or cond.get("conditions") or []
        results = [_eval_one(v, installed_mods) for v in values]
        if kind == "forge:and":
            if "failed" in results:
                return "failed"
            return (
                "passed"
                if results and all(r == "passed" for r in results)
                else "unknown"
            )
        if "passed" in results:
            return "passed"
        return (
            "failed" if results and all(r == "failed" for r in results) else "unknown"
        )
    return "unknown"


def _leaves(obj, installed_mods, inherited="passed"):
    """拆 forge:conditional / meadow:conditional 包装，yield (叶子, conditional 状态)。

    兼容两种形状：复数 recipes[]（Forge）与单数 recipe（Meadow）；
    包装器顶层 conditions 与 entry 级 conditions 都参与求值。
    """
    if not isinstance(obj, dict):
        return
    kind = obj.get("type")
    if kind in ("forge:conditional", "meadow:conditional"):
        top = _eval_conditions(obj.get("conditions"), installed_mods)
        if top == "failed":
            return
        base = "unknown" if "unknown" in (top, inherited) else "passed"
        entries = obj.get("recipes")
        if isinstance(entries, list):
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                status = _eval_conditions(entry.get("conditions"), installed_mods)
                if status == "failed":
                    continue
                merged = "unknown" if "unknown" in (status, base) else "passed"
                yield from _leaves(entry.get("recipe"), installed_mods, merged)
            return
        if isinstance(obj.get("recipe"), dict):
            yield from _leaves(obj["recipe"], installed_mods, base)
        return
    status = _eval_conditions(obj.get("conditions"), installed_mods)
    if status == "failed":
        return
    merged = "unknown" if "unknown" in (status, inherited) else "passed"
    yield obj, merged


# ------------------------------------------------------------------ 输入/输出抽取


def _ref_of(value):
    """-> (kind, ref) 或 None；kind ∈ item|tag|fluid。"""
    if isinstance(value, str):
        if value.startswith("#"):
            return ("tag", value[1:])
        return ("item", value)
    if isinstance(value, list):
        # 数组表示“任选其一”，取第一个可解析项作为代表
        for entry in value:
            ref = _ref_of(entry)
            if ref:
                return ref
        return None
    if not isinstance(value, dict):
        return None
    for key in ("item", "id"):
        v = value.get(key)
        if isinstance(v, str):
            return ("item", v)
    if isinstance(value.get("tag"), str):
        return ("tag", value["tag"])
    if isinstance(value.get("fluid"), str):
        return ("fluid", value["fluid"])
    if "ingredient" in value:
        # 部分模组把材料再包一层：{"ingredient": {"item": ...}} / {"ingredient": [...]}
        ref = _ref_of(value["ingredient"])
        if ref:
            return ref
    if "nbt" in value:
        m = re.search(
            r'"id"\s*:\s*"([^"]+)"', json.dumps(value["nbt"], ensure_ascii=False)
        )
        if m:
            return ("item", m.group(1))
    if isinstance(value.get("children"), list):
        for child in value["children"]:
            ref = _ref_of(child)
            if ref:
                return ref
    return None


def _count_of(value):
    if isinstance(value, dict):
        for key in ("count", "min_count"):
            v = value.get(key)
            if isinstance(v, int):
                return v
    return 1


def _merge_inputs(raw):
    """把 (role, value) 列表合并成槽位记录；同物品多槽合并计数。"""
    merged = {}
    order = []
    for role, value in raw:
        ref = _ref_of(value)
        if not ref:
            continue
        kind, ref_id = ref
        key = (role, kind, ref_id)
        if key in merged:
            merged[key]["count"] += _count_of(value)
        else:
            merged[key] = {
                "role": role,
                "kind": kind,
                "ref": ref_id,
                "count": _count_of(value),
            }
            order.append(key)
    return [merged[k] for k in order]


def _extract_inputs(leaf):
    kind = leaf.get("type", "")
    raw = []
    pattern = leaf.get("pattern")
    key = leaf.get("key")
    if kind == "twilightforest:uncrafting":
        # 该类型的 pattern/key 描述被反合成的配方，真正的输入是 ingredient
        if isinstance(leaf.get("ingredient"), (dict, str, list)):
            raw.append(("input", leaf["ingredient"]))
        return _merge_inputs(raw)
    if kind == "ars_nouveau:book_upgrade":
        # 序列化器只读 ingredients，pattern/key 是 datagen 遗留，忽略
        for entry in leaf.get("ingredients") or []:
            raw.append(("input", entry))
        return _merge_inputs(raw)
    # 按形状判断，而不是按 type 字符串：bf_blockpack:crafting_shaped、
    # create:mechanical_crafting 等同样用 pattern + key。
    if isinstance(pattern, list) and isinstance(key, dict):
        for row in pattern:
            if not isinstance(row, str):
                continue
            for ch in row:
                if ch == " ":
                    continue
                if ch in key:
                    raw.append(("input", key[ch]))
        return _merge_inputs(raw)
    if kind.startswith("minecraft:smithing"):
        for k in ("template", "base", "addition"):
            if k in leaf:
                raw.append(("input", leaf[k]))
        return _merge_inputs(raw)
    if isinstance(leaf.get("ingredients"), list):
        for entry in leaf["ingredients"]:
            raw.append(("input", entry))
    elif isinstance(leaf.get("ingredient"), (dict, str, list)):
        raw.append(("input", leaf["ingredient"]))
    for key_name in (
        "input",
        "inputItem",
        "cast",
        "itemInput",
        "base_ingredient",
        "pattern_item",
    ):
        value = leaf.get(key_name)
        if not isinstance(value, (dict, str, list)):
            continue
        if (
            key_name == "input"
            and kind in _MULTI_SLOT_INPUT_TYPES
            and isinstance(value, list)
        ):
            for entry in value:
                raw.append(("input", entry))
            continue
        raw.append(("input", value))
    if isinstance(leaf.get("inputs"), list):
        for entry in leaf["inputs"]:
            raw.append(("input", entry))
    if kind.startswith("tconstruct:") and isinstance(leaf.get("fluid"), (dict, str)):
        raw.append(("input", leaf["fluid"]))
    if isinstance(leaf.get("tool"), list):
        for entry in leaf["tool"]:
            raw.append(("tool", entry))
    if isinstance(leaf.get("carrier"), (dict, str)):
        raw.append(("container", leaf["carrier"]))
    if isinstance(leaf.get("container"), (dict, str)):
        raw.append(("container", leaf["container"]))
    if isinstance(leaf.get("sequence"), list):
        transitional = _ref_of(leaf.get("transitionalItem"))
        loops = leaf.get("loops")
        loops = loops if isinstance(loops, int) and loops > 0 else 1
        for step in leaf["sequence"]:
            if not isinstance(step, dict):
                continue
            for entry in step.get("ingredients") or []:
                if transitional and _ref_of(entry) == transitional:
                    continue
                for _ in range(loops):
                    raw.append(("input", entry))
    return _merge_inputs(raw)


def _out_of(value):
    """-> [(kind, ref, count_min, count_max, chance)]。"""
    if isinstance(value, list):
        out = []
        for entry in value:
            out.extend(_out_of(entry))
        return out
    if isinstance(value, str):
        return [("item", value, 1, 1, 1.0)]
    if not isinstance(value, dict):
        return []
    if isinstance(value.get("stack"), dict):
        out = _out_of(value["stack"])
        for idx, (kind, ref, cmin, cmax, chance) in enumerate(out):
            out[idx] = (
                kind,
                ref,
                int(value.get("min_count", cmin)),
                int(value.get("max_count", cmax)),
                float(value.get("chance", chance)),
            )
        return out
    # nbt 兜底交给 _ref_of：它先认 item/id，再退回 nbt 正则。
    # 这里不能先跑 nbt 正则，否则 {"item": 附魔书, "nbt": {"id": 附魔}} 会取成附魔 id。
    ref = _ref_of(value)
    if not ref:
        return []
    kind, ref_id = ref
    count = _count_of(value)
    return [
        (
            kind,
            ref_id,
            int(value.get("min_count", count)),
            int(value.get("max_count", count)),
            float(value.get("chance", 1.0)),
        )
    ]


def _extract_outputs(leaf, kind, inputs):
    if kind == "aether:repairing":
        for inp in inputs:
            if inp["kind"] == "item":
                return [
                    {
                        "kind": "item",
                        "ref": inp["ref"],
                        "count_min": 1,
                        "count_max": 1,
                        "chance": 1.0,
                    }
                ]
        return []
    if kind == "minecraft:smithing_trim":
        ref = _ref_of(leaf.get("base"))
        if ref:
            return [
                {
                    "kind": ref[0],
                    "ref": ref[1],
                    "count_min": 1,
                    "count_max": 1,
                    "chance": 1.0,
                }
            ]
        return []
    if kind == "kaleidoscope_tavern:pressing_tub":
        fluid = leaf.get("fluid")
        if isinstance(fluid, str):
            amount = int(leaf.get("fluid_amount", 1))
            return [
                {
                    "kind": "fluid",
                    "ref": fluid,
                    "count_min": amount,
                    "count_max": amount,
                    "chance": 1.0,
                }
            ]
        return []
    if kind == "meadow:woodcutting":
        item = leaf.get("outputItem")
        if isinstance(item, str):
            amount = int(leaf.get("outputAmount", 1))
            return [
                {
                    "kind": "item",
                    "ref": item,
                    "count_min": amount,
                    "count_max": amount,
                    "chance": 1.0,
                }
            ]
        return []
    if kind == "apotheosis:salvaging":
        out = []
        for entry in leaf.get("outputs") or []:
            if isinstance(entry, dict) and isinstance(entry.get("stack"), dict):
                ref = _ref_of(entry["stack"])
                if ref:
                    out.append(
                        {
                            "kind": ref[0],
                            "ref": ref[1],
                            "count_min": int(entry.get("min_count", 1)),
                            "count_max": int(entry.get("max_count", 1)),
                            "chance": float(entry.get("chance", 1.0)),
                        }
                    )
        return out
    if kind == "youkaisfeasts:immediate_soup":
        item = leaf.get("id")
        if isinstance(item, str):
            return [
                {
                    "kind": "item",
                    "ref": item,
                    "count_min": 1,
                    "count_max": 1,
                    "chance": 1.0,
                }
            ]
        return []
    if kind == "minecraft:stonecutting":
        item = leaf.get("result")
        if isinstance(item, str):
            count = int(leaf.get("count", 1))
            return [
                {
                    "kind": "item",
                    "ref": item,
                    "count_min": count,
                    "count_max": count,
                    "chance": 1.0,
                }
            ]
        # dict result（如 {"id":..., "count":1}）继续走通用抽取
    out = []
    for key in (
        "result",
        "results",
        "output",
        "outputs",
        "outputItem",
        "byproduct",
        "byproducts",
        "secondary",
    ):
        if key in leaf:
            out.extend(
                {
                    "kind": k,
                    "ref": ref,
                    "count_min": cmin,
                    "count_max": cmax,
                    "chance": chance,
                }
                for k, ref, cmin, cmax, chance in _out_of(leaf[key])
            )
    return out


def _time_of(leaf):
    for key in _TIME_KEYS:
        value = leaf.get(key)
        if isinstance(value, (int, float)):
            return int(value)
    return None


def _xp_of(leaf):
    for key in _XP_KEYS:
        value = leaf.get(key)
        if isinstance(value, (int, float)):
            return float(value)
    return None


def _energy_of(leaf):
    for key in _ENERGY_KEYS:
        value = leaf.get(key)
        if isinstance(value, (int, float)):
            return float(value)
    return None


def _is_data_table(kind):
    if kind in _DATA_TABLE_TYPES:
        return True
    return kind.startswith("aether:") and kind.endswith("_placement_ban")


# ------------------------------------------------------------------ 扫描


def _drop_recipe(result, recipe_id):
    """删除同名旧记录（含条件拆分的 #idx）；覆盖为禁用/空/坏 JSON 时用。"""
    result.recipes.pop(recipe_id, None)
    for idx in range(1, result.multi_leaf.pop(recipe_id, 0) + 1):
        result.recipes.pop("%s#%d" % (recipe_id, idx), None)


def _process_recipe(ns, rel, obj, source, installed, result):
    recipe_id = "%s:%s" % (ns, rel)
    # 后处理来源（datapack/kubejs）的同名配方覆盖前面的：先删旧记录（含条件拆分的 #idx），
    # 再按新内容写入。覆盖为禁用（forge:false）或空（{}）时也要删，否则旧配方会留在库里。
    _drop_recipe(result, recipe_id)
    leaves = list(_leaves(obj, installed))
    if not leaves:
        return
    for idx, (leaf, conditional) in enumerate(leaves):
        kind = leaf.get("type")
        if not isinstance(kind, str):
            continue
        result.types_raw.add(kind)
        if _is_data_table(kind):
            result.stats["data_table"] += 1
            continue
        # 死配方按 recipe type 的命名空间判断：类型所属 mod 没装，序列化器就不存在，
        # 配方文件即使躺在别的 jar 里也加载不了。不能按配方文件命名空间判断——
        # 数据包/整合包会用任意命名空间（实测 Farming 有 273 条 data/conditional/）。
        type_ns = kind.split(":", 1)[0] if ":" in kind else "minecraft"
        if (
            type_ns not in ("minecraft", "forge", "neoforge")
            and type_ns not in installed
        ):
            result.stats["dead"] += 1
            continue
        inputs = _extract_inputs(leaf)
        outputs = _extract_outputs(leaf, kind, inputs)
        # Create 序列组装的 chance 是权重池：概率 = chance / Σchance，缺省权重 1.0
        if kind == "create:sequenced_assembly":
            total = sum(out["chance"] for out in outputs)
            if total > 0:
                for out in outputs:
                    out["chance"] = out["chance"] / total
        for out in outputs:
            if out["chance"] > 1:
                out["chance"] = 1.0
        if not inputs and not outputs:
            result.stats["data_table"] += 1
            continue
        if len(leaves) == 1:
            rid = recipe_id
        else:
            rid = "%s#%d" % (recipe_id, idx + 1)
            result.multi_leaf[recipe_id] = len(leaves)
        result.recipes[rid] = {
            "recipe_id": rid,
            "recipe_type": kind,
            "source_jar": source,
            "time_ticks": _time_of(leaf),
            "xp": _xp_of(leaf),
            "energy": _energy_of(leaf),
            "conditional": conditional,
            "parsed": 1 if outputs else 0,
            "raw_json": None if outputs else json.dumps(leaf, ensure_ascii=False),
            "inputs": inputs,
            "outputs": outputs,
        }
        if not outputs:
            result.stats["unparsed"] += 1
        if conditional == "unknown":
            result.stats["conditional_unknown"] += 1


def _collect_tag(ns, rel, obj, tag_raw):
    if not isinstance(obj, dict):
        return
    values = obj.get("values")
    if not isinstance(values, list):
        return
    tag = "%s:%s" % (ns, rel)
    # Minecraft tag 默认 replace=false 是追加，只有 replace=true 才整体替换
    if obj.get("replace") is True:
        tag_raw[tag] = list(values)
    else:
        tag_raw.setdefault(tag, []).extend(values)


def _expand_tags(tag_raw, warnings):
    """递归展开 tag（防环），返回 [(tag, item_id)]。"""
    expanded = {}

    def expand(tag, stack):
        if tag in expanded:
            return expanded[tag]
        if tag in stack:
            warnings.append("tag 循环引用：%s" % " -> ".join(stack + [tag]))
            return set()
        values = tag_raw.get(tag)
        if values is None:
            return set()
        out = set()
        for value in values:
            if isinstance(value, str):
                if value.startswith("#"):
                    out |= expand(value[1:], stack + [tag])
                else:
                    out.add(value)
            elif isinstance(value, dict):
                vid = value.get("id")
                if isinstance(vid, str):
                    if vid.startswith("#"):
                        out |= expand(vid[1:], stack + [tag])
                    else:
                        out.add(vid)
        expanded[tag] = out
        return out

    for tag in list(tag_raw):
        expand(tag, [])
    pairs = []
    for tag, items in expanded.items():
        for item in items:
            pairs.append((tag, item))
    return pairs


def scan(server_dir: str) -> RecipeScan:
    """扫描一个 MC 服务端安装目录，返回 RecipeScan（不联网、只读）。"""
    sink = _Sink()
    installed = _collect_installed_mods(server_dir, sink)
    result = RecipeScan()
    tag_raw = {}
    for source, names, read in _iter_sources(server_dir, sink):
        for name in names:
            match = RECIPE_RE.match(name)
            if match:
                try:
                    raw = read(name)
                except Exception:
                    result.stats["read_fail"] += 1
                    continue
                obj = _loads(raw)
                if obj is None:
                    result.stats["json_fail"] += 1
                    # 0 字节/坏 JSON 覆盖同样表示该配方不存在，先删旧记录
                    _drop_recipe(result, "%s:%s" % (match.group(1), match.group(2)))
                    continue
                try:
                    _process_recipe(
                        match.group(1), match.group(2), obj, source, installed, result
                    )
                except Exception as exc:  # 单条配方抽取失败不能中断整次扫描
                    result.stats["parse_fail"] += 1
                    if len(result.warnings) < 10:
                        result.warnings.append("配方解析失败 %s: %s" % (name, exc))
                continue
            tag_match = TAG_RE.match(name)
            if tag_match and tag_match.group(2) in ("items", "item"):
                try:
                    raw = read(name)
                except Exception:
                    continue
                obj = _loads(raw)
                if obj is not None:
                    _collect_tag(tag_match.group(1), tag_match.group(3), obj, tag_raw)
    result.warnings.extend(sink.warnings)
    if result.stats.get("json_fail"):
        result.warnings.append("%d 个配方 JSON 解析失败" % result.stats["json_fail"])
    if result.stats.get("read_fail"):
        result.warnings.append("%d 个配方文件读取失败" % result.stats["read_fail"])
    if result.stats.get("parse_fail"):
        result.warnings.append("%d 条配方抽取失败" % result.stats["parse_fail"])
    result.item_tags = _expand_tags(tag_raw, result.warnings)
    result.stats["tags"] = len(tag_raw)
    result.stats["tag_pairs"] = len(result.item_tags)
    result.stats["count"] = len(result.recipes)
    result.stats["types"] = len({r["recipe_type"] for r in result.recipes.values()})
    result.stats["types_raw"] = len(result.types_raw)
    result.stats["inputs"] = sum(len(r["inputs"]) for r in result.recipes.values())
    result.stats["outputs"] = sum(len(r["outputs"]) for r in result.recipes.values())
    # 覆盖会删旧记录，增量计数会漂移，这里按最终字典重算
    result.stats["unparsed"] = sum(1 for r in result.recipes.values() if not r["parsed"])
    result.stats["conditional_unknown"] = sum(
        1 for r in result.recipes.values() if r["conditional"] == "unknown"
    )
    return result


def rebuild(server_dir: str, db_path: str, log=None) -> dict:
    """扫描并全量重建配方表；异常由调用方（builder）捕获。"""
    log = log or (lambda msg: None)
    started = time.perf_counter()
    result = scan(server_dir)
    store.write_recipes(db_path, list(result.recipes.values()), result.item_tags)
    stats = dict(result.stats)
    stats.update(
        {
            "status": "published",
            "elapsed": round(time.perf_counter() - started, 2),
            "warnings": result.warnings[:10],
        }
    )
    log(
        "配方知识库写入完成：%d 条 / %d 种类型（%.1f s）"
        % (stats.get("count", 0), stats.get("types", 0), stats["elapsed"])
    )
    return stats
