# 流体配方现状与真实样本审计

日期：2026-11-23 至 2026-11-25。全程只读扫描服务端 JAR、KubeJS JSON 与线上 SQLite；未重启服务器、未执行 RCON、未重建线上 `items.db`。

## 当前代码基线

- 工作区在任务创建前已有未提交的流体抽取改动：`kb/recipes.py`、`kb/recipe_query.py`、`tests/test_recipes.py`、`.trellis/spec/backend/recipe-kb.md`、`README.md`。实现必须在其上增量修改，不能覆盖或回退。
- `kb/recipes.py` 已支持部分根级 `fluid`、嵌套 `fluid`、`fluid_tag`、`inputFluid`、mB 与空流体跳过。
- `kb/store.py` 的配方槽位表可保存 `fluid` / `fluid_tag`，但只有 `item_tag` 展开表。
- `kb/recipe_query.py` 的 `_howto()` / `_uses()` 只匹配 `item` 和物品 `tag`；纯流体配方入库后仍不能按流体查询。
- `main.py` 已有唯一查询入口 `get_recipes(item, direction, limit)`；用户已确认扩展此入口，不新增流体专用工具。

## 真实数据来源

- CTI0.46：`/home/guigui/mc/CTI0.46`，Minecraft 1.19.2，扫描时服务器正在运行。
- Farming：`/home/guigui/mc/Farming`，Minecraft 1.20.1。
- 线上物品库只读查询：1196 条 `kind='fluid'` 记录，存在流体中英文名，可复用名称解析；同一名称对应的具体资源类型不应影响流体 SQL 匹配。

## 字段与代表性样本

### PneumaticCraft

- `pneumaticcraft:thermo_plant` 使用 `fluid_input`、`fluid_output`、`item_input`；样本 `kubejs/data/kubejs/recipes/pnc/thermo_plant/plastic_from_naphtha.json` 为石脑油 100mB + 煤炭 → 塑料流体 1000mB，另有温度与压力条件。
- `pneumaticcraft:fluid_mixer` 使用 `input1`、`input2`、`fluid_output`、`item_output`；样本 `kubejs/data/kubejs/recipes/pnc/fluid_mixer/crystal_growth.json` 同时具有流体与物品两侧。
- `pneumaticcraft:amadron` 的输入输出使用 `type: FLUID|ITEM`、`id`、`amount`。流体和物品都必须读取 `amount`，例如 5 个绿宝石 → 1000mB 润滑油。
- 本轮只查询材料、产物和数量；压力/温度不进入结构化教程，查询结果需提示以 JEI 为准。

### Mekanism

- `mekanism:reaction`：26 条真实配方包含 `fluidInput`、`itemInput`、`gasInput`、`itemOutput`，部分还包含 `gasOutput`。仅解析流体和物品会漏掉气体材料或产物。
- `mekanism:washing`：7 条使用 `fluidInput`、`slurryInput`，`output` 内为 `slurry`。仅解析流体不能形成可查询配方。
- `mekanism:rotary`：40 条同时含 `fluidInput`、`fluidOutput`、`gasInput`、`gasOutput`，表达双向转换。必须拆成“流体输入 → 气体输出”和“气体输入 → 流体输出”两条逻辑配方，不能合并成一条所有输入到所有输出的记录。
- CTI 全部 Mekanism 原始样本中：`gasInput` 有 `amount+gas` 与 `amount+tag` 两种形状；本任务只承诺本列目标类型所需形状，不扩展为全部 Mekanism 化学品体系。

### Industrial Foregoing / 妖怪们的飨宴

- CTI `industrialforegoing:dissolution_chamber` 有 1 条非空 `outputFluid`，值为 SNBT 字符串，例如 `{Amount:150,FluidName:"minecraft:water"}`；输出侧必须复用 SNBT 解析。
- Farming `youkaisfeasts:simple_fermentation` 共扫描到 18 条 `outputFluid`：15 条非空，3 条为 `minecraft:empty / amount=0`。空输出必须跳过；不能以键出现次数当作有效流体产物数。

### fluidTag 与 1.21 风格

- CTI 的递归原始扫描发现 `fluidTag` 位于材料、输出、燃料数据表和条件表达式中。材料形状如 `{"fluidTag":"forge:chocolate","amount":500}`；输出可能同时有 `fluid` 与 `fluidTag`，应优先保留明确流体 ID。
- Farming 的材料中也大量出现 `fluidTag`。燃料数据表与条件表达式不能为了统计数字而误入库。
- 流体上下文中的 `{"id":...,"amount":...}` 必须按流体处理；普通物品上下文不能全局套用此规则。
- 当前 `TAG_RE` 已识别 fluids 路径，但扫描只收集 items；需要独立流体标签展开，不能混用 `item_tag`。

## 查询与验收推论

- 扩展同一个 `get_recipes` 后，`howto` 应直接匹配流体/必要化学品输出，`uses` 应直接匹配流体/必要化学品输入。
- 流体标签必须能按具体流体成员反查，否则 `#minecraft:water` 等配方仍遗漏。
- Rotary 验收必须同时验证两个方向，防止“能入库但方向错误”。
- 真实验证使用临时数据库与只读服务端扫描，线上 `items.db` 不在验证过程中修改。
- KubeJS 运行时增删仍属既有 #11 范围，本任务只做静态配方。

## 复核命令

使用 AstrBot venv 并设置 `PYTHONDONTWRITEBYTECODE=1`，调用 `kb.recipes._iter_sources()`、`_loads()`、`_collect_installed_mods()` 做内存扫描；线上 SQLite 使用 `file:...?mode=ro` 只读 URI。所有脚本均通过标准输入执行，未在仓库留下临时脚本。


## 其他科技模组通用性复查（2026-11-25）

用户追问“为什么单列 Mekanism，其他模组是否通用，未来整合包是否仍需适配”后，对 CTI/Farming 当前内存扫描结果做了按模组复查。

### 当前通用抽取已经覆盖的形状

以下数量是当前工作区扫描结果中至少含一个 `fluid` / `fluid_tag` 槽位的配方数，不代表这些类型的所有输入输出都已完整：

- Create：CTI 38 条，Farming 1265 条；主要使用 `ingredients` / `results` 中的 `fluid`、`fluidTag`。
- Thermal：CTI 162 条，覆盖 bottler、chiller、refinery、crucible 等；主要使用通用 `ingredient(s)` / `result(s)` 中的流体栈。
- TConstruct：CTI 3517 条，覆盖 melting、casting、alloy 等；使用 `fluid`、`result.fluid` 和带 `amount` 的流体 tag。
- Cyclic：CTI 42 条 melter；输出为 `result.fluid + count`。
- Immersive Petroleum：CTI 13 条，distillation/hydrotreater 使用通用输入输出流体栈。
- Immersive Engineering：CTI 46 条已带流体槽位，bottling、fermenter、squeezer、refinery 等使用根级或结果流体。

因此，大部分常规科技模组可以共用“通用槽位列表 + 流体栈形状”的解析，不需要按模组各写一套。

### 仍需通用化的差异

- `fluidTag` 是 Create 等模组材料列表中的常见键，应与 `fluid` 一样由通用 `_ref_of` 识别。
- `input0/input1/input2` 不是 PneumaticCraft 独有：Immersive Engineering refinery 也使用 `input0`，其 `result` 为流体。只解析流体输出会留下“能查怎么做、查材料用途却缺输入”的半成品。
- PneumaticCraft 的 `fluid_input/fluid_output`、Mekanism 的 `fluidInput/fluidOutput`、Industrial Foregoing 的 `outputFluid` 都应作为通用显式字段别名，而非各自模组补丁。
- Amadron 的 `type: FLUID|ITEM` 是通用可判别的 tagged union，可放在普通流体闭环，不需要与 Mekanism 语义特例捆绑。

### 为什么仍有 Mekanism 语义子任务

单列原因不是模组品牌，而是它在本任务目标样本中具有普通流体槽位之外的语义：气体、泥浆，以及 Rotary 一份声明表达两个转换方向。这些无法靠增加键名别名解决。Create/Thermal/TConstruct 等常规单向流体配方不需要这层适配。

### 对未来整合包的结论

Minecraft 没有跨模组统一的配方 JSON schema。相同模组和相近版本通常可直接复用通用规则；新模组若沿用常见槽位形状也会自动受益，但新字段、新化学品体系、多方向或权重语义仍可能需要新增适配。不能诚实承诺“一次完成后所有整合包永远无需修改”。

为降低未来成本，最终真实扫描应增加按模组/配方类型列出的流体字段覆盖审计，特别检查“已有输出但疑似漏掉流体输入”的部分解析，而不只统计 `parsed=0`。新模组首先通过审计定位差异，再决定是添加通用别名还是语义适配。
