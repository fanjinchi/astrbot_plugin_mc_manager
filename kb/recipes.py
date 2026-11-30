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
GAS_TAG_RE = re.compile(r"^data/([^/]+)/tags/mekanism/gas/(.+)\.json$")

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
    "tconstruct:melting_fuel",
    "tconstruct:material",
    "tconstruct:material_fluid",
    "tconstruct:material_melting",
    "tconstruct:table_filling",
    "tconstruct:basin_filling",
    "pneumaticcraft:fuel_quality",
    "pneumaticcraft:heat_properties",
    "immersivepetroleum:reservoirs",
    "immersiveengineering:generator_fuel",
    "industrialforegoing:laser_drill_ore",
    "industrialforegoing:laser_drill_fluid",
    "cyclic:generator_fluid",
    "createoreexcavation:drilling",
    "createoreexcavation:extracting",
}

_AD_ASTRA_CONVERSION_TYPES = {
    "ad_astra:fuel_conversion",
    "ad_astra:oxygen_conversion",
    "ad_astra:cryo_fuel_conversion",
}

# 这些类型的根级 fluid 是输出（即使同时有 result 空容器），不能按“有 result 就是输入”处理。
_FLUID_OUTPUT_TYPES = {
    "immersiveengineering:fermenter",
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
        self.fluid_tags = []  # [(tag, fluid_id)]
        self.gas_tags = []  # [(tag, gas_id)]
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


def _ref_of(value, fluid=False):
    """-> (kind, ref) 或 None；fluid=True 时按显式流体上下文解释 id/tag/name。"""
    if isinstance(value, str):
        if value.startswith("#"):
            return ("fluid_tag" if fluid else "tag", value[1:])
        return ("fluid" if fluid else "item", value)
    if isinstance(value, list):
        # 数组表示“任选其一”，取第一个可解析项作为代表
        for entry in value:
            ref = _ref_of(entry, fluid=fluid)
            if ref:
                return ref
        return None
    if not isinstance(value, dict):
        return None
    resource_type = value.get("type")
    if resource_type == "FLUID" and isinstance(value.get("id"), str):
        return ("fluid", value["id"])
    if resource_type == "ITEM" and isinstance(value.get("id"), str):
        return ("item", value["id"])
    if isinstance(value.get("item"), str):
        return ("item", value["item"])
    if isinstance(value.get("id"), str):
        return ("fluid" if fluid else "item", value["id"])
    fluid_value = value.get("fluid")
    if isinstance(fluid_value, str):
        if fluid_value.startswith("#"):
            return ("fluid_tag", fluid_value[1:])
        return ("fluid", fluid_value)
    if isinstance(fluid_value, dict):
        # {"fluid": {"tag": ...}} / {"fluid": {"id"|"fluid"|"name": ...}}
        if isinstance(fluid_value.get("tag"), str):
            return ("fluid_tag", fluid_value["tag"])
        for key in ("id", "fluid", "name"):
            v = fluid_value.get(key)
            if isinstance(v, str):
                return ("fluid", v)
    for key in ("fluidTag", "fluid_tag"):
        if isinstance(value.get(key), str):
            return ("fluid_tag", value[key])
    if fluid and isinstance(value.get("name"), str) and "amount" in value:
        return ("fluid", value["name"])
    if isinstance(value.get("tag"), str):
        # 带数量的 tag 在显式流体上下文中不能落成物品 tag。
        if fluid or "amount" in value:
            return ("fluid_tag", value["tag"])
        return ("tag", value["tag"])
    if "ingredient" in value:
        # 部分模组把材料再包一层：{"ingredient": {"item": ...}} / {"ingredient": [...]}
        ref = _ref_of(value["ingredient"], fluid=fluid)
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
            ref = _ref_of(child, fluid=fluid)
            if ref:
                return ref
    return None


def _is_empty_fluid(value):
    """空 ID 或非正 amount 视为没有流体；缺少 amount 仍是数量未知。"""
    if not isinstance(value, dict):
        return False
    if value.get("fluid") == "minecraft:empty" or value.get("id") == "minecraft:empty":
        return True
    amount = value.get("amount")
    return isinstance(amount, (int, float)) and amount <= 0


def _fluid_stack(value):
    """把显式流体字段归一成对象；兼容 IF 的 SNBT 字符串和普通流体 ID。"""
    if isinstance(value, str):
        if "FluidName" not in value:
            return None if value.startswith("{") else {"fluid": value}
        match = re.search(r'FluidName\s*:\s*"([^"]+)"', value)
        if not match:
            return None
        raw = value
        value = {"fluid": match.group(1)}
        amount = re.search(r"Amount\s*:\s*(\d+)", raw)
        if amount:
            value["amount"] = int(amount.group(1))
    if not isinstance(value, dict) or _is_empty_fluid(value):
        return None
    return value


def _fluid_value(leaf):
    """根级 fluid 的取值；字符串包成 {"fluid":...}，数量在 fluid_amount 时补 amount。"""
    value = leaf.get("fluid")
    if isinstance(value, str):
        out = {"fluid": value}
        amount = leaf.get("fluid_amount", leaf.get("amount"))
        if isinstance(amount, (int, float)):
            out["amount"] = amount
        return out
    return value


def _count_of(value, kind=None):
    if isinstance(value, list) and kind in ("fluid", "fluid_tag", "gas", "gas_tag", "slurry"):
        for entry in value:
            if _ref_of(entry, fluid=True):
                return _count_of(entry, kind)
        return 0
    if isinstance(value, dict):
        for key in ("count", "min_count"):
            v = value.get(key)
            if isinstance(v, int):
                return v
        if value.get("type") == "ITEM":
            amount = value.get("amount")
            if isinstance(amount, (int, float)):
                return int(amount)
        if kind in ("fluid", "fluid_tag", "gas", "gas_tag", "slurry"):
            # 数量可能在顶层或嵌套 fluid 中；缺少数量记 0（数量未知）。
            for src in (value, value.get("fluid")):
                if isinstance(src, dict):
                    for key in ("amount", "millibuckets"):
                        v = src.get(key)
                        if isinstance(v, (int, float)):
                            return int(v)
            return 0
    return 1


def _chemical_input(value, chemical):
    if not isinstance(value, dict):
        return []
    if isinstance(value.get(chemical), str):
        return [(f"__{chemical}__", value)]
    if chemical == "gas" and isinstance(value.get("tag"), str):
        return [("__gas_tag__", value)]
    return []


def _chemical_output(value, chemical):
    if not isinstance(value, dict) or not isinstance(value.get(chemical), str):
        return []
    count = _count_of(value, chemical)
    return [
        {
            "kind": chemical,
            "ref": value[chemical],
            "count_min": count,
            "count_max": count,
            "chance": 1.0,
        }
    ]


def _merge_inputs(raw):
    """把 (role, value) 列表合并成槽位记录；同物品多槽合并计数。"""
    merged = {}
    order = []
    for role, value in raw:
        if role in ("__gas__", "__gas_tag__", "__slurry__"):
            if not isinstance(value, dict):
                continue
            key_name = "tag" if role == "__gas_tag__" else role.strip("_")
            if not isinstance(value.get(key_name), str):
                continue
            kind = role.strip("_")
            ref_id = value[key_name]
            role = "input"
        else:
            fluid = role == "__fluid__"
            ref = _ref_of(value, fluid=fluid)
            if not ref:
                continue
            if fluid:
                role = "input"
            kind, ref_id = ref
        key = (role, kind, ref_id)
        if key in merged:
            merged[key]["count"] += _count_of(value, kind)
        else:
            merged[key] = {
                "role": role,
                "kind": kind,
                "ref": ref_id,
                "count": _count_of(value, kind),
            }
            order.append(key)
    return [merged[k] for k in order]


def _extract_inputs(leaf):
    kind = leaf.get("type", "")
    raw = []
    if kind in ("ad_astra:fuel_conversion", "ad_astra:oxygen_conversion"):
        value = _fluid_stack(leaf.get("input"))
        return _merge_inputs([("__fluid__", value)]) if value else []
    if kind == "ad_astra:cryo_fuel_conversion":
        return _merge_inputs([("input", leaf.get("input"))])
    if kind == "ad_astra:refining":
        value = _fluid_stack(leaf.get("input"))
        return _merge_inputs([("__fluid__", value)]) if value else []
    if kind == "ae2:entropy":
        source = leaf.get("input")
        if not isinstance(source, dict):
            return []
        result = []
        for resource_kind in ("block", "fluid"):
            value = source.get(resource_kind)
            if isinstance(value, dict) and isinstance(value.get("id"), str):
                result.append(
                    {
                        "role": "input",
                        "kind": resource_kind,
                        "ref": value["id"],
                        "count": 0,
                    }
                )
        return result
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
    for fluid_key in (
        "inputFluid",
        "fluidInput",
        "fluid_input",
        "inputfluid",
        "secondary_input",
    ):
        value = _fluid_stack(leaf.get(fluid_key))
        if value is not None:
            raw.append(("__fluid__", value))
    if kind == "mekanism:reaction":
        raw.extend(_chemical_input(leaf.get("gasInput"), "gas"))
    if kind == "mekanism:washing":
        raw.extend(_chemical_input(leaf.get("slurryInput"), "slurry"))
    for key_name in (
        "input",
        "inputItem",
        "item_input",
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
        if (
            key_name == "itemInput"
            and kind == "mekanism:reaction"
            and isinstance(value, dict)
            and isinstance(value.get("amount"), int)
            and "ingredient" in value
        ):
            value = dict(value)
            value["count"] = value["amount"]
        raw.append(("input", value))
    for key_name in ("input0", "input1", "input2"):
        value = leaf.get(key_name)
        ref = _ref_of(value)
        if ref and ref[0] in ("fluid", "fluid_tag"):
            raw.append(("input", value))
    if isinstance(leaf.get("inputs"), list):
        for entry in leaf["inputs"]:
            role = "__fluid__" if kind == "tconstruct:alloy" else "input"
            raw.append((role, entry))
    if isinstance(leaf.get("mix"), dict):
        raw.append(("__fluid__", leaf["mix"]))
    if kind.startswith("tconstruct:") and isinstance(leaf.get("fluid"), (dict, str, list)):
        raw.append(("__fluid__", leaf["fluid"]))
    if (
        not kind.startswith("tconstruct:")
        and kind not in _FLUID_OUTPUT_TYPES
        and "fluid" in leaf
        and any(k in leaf for k in ("result", "results", "output", "outputs"))
    ):
        # 根级 fluid + 物品输出键 → 流体输入（IE 装瓶机/搅拌机、酒桶等）
        raw.append(("__fluid__", _fluid_value(leaf)))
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
    inputs = _merge_inputs(raw)
    if kind == "thermal:insolator" and not any(
        i["kind"] in ("fluid", "fluid_tag") for i in inputs
    ):
        # Thermal 默认半桶水；water_mod 复合赋值与 Java 一样按 int 截断。
        water = leaf.get("water", 500)
        water = int(water * leaf.get("water_mod", 1.0))
        inputs.extend(
            _merge_inputs(
                [("__fluid__", {"fluid": "minecraft:water", "amount": water})]
            )
        )
    return inputs


def _out_of(value, fluid=False):
    """-> [(kind, ref, count_min, count_max, chance)]。"""
    if isinstance(value, list):
        out = []
        for entry in value:
            out.extend(_out_of(entry, fluid=fluid))
        return out
    if isinstance(value, str) and "FluidName" in value:
        value = _fluid_stack(value)
        if value is None:
            return []
        fluid = True
    if isinstance(value, str):
        kind = "fluid" if fluid else "item"
        return [(kind, value, 0 if fluid else 1, 0 if fluid else 1, 1.0)]
    if not isinstance(value, dict):
        return []
    if isinstance(value.get("stack"), dict):
        out = _out_of(value["stack"], fluid=fluid)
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
    ref = _ref_of(value, fluid=fluid)
    if not ref:
        return []
    kind, ref_id = ref
    count = _count_of(value, kind)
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
    if kind == "ae2:entropy":
        output = leaf.get("output")
        if not isinstance(output, dict):
            return []
        result = []
        for resource_kind in ("block", "fluid"):
            value = output.get(resource_kind)
            if isinstance(value, dict) and isinstance(value.get("id"), str):
                result.append(
                    {
                        "kind": resource_kind,
                        "ref": value["id"],
                        "count_min": 0,
                        "count_max": 0,
                        "chance": 1.0,
                    }
                )
                break
        result.extend(
            {
                "kind": out_kind,
                "ref": ref,
                "count_min": count_min,
                "count_max": count_max,
                "chance": chance,
            }
            for out_kind, ref, count_min, count_max, chance in _out_of(
                output.get("drops")
            )
        )
        return result
    if kind in _AD_ASTRA_CONVERSION_TYPES:
        value = _fluid_stack(leaf.get("output"))
        if value is None:
            return []
        return [
            {
                "kind": out_kind,
                "ref": ref,
                "count_min": count_min,
                "count_max": count_max,
                "chance": chance,
            }
            for out_kind, ref, count_min, count_max, chance in _out_of(
                value, fluid=True
            )
        ]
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
        "itemOutput",
        "item_output",
        "byproduct",
        "byproducts",
        "secondary",
        "secondary_result",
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
                for k, ref, cmin, cmax, chance in _out_of(
                    leaf[key], fluid=kind == "tconstruct:alloy" and key == "result"
                )
            )
    for key in ("fluidOutput", "fluid_output", "outputFluid", "resultfluid"):
        if key in leaf:
            value = _fluid_stack(leaf[key])
            if value is None:
                continue
            out.extend(
                {
                    "kind": k,
                    "ref": ref,
                    "count_min": cmin,
                    "count_max": cmax,
                    "chance": chance,
                }
                for k, ref, cmin, cmax, chance in _out_of(value, fluid=True)
            )
    if kind == "mekanism:reaction":
        out.extend(_chemical_output(leaf.get("gasOutput"), "gas"))
    if "fluid" in leaf and (
        kind in _FLUID_OUTPUT_TYPES
        or not any(k in leaf for k in ("result", "results", "output", "outputs"))
    ):
        # 根级 fluid：发酵机等固定输出，或没有物品输出键的纯流体输出
        out.extend(
            {
                "kind": k,
                "ref": ref,
                "count_min": cmin,
                "count_max": cmax,
                "chance": chance,
            }
            for k, ref, cmin, cmax, chance in _out_of(_fluid_value(leaf), fluid=True)
        )
    if kind == "mekanism:washing":
        out.extend(_chemical_output(leaf.get("output"), "slurry"))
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
    if kind.startswith("thermal:") and kind.endswith(("_fuel", "_catalyst")):
        return True
    return kind.startswith("aether:") and kind.endswith("_placement_ban")


# ------------------------------------------------------------------ 扫描


def _rotary_variants(leaf):
    variants = []
    for input_key, output_key in (
        ("fluidInput", "gasOutput"),
        ("gasInput", "fluidOutput"),
    ):
        if input_key == "fluidInput":
            value = _fluid_stack(leaf.get(input_key))
            inputs = _merge_inputs([("__fluid__", value)]) if value else []
        else:
            inputs = _merge_inputs(_chemical_input(leaf.get(input_key), "gas"))
        if output_key == "gasOutput":
            outputs = _chemical_output(leaf.get(output_key), "gas")
        else:
            value = _fluid_stack(leaf.get(output_key))
            outputs = []
            if value:
                outputs = [
                    {
                        "kind": kind,
                        "ref": ref,
                        "count_min": count_min,
                        "count_max": count_max,
                        "chance": chance,
                    }
                    for kind, ref, count_min, count_max, chance in _out_of(
                        value, fluid=True
                    )
                ]
        if inputs and outputs:
            variants.append((inputs, outputs))
    return variants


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
        if kind == "mekanism:rotary":
            variants = _rotary_variants(leaf)
            for variant_idx, (inputs, outputs) in enumerate(variants):
                rid = f"{recipe_id}#{idx * 2 + variant_idx + 1}"
                result.recipes[rid] = {
                    "recipe_id": rid,
                    "recipe_type": kind,
                    "source_jar": source,
                    "time_ticks": _time_of(leaf),
                    "xp": _xp_of(leaf),
                    "energy": _energy_of(leaf),
                    "conditional": conditional,
                    "parsed": 1,
                    "raw_json": None,
                    "inputs": inputs,
                    "outputs": outputs,
                }
                if conditional == "unknown":
                    result.stats["conditional_unknown"] += 1
            if variants:
                result.multi_leaf[recipe_id] = idx * 2 + len(variants)
            else:
                result.stats["data_table"] += 1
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
            if out["chance"] > 1 and not kind.startswith("thermal:"):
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
            "raw_json": (
                json.dumps(leaf, ensure_ascii=False)
                if kind in _AD_ASTRA_CONVERSION_TYPES
                or kind == "ae2:entropy"
                or not outputs
                else None
            ),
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
    item_tag_raw = {}
    fluid_tag_raw = {}
    gas_tag_raw = {}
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
            if tag_match and tag_match.group(2) in ("items", "item", "fluids", "fluid"):
                try:
                    raw = read(name)
                except Exception:
                    continue
                obj = _loads(raw)
                if obj is not None:
                    target = (
                        item_tag_raw
                        if tag_match.group(2) in ("items", "item")
                        else fluid_tag_raw
                    )
                    _collect_tag(tag_match.group(1), tag_match.group(3), obj, target)
                continue
            gas_match = GAS_TAG_RE.match(name)
            if gas_match:
                try:
                    raw = read(name)
                except Exception:
                    continue
                obj = _loads(raw)
                if obj is not None:
                    _collect_tag(gas_match.group(1), gas_match.group(2), obj, gas_tag_raw)
    result.warnings.extend(sink.warnings)
    if result.stats.get("json_fail"):
        result.warnings.append("%d 个配方 JSON 解析失败" % result.stats["json_fail"])
    if result.stats.get("read_fail"):
        result.warnings.append("%d 个配方文件读取失败" % result.stats["read_fail"])
    if result.stats.get("parse_fail"):
        result.warnings.append("%d 条配方抽取失败" % result.stats["parse_fail"])
    result.item_tags = _expand_tags(item_tag_raw, result.warnings)
    result.fluid_tags = _expand_tags(fluid_tag_raw, result.warnings)
    result.gas_tags = _expand_tags(gas_tag_raw, result.warnings)
    result.stats["tags"] = len(item_tag_raw)
    result.stats["tag_pairs"] = len(result.item_tags)
    result.stats["fluid_tags"] = len(fluid_tag_raw)
    result.stats["fluid_tag_pairs"] = len(result.fluid_tags)
    result.stats["gas_tags"] = len(gas_tag_raw)
    result.stats["gas_tag_pairs"] = len(result.gas_tags)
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
    store.write_recipes(
        db_path,
        list(result.recipes.values()),
        result.item_tags,
        result.fluid_tags,
        result.gas_tags,
    )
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
