# Recipe Knowledge Base Contract

> 配方知识库的跨层契约：数据来源、表结构、抽取规则、查询语义、降级措辞。

---

## Overview

配方知识库是 `items.db` 里的派生缓存（`recipe` / `recipe_input` / `recipe_output` / `item_tag` / `fluid_tag` / `gas_tag`），由 `/mc_kb_rebuild` 从 `mods/*.jar`、`world/datapacks/`、`kubejs/data/` 以及原版/Forge 基础包重建。删掉 `items.db` 重跑 `/mc_kb_rebuild` 可完整恢复，不是任何一份真相。

代码落点：

| 层 | 文件 | 职责 |
|---|---|---|
| 扫描/抽取/落库 | `kb/recipes.py` | `scan()` / `rebuild()`；条件求值、槽位抽取、三类 tag 展开、Rotary 变体 |
| 存储 | `kb/store.py` | schema v3；`write_recipes()` 单事务全量重建 |
| 查询/文案 | `kb/recipe_query.py` | 物品/流体/化学品解析、分组、降级措辞 |
| 编排 | `kb/builder.py` | 物品统计后调用 `recipes.rebuild()`，失败只告警 |
| 门面 | `kb/__init__.py` | `KnowledgeBase.search_recipes()` |
| 装配 | `main.py` | `get_recipes` LLM 工具（免权限只读） |

---

## 数据来源与覆盖

按加载顺序：

1. 原版 server-extra、Forge/NeoForge universal 基础包。
2. `mods/*.jar`（含 jar-in-jar）：`data/<ns>/recipes?/**.json`、物品/流体 tag，以及 Mekanism 气体 tag。
3. `world/datapacks/*.zip` 与目录：同上，后处理覆盖。
4. `kubejs/data/**`：静态 datapack 配方，后处理覆盖。

覆盖是“先删后写”：处理同名 recipe 前先删旧记录（含 `#idx` 多逻辑配方），禁用、空对象、坏 JSON 覆盖也不保留旧记录。不读 KubeJS `server_scripts` 的运行时增删。

tag 使用三套独立原始映射，分别处理 `replace`、递归引用与防环：

- `data/<ns>/tags/items?/**` → `item_tag(tag,item_id)`。
- `data/<ns>/tags/fluids?/**` → `fluid_tag(tag,fluid_id)`。
- `data/<pack>/tags/mekanism/gas/<name>.json` → `gas_tag(tag,gas_id)`；真实嵌套路径不是 `tags/gases`，`infuse_type` / `slurry` 不混入。

---

## schema v3

```sql
recipe(id, recipe_id UNIQUE, recipe_type, source_jar, time_ticks, xp, energy,
       conditional, parsed, raw_json)
recipe_input(recipe_pk, slot, role, kind, ref, count)
recipe_output(recipe_pk, slot, kind, ref, count_min, count_max, chance)
item_tag(tag, item_id)
fluid_tag(tag, fluid_id)
gas_tag(tag, gas_id)
```

- `recipe_input.role ∈ input|tool|container`。
- `kind ∈ item|block|tag|fluid|fluid_tag|gas|gas_tag|slurry`；输出还支持相同资源类型。
- `parsed=0` 表示只存了 `raw_json`；有输入无输出时保留降级记录。
- 三类 Ad Astra conversion 与 `ae2:entropy` 即使 `parsed=1` 也保存 `raw_json`，用于查询比例、模式和状态约束降级；普通已解析配方仍为 NULL。
- 旧库未重建时，查询 SQL 引用 `fluid_tag` / `gas_tag` 会落到统一「尚未构建或版本过旧，请重建」错误面，不静默返回部分结果。
- 重建中途失败由 `/mc_kb_status` 的配方失败态提示；不做在线迁移。

## 通用槽位抽取

### 输入

- 既有 shaped、smithing、`ingredients` / `ingredient` / `input` / `inputItem` / `cast` / `itemInput` / `base_ingredient` / `pattern_item` / `inputs`、多槽列表与嵌套 `ingredient` 规则保持不变。
- 显式流体字段：`inputFluid`、`fluidInput`、`fluid_input`、`inputfluid`、`secondary_input`；对象、普通流体 ID 或 IF SNBT 字符串均可。
- `input0/input1/input2` 只在通用引用已能判成 `fluid` / `fluid_tag` 时收集，不顺带修改普通物品编号槽位。
- `fluidTag` / `fluid_tag` 是流体标签；`fluid` ID 优先于同对象中的 `fluidTag`。
- 流体上下文中的 `id`、`name`、`tag` 按流体解释：TConstruct `name+amount`、Cyclic `mix` 的 `fluid|tag+count` 均不能落成物品。
- Amadron 由 `type: FLUID|ITEM` 决定 `id+amount` 的资源类型与数量单位。
- PNC `item_input` 保留物品侧；IEp 全小写 `inputfluid` 进入同一流体路径。
- 根级 `fluid` 的角色按既有类型规则：TConstruct 输入，IE 装瓶/搅拌输入，发酵机等例外输出。

### 输出

- 通用键：`result` / `results` / `output` / `outputs` / `outputItem` / `itemOutput` / `item_output` / `byproduct` / `byproducts` / `secondary` / `secondary_result`。
- 显式流体输出：`fluidOutput` / `fluid_output` / `outputFluid` / `resultfluid`；IF SNBT 与字典共用 `_fluid_stack()`，缺 Amount 记 0（未知），空 ID 或非正 amount 跳过。
- IEp `secondary_result.chance` 可为字符串，沿用 `float()` 转换。
- TConstruct `name` 流体输出与 Cyclic `mix` 使用显式流体上下文；对象同时有 `fluid` 和 `fluidTag` 时取明确 `fluid`。
- Create `sequenced_assembly` 的 chance 按权重池归一；Thermal 保留原始 `chance>1`，其它类型仍按既有规则截断到 1.0。

### 数量与空值

- 物品使用 `count` / `min_count`；流体、气体、泥浆使用 `amount` 或既有 `count`，显示 mB。
- Amadron `type: ITEM` 的 `amount` 是物品个数；Reaction 仅 `itemInput.amount` 归一为嵌套物品 `count`，不扩散到 sawing/combining。
- 缺数量记 0，展示「数量未知」；`minecraft:empty` 或非正 amount 不形成流体槽位。

## Mekanism 目标语义

- `mekanism:reaction`：保留 `fluidInput`、`itemInput`、`gasInput`、`itemOutput`、`gasOutput`；气体为 `gas`，物品输出保留。
- `mekanism:washing`：`fluidInput` + `slurryInput` → `output.slurry`，泥浆为独立 `slurry` 类型。
- `mekanism:rotary`：在 `_process_recipe()` 中拆成两个内部变体：
  1. `fluidInput` → `gasOutput`（流体→气体）。
  2. `gasInput` → `fluidOutput`（气体→流体）。
- Rotary 变体使用现有多叶子 `#idx` 和 `_drop_recipe()` 清理，缺输入或输出的方向不写入；`gasInput.tag` 为 `gas_tag`，通过 `gas_tag` 表按实际成员反查。
- 不扩展 infusion、pigment、泥浆标签或全部 Mekanism 化学品。

## Thermal 目标语义

- 物品输出的 `count` / `chance` 按原始 JSON 保真落库，包括 `chance>1`；查询层按 `thermal:` 类型解释，不改 schema。
- `chance<=1` 是普通概率产物；`chance>1` 的整数部分乘原始 `count` 为保底数量，小数部分是再追加一次原始 `count` 的概率。整数倍率不显示 0% 追加。
- `thermal:insolator` 无显式流体输入时补 `minecraft:water`：1.19.x / 1.20.1 默认 500 mB，显式 `water` 覆盖默认值后乘 `water_mod`，结果用 `int()` 截断；已有 `fluid` / `fluid_tag` 输入时不重复补水。
- 隐式水进入普通 `recipe_input`，水的 `uses` 复用既有查询；只展示 JSON 基础配方，不模拟催化剂或机器增益。

## Ad Astra 目标语义

- 1.19.2 `fuel_conversion` / `oxygen_conversion` 的输入是流体或 `#流体标签`，`cryo_fuel_conversion` 的输入是物品或物品标签；三者输出都是流体。专用抽取独占同名键，不叠加通用物品解析。
- 三种 conversion 的流体数量槽位保持未知，参考量不写成固定产出。缺失 `conversion_ratio` 按官方 codec 默认 1.0。
- fuel / oxygen 每次最多处理 20 mB，单次产出 `floor(20 × ratio)` mB；1000 mB 参考产出为 `50 × floor(20 × ratio)` mB。cryo fuel 每个物品产出 `floor(1000 × ratio)` mB。
- 1.20.1 `refining` / `cryo_freezing` 是固定数量配方，流体数量接受外层或嵌套的 `millibuckets`；refining 的 `input.ingredient.tag` 按流体标签处理，不套用比例文案。
- 不模拟机器 tick、能耗、剩余流体或实际游戏操作；1.21 资源包装仍见 #14。

## AE2 entropy 目标语义

- `input.block.id` / `input.fluid.id` 分别形成 `block` / `fluid` 输入；同时出现时两个条件都保留。数量均为未知，block 不显示 ×0。
- 输出 `block` 优先于 `fluid`，`drops[]` 额外保留并可与前两者并存；drops 兼容 `item` / `id`，缺省 count=1。`minecraft:air` 是合法方块输出。
- block / fluid 输出数量保持未知，不编造 0 mB 或 1000 mB；查询显示 heat=加热、cool=冷却和相变语义。
- `properties` 不解释具体匹配规则，只在出现时提示「含状态约束，以 JEI 为准」；`keep` 只随 raw JSON 保留，不参与展示。

## 非配方与暂不支持类型

`_DATA_TABLE_TYPES` 显式排除真实燃料、材料定义、世界生成与暂不支持类型，另有 `thermal:*_fuel` / `*_catalyst` 后缀规则和 `aether:*_placement_ban`。当前包括：

- TConstruct `material` / `material_fluid` / `material_melting` / `table_filling` / `basin_filling` / `melting_fuel`。
- IE generator_fuel、PNC fuel_quality/heat_properties、Cyclic generator_fluid、Thermal fuel/catalyst。
- IF laser_drill_ore/laser_drill_fluid、IEp reservoirs、Create Ore Excavation drilling/extracting。

既无输入也无输出的对象同样跳过；有输入无输出按 `parsed=0` 保留。

## 查询语义

- `get_recipes(item, direction=howto|uses, limit=8)` 签名不变，`item` 可接受物品、方块、流体或必要化学品 ID。
- `howto` 直接匹配 `item` / `block` / `fluid` / `gas` / `slurry` 输出；`uses` 直接匹配这些类型输入。
- `tag`、`fluid_tag`、`gas_tag` 分别通过 `item_tag`、`fluid_tag`、`gas_tag` 反查；泥浆只做完整 ID 直接匹配。
- 名称解析复用 `items` 表；方块标「方块」，流体优先显示中文/英文名并标「流体」，气体/泥浆显示完整 ID 与类型，避免错误借用流体译名。
- 物品数量显示 `×N`，流体/气体/泥浆显示 `N mB` 或「数量未知」；AE2 的未知数量 block 也显示「数量未知」。
- 按 `recipe_type` 分组，每类最多 2 条，总数默认 8（上限 20）；时间、条件配方和 KubeJS 降级保持既有行为。
- Thermal 物品输出按「Thermal 目标语义」显示保底与追加概率，不使用普通范围概率文案；流体输出不套用该分支。
- PNC `thermo_plant` / `fluid_mixer` / `refinery` 追加「压力/温度等条件以 JEI 为准」；Amadron 不追加。

## 失败与后续边界

- 单个 jar/JSON 或单条配方失败继续；未解析类型保留 `raw_json` 与「暂未解析」提示。
- 配方重建整体失败不阻断物品库，`stats["recipes"].status="failed"`。
- 1.21 NeoForge 结构见 #14；AE2 `properties` 的具体匹配规则不在当前静态摘要中展开。
- IEp `base_ingredient`、Thermal `tree_extractor` 等物品/方块侧长尾见 #10；MI/GTCEu/TR/EIO 等未安装模组不做半解析。

## 验证

- 离线：`tests/test_recipes.py` 94 例；在 AstrBot `.venv` 环境运行全量 249 项标准库 `unittest` 通过（系统 Python 缺少 `astrbot`，不能作为全量测试环境）。
- 真实数据只读扫描 + 临时副本：
  - CTI0.46：25,552 条逻辑配方；23 份有效 Rotary 声明拆成 46 条逻辑配方，Reaction 25、Washing 7。
  - CTI0.46 #13：7 条 Ad Astra conversion 与 10 条 AE2 entropy 全部 parsed；oil→fuel、water→oxygen、ice shard→cryo fuel、flowing water→snowball 及四类相变代表查询通过，线上库 SHA256 与 mtime 前后不变。
  - Ad Astra 1.20.1 refining / cryo_freezing 为官方 JSON 离线契约验证，不冒充真实 1.20.1 服务端实测。
  - CTI0.46 Thermal：310 个 `chance>1` 输出与原始 JSON 逐项一致；252 条 Insolator 均有流体输入。
  - Farming：28,343 条；发酵 15 条非空流体输出，3 条空输出不产生流体产物。
- 审计脚本：`.trellis/tasks/archive/2026-11/11-25-fluid-recipe-query/research/audit_fluid_coverage.py`，输出见 `cti-fluid-coverage.md` / `farming-fluid-coverage.md`；Thermal 审计见 `.trellis/tasks/11-29-thermal-output-water/research/audit_thermal_outputs.py`。
- #13 审计：`.trellis/tasks/11-30-ad-astra-ae2-recipe-semantics/research/audit_issue_13.py`，报告见同目录 `cti-validation.md`。
