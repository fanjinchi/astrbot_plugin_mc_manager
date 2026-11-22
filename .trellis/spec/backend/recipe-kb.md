# Recipe Knowledge Base Contract

> 配方知识库的跨层契约：数据来源、表结构、抽取规则、查询语义、降级措辞。

---

## Overview

配方知识库是 `items.db` 里的派生缓存（`recipe` / `recipe_input` / `recipe_output` / `item_tag`），
由 `/mc_kb_rebuild` 从 `mods/*.jar`、`world/datapacks/`、`kubejs/data/` 以及原版/Forge 基础包重建。
删掉 `items.db` 重跑 `/mc_kb_rebuild` 可完整恢复，不是任何一份真相。

代码落点：

| 层 | 文件 | 职责 |
|---|---|---|
| 扫描/抽取/落库 | `kb/recipes.py` | `scan()` / `rebuild()`；条件求值、槽位抽取、tag 展开 |
| 存储 | `kb/store.py` | `_SCHEMA` 里的四张表；`write_recipes()` 全量重建 |
| 查询/文案 | `kb/recipe_query.py` | `search()`、物品解析、分组、降级措辞 |
| 编排 | `kb/builder.py` | 物品统计后调用 `recipes.rebuild()`，失败只告警 |
| 门面 | `kb/__init__.py` | `KnowledgeBase.search_recipes()` |
| 装配 | `main.py` | `get_recipes` LLM 工具（免权限只读） |

---

## 数据来源

按加载顺序：

1. `libraries/net/minecraft/server/*/server-*-extra.jar`：原版 tag 与配方。
2. `libraries/net/minecraftforge/forge/*/forge-*-universal.jar`：Forge tag。
3. `libraries/net/neoforged/neoforge/*/neoforge-*-universal.jar`：NeoForge tag。
4. `mods/*.jar`（含 jar-in-jar）：`data/<ns>/recipes?/**.json`、`data/<ns>/tags/items?/**.json`。
5. `world/datapacks/*.zip` 与目录：同上；后处理，同名 recipe_id 覆盖前面的。
6. `kubejs/data/**`：KubeJS 生成的静态 datapack 配方；同样后处理。

覆盖是“先删后写”：处理一条 recipe 前先删同名旧记录（含条件拆分的 `#idx`），
新配方即使因 `forge:false` 禁用、写成 `{}` 或被过滤，也不再保留旧记录。

不读 KubeJS `server_scripts` 的 `event.add/remove`（运行时行为，静态无解）。

## 表结构

```sql
recipe(id, recipe_id UNIQUE, recipe_type, source_jar, time_ticks, xp, energy,
       conditional, parsed, raw_json)
recipe_input(recipe_pk, slot, role, kind, ref, count)
recipe_output(recipe_pk, slot, kind, ref, count_min, count_max, chance)
item_tag(tag, item_id)
```

- `recipe.recipe_id` 唯一；`parsed=0` 表示只存了 `raw_json`。
- `recipe_input.role ∈ input|tool|container`；`kind ∈ item|tag|fluid`。
- `recipe_output.kind ∈ item|fluid|tag`；`count_min/max/chance`。
- `item_tag(tag, item_id)` 是 tag 递归展开缓存。
- 不建 `pack` / `item_name` / `item_alias` / `recipe_category`：单服务器单库、复用 `items` 表、
  v1 不做别名、机器中文名用 `kb/recipe_query.py` 的 `_MACHINE_LABELS`。

## 抽取规则

### 输入

- 有 `pattern` + `key` 就按 shaped 展开（不按 type 字符串判断，覆盖 `bf_blockpack:crafting_shaped`、
  `create:mechanical_crafting` 等）；同字符出现 N 次合并 count=N。
- `twilightforest:uncrafting` 的 pattern/key 描述被反合成的配方，输入取 `ingredient`。
- `ars_nouveau:book_upgrade` 的序列化器只读 `ingredients`，pattern/key 是 datagen 遗留，忽略。
- `minecraft:smithing*`：`template`/`base`/`addition`。
- `ingredients` 列表 / `ingredient` 单值或数组 / `input` / `inputItem` / `cast` / `itemInput` /
  `base_ingredient` / `pattern_item`（单值或数组）/ `inputs` 列表。
- 多槽 `input` 类型（`industrialforegoing:dissolution_chamber`、`bloodmagic:alchemytable`、
  `youkaisfeasts:kettle`/`cuisine_ordered`/`unordered_cooking`/`immediate_soup`）逐项计入，
  重复项合并 count；其余类型的数组仍取第一个可解析项。
- `tool` → role=tool；`carrier`/`container` → role=container。
- `tconstruct:*` 的 `fluid` 作为输入。
- `create:sequenced_assembly`：基础 `ingredient` + `sequence` 子步骤的 `ingredients`；
  `transitionalItem` 不重复计入；sequence 材料按 `loops` 乘数量。
- 数组输入（任选其一）取第一个可解析项作为代表；顶层 `ingredient`/`input`/`cast`/`pattern_item`
  写成数组同样按此处理（多槽类型除外，见上）。
- 嵌套 `{"ingredient": ...}` 递归下钻（`ad_astra:nasa_workbench`、`tconstruct:swappable_modifier`）。

### 输出

- 键：`result`/`results`/`output`/`outputs`/`outputItem`/`byproduct`/`byproducts`/`secondary`；
  多个键同时存在时全部收集（例如 result + byproducts）。
- `stack` 下钻（apotheosis:salvaging）；`nbt.Item.id` 正则兜底（touhou altar），item/id 优先。
- 特殊：`aether:repairing` 输出=输入；`minecraft:smithing_trim` 输出=base；
  `kaleidoscope_tavern:pressing_tub` 流体输出；`meadow:woodcutting` 的 `outputItem`；
  `youkaisfeasts:immediate_soup` 的 `id`；`minecraft:stonecutting` 的字符串 result 用顶层 `count`，
  dict result 回退通用抽取。
- `{"tag": ...}` 输出保留 kind=tag；`howto` 查询会按 `item_tag` 反查成员。
- `create:sequenced_assembly` 的 chance 是权重池：概率 = chance / Σchance，缺省权重 1.0；
  落库前归一化。其它类型 >1 视为必定。

### 条件

- `forge:conditional`/`meadow:conditional` 拆包装：兼容复数 `recipes[]`（Forge）与单数 `recipe`（Meadow）。
- 包装器顶层 `conditions` 与 entry 级 `conditions` 都参与求值。
- `forge:false` → 丢弃；`forge:mod_loaded` 按已安装 modId 判定；
  `forge:not`/`forge:and`/`forge:or` 递归；其余（`*:config`、`tag_empty`、`item_exists`）→ unknown。
- unknown 保留并标 `conditional='unknown'`，查询文案加「条件配方，以游戏内为准」。
- 覆盖是「先删后写」：后处理来源（datapack/kubejs）的同名 recipe 先删旧记录（含 `#idx`），
  禁用（`forge:false`）、空（`{}`）、0 字节/坏 JSON 覆盖同样删除。

### 死配方与数据表

- 死配方按 **recipe type 的命名空间** 判断：类型所属 mod 没装 → 跳过。
  不能按配方文件命名空间判断（数据包会用任意命名空间，实测 Farming 有 273 条 `data/conditional/`）。
- 无命名空间的 type（如 `stonecutting`）按 `minecraft` 处理。
- 数据表黑名单 + 「既无输入也无输出」启发式跳过；有输入无输出 → `parsed=0` + `raw_json`。

### tag

- 读 `data/<ns>/tags/items?/**.json`，`values` 支持字符串与 `{"id":...}`。
- 同名 tag 默认追加（`replace=false`），只有 `replace=true` 才整体替换。
- 递归展开 `#tag`，DFS + visited 防环；落 `item_tag`。

## 查询语义

- `resolve_item`：含 `:` 直接当 ID；否则精确名（英文名大小写不敏感）→ 子串；多候选返回列表让 LLM 追问。
- `howto`：`recipe_output` 的 item 命中，或 tag 输出命中（`item_tag` 反查）；`SELECT DISTINCT` 去重。
- `uses`：`recipe_input` 的 item 命中，或 tag 命中（`item_tag` 反查）。
- 分组：按 `recipe_type`，每类最多 2 条，总数默认 8（上限 20）。
- 文案：机器中文名 + 输入/输出 + 数量/概率/时间；未解析类型单独提示；
  KubeJS 目录存在时提示「以游戏内 JEI 为准」。

## 失败与降级

- 单个 jar/JSON 解析失败 → 计数 + 告警，继续；单条配方抽取异常被 `scan()` 捕获，不中断整次扫描。
- 配方重建整体失败 → 物品库保留，`stats["recipes"].status="failed"`，`/mc_kb_status` 显示。
- 未解析类型 → `parsed=0` + `raw_json`；查询区分「没有配方」与「暂未解析」。
- 死配方 → 不落库。

## 验证

- 离线：`tests/test_recipes.py`（49 例：抽取/条件/tag 合并与 replace/Forge 与原版 tag/查询/分组/降级/异常隔离）。
- 真实数据（只读扫描，2026-11-21）：
  - CTI0.46：26,829 条 / 254 种入库类型 / 406 种原始类型 / 28,144 条 tag 展开 / 3.0 秒。
  - Farming：28,341 条 / 126 种入库类型 / 193 种原始类型 / 38,030 条 tag 展开 / 3.3 秒。
- 全量：`/home/guigui/code/AstrBot/.venv/bin/python -m unittest discover -s tests`（195 项通过）。
