# 设计：模组配方知识库

## 1. 结论

在现有 `items.db` 上加三张配方表 + 一张 tag 展开表；新增 `kb/recipes.py`（扫描/抽取/落库）与 `kb/recipe_query.py`（查询/文案）；`builder.rebuild` 在物品落库后调用配方重建，失败只告警；`KnowledgeBase` 暴露 `search_recipes`；`main.py` 新增 `get_recipes` 工具。

## 2. 数据模型

### 2.1 表结构（items.db，SCHEMA_VERSION 2）

```sql
CREATE TABLE IF NOT EXISTS recipe (
  id INTEGER PRIMARY KEY,
  recipe_id TEXT NOT NULL UNIQUE,      -- create:crushing/aluminum_ore
  recipe_type TEXT NOT NULL,           -- create:crushing
  source_jar TEXT,
  time_ticks INTEGER,
  xp REAL,
  energy REAL,
  conditional TEXT NOT NULL DEFAULT 'passed',  -- passed|unknown
  parsed INTEGER NOT NULL DEFAULT 1,   -- 0 = 只存了 raw_json
  raw_json TEXT
);
CREATE TABLE IF NOT EXISTS recipe_input (
  recipe_pk INTEGER NOT NULL REFERENCES recipe(id) ON DELETE CASCADE,
  slot INTEGER NOT NULL,
  role TEXT NOT NULL,                  -- input|tool|container
  kind TEXT NOT NULL,                  -- item|tag|fluid
  ref TEXT NOT NULL,
  count INTEGER NOT NULL DEFAULT 1,
  PRIMARY KEY (recipe_pk, slot, role, kind, ref)
);
CREATE TABLE IF NOT EXISTS recipe_output (
  recipe_pk INTEGER NOT NULL REFERENCES recipe(id) ON DELETE CASCADE,
  slot INTEGER NOT NULL,
  kind TEXT NOT NULL,                  -- item|fluid|tag
  ref TEXT NOT NULL,
  count_min INTEGER NOT NULL DEFAULT 1,
  count_max INTEGER NOT NULL DEFAULT 1,
  chance REAL NOT NULL DEFAULT 1.0,
  PRIMARY KEY (recipe_pk, slot)
);
CREATE TABLE IF NOT EXISTS item_tag (
  tag TEXT NOT NULL,
  item_id TEXT NOT NULL,
  PRIMARY KEY (tag, item_id)
);
CREATE INDEX IF NOT EXISTS ix_in_ref ON recipe_input(ref);
CREATE INDEX IF NOT EXISTS ix_in_tag ON recipe_input(kind, ref);
CREATE INDEX IF NOT EXISTS ix_out_ref ON recipe_output(ref);
CREATE INDEX IF NOT EXISTS ix_rec_type ON recipe(recipe_type);
CREATE INDEX IF NOT EXISTS ix_tag_item ON item_tag(item_id);
```

- 不建 `pack`：一个服务器一个库；`source_jar` 足够溯源。
- 不建 `item_name`：复用 `items` 表。
- 不建 `item_alias`：v1 不做。
- 不建 `recipe_category`：机器中文名用代码内映射表（约 30 条），未知显示 type id；未来运行时 catalyst dump 再加表。
- `raw_json` 只在 `parsed=0` 时写，控制库体积。

### 2.2 重建事务

- 配方先写（`store.write_recipes`），物品随后写（现有 `store.write`），两个事务；配方失败不影响物品库。
- 配方失败：捕获异常，`stats["recipes"] = {"status":"failed","error":...}`，物品库保留；`/mc_kb_status` 显示告警。
- 配方成功：`stats["recipes"] = {"status":"published","count":...,"types":...,"inputs":...,"outputs":...,"tags":...,"unparsed":...,"dead":...,"conditional_unknown":...}`。

## 3. 扫描与抽取

### 3.1 扫描范围

- 基础包：`libraries/net/minecraft/server/*/server-*-extra.jar`（原版 tag/配方）、
  `libraries/net/minecraftforge/forge/*/forge-*-universal.jar`（Forge tag）、
  `libraries/net/neoforged/neoforge/*/neoforge-*-universal.jar`（NeoForge tag）。
- `mods/*.jar`（含 jar-in-jar 一层，复用 `scanner._iter_jars` 的思路）。
- `world/datapacks/*.zip` 与 `world/datapacks/*/`（如果存在）。
- `kubejs/data/**`（KubeJS 生成的静态 datapack 配方）。
- 配方路径正则：`^data/([^/]+)/recipes?/(.+)\.json$`。
- tag 路径：`^data/([^/]+)/tags/(items?|blocks?|fluids?|entity_types?)/(.+)\.json$`，v1 只展开 `items`/`item`。
- 顺序：基础包 → mods → datapacks → kubejs；后处理的同名 recipe_id 覆盖前面的。
- 覆盖是“先删后写”：处理前删同名旧记录（含 `#idx`），禁用（`forge:false`）/空（`{}`）/0 字节/坏 JSON 覆盖同样删除。

### 3.2 死配方过滤

- 每个 jar 读 `META-INF/mods.toml` / `META-INF/neoforge.mods.toml` 的 `[[mods]]` 段
  （复用 `scanner._parse_mods_toml`）与 `fabric.mod.json` 的 `id`，得到 `installed_mods`。
- 死配方按 **recipe type 的命名空间** 判断：类型所属 mod 没装 → 跳过并计数 `dead`。
  不能按配方文件命名空间判断（数据包会用任意命名空间，实测 Farming 有 273 条 `data/conditional/`）。
- 无命名空间的 type（如 `stonecutting`）按 `minecraft` 处理。

### 3.3 条件求值

`_eval_conditions(conds, installed_mods) -> "passed"|"failed"|"unknown"`：

- `forge:false` → failed；`forge:true` → passed。
- `forge:mod_loaded` → modid 在 installed_mods 则 passed，否则 failed。
- `forge:not` → 对 value 取反（failed↔passed，unknown 保持）。
- `forge:and` → 全 passed 才 passed；任一 failed 则 failed；否则 unknown。
- `forge:or` → 任一 passed 则 passed；全 failed 则 failed；否则 unknown。
- 其他（`*:config`、`forge:tag_empty`、`forge:item_exists` 等）→ unknown。

包装器 `forge:conditional`/`meadow:conditional`：

- 兼容复数 `recipes[]`（Forge）与单数 `recipe`（Meadow）。
- 包装器顶层 `conditions` 与 entry 级 `conditions` 都参与求值。
- conditions 求值 failed → 丢弃；passed/unknown → 递归处理 `recipe`。
- 叶子带 `conditions` 时同样求值；unknown 标 `conditional='unknown'`。

### 3.4 输入抽取

按形状优先，再通用回退：

1. 有 `pattern` + `key` 就按 shaped 展开（不按 type 字符串判断，覆盖 `bf_blockpack:crafting_shaped`、
   `create:mechanical_crafting` 等）；同一字符出现 N 次 → count=N；空格跳过。
   `twilightforest:uncrafting` 取 `ingredient`；`ars_nouveau:book_upgrade` 只读 `ingredients`（pattern/key 是遗留）。
2. `minecraft:smithing*`：`template`/`base`/`addition`。
3. `ingredients` 列表 → 逐项。
4. `ingredient` 单值。
5. `input` / `inputItem` / `cast` / `itemInput` / `base_ingredient` / `pattern_item` 单值或数组。
6. `inputs` 列表 → 逐项。
7. `tconstruct:*` 的 `fluid` 作为输入。
8. `tool` 列表 → role='tool'。
9. `carrier` / `container` → role='container'。
10. `sequence`（create:sequenced_assembly）：基础 `ingredient` + 每个子步骤的 `ingredients`；
    `transitionalItem` 不重复计入；sequence 材料按 `loops` 乘数量。
11. 数组输入（任选其一）取第一个可解析项作为代表；顶层 `ingredient`/`input`/`cast`/`pattern_item` 写成数组同样按此处理。
12. 多槽 `input` 类型（`industrialforegoing:dissolution_chamber`、`bloodmagic:alchemytable`、
    `youkaisfeasts:kettle`/`cuisine_ordered`/`unordered_cooking`/`immediate_soup`）逐项计入，重复项合并 count。

`_ref_of(x)`：

- 字符串：`#` 开头 → tag；否则 item。
- dict：`item`/`tag`/`fluid`/`id` 键；`ingredient` 键递归下钻（部分模组多包一层）；`nbt.Item.id` 正则兜底。
- `{"type":"minecraft:item","nbt":{...}}` → 正则取 `"id"`。

`_count_of(x)`：`count` → `min_count` → 1。

### 3.5 输出抽取

收集键：`result`、`results`、`output`、`outputs`、`outputItem`、`byproduct`、`byproducts`、
`secondary`、`id`（immediate_soup）；多个键同时存在时全部收集（例如 result + byproducts）。

- 值为 list → 逐项；dict → 单条；str → 单条。
- dict 里有 `stack` → 下钻。
- dict 里有 `nbt` → 正则取 `Item.id`（仅兜底：item/id 优先，避免附魔书取成附魔 id）。
- `aether:repairing` → 输出 = 输入本身。
- `minecraft:smithing_trim` → 输出 = base。
- `kaleidoscope_tavern:pressing_tub` → 输出 kind='fluid'，ref=`fluid`，count=`fluid_amount`。
- `meadow:woodcutting` → `outputItem` + `outputAmount`。
- `apotheosis:salvaging` → `outputs[].stack` + min/max。
- `minecraft:stonecutting` 的字符串 result 用顶层 `count`；dict result 回退通用抽取。
- `{"tag": ...}` 输出保留 kind='tag'；`howto` 查询按 `item_tag` 反查成员。
- `create:sequenced_assembly` → `results`（顶层），sequence 子步骤的输出不单独算配方；
  chance 是权重池：概率 = chance / Σchance，缺省权重 1.0，落库前归一化；其它类型 >1 视为必定。

`_out_of(x)` 返回 `(kind, ref, count_min, count_max, chance)`。

### 3.6 时间/经验/能量

- time：`processingTime`/`cookingtime`/`cookingTime`/`time`/`duration`/`ticks`/`repairTime`/`burnTime`。
- xp：`experience`/`xp`/`exp`。
- energy：`energy`/`fe_per_tick`/`power`/`energyRequired`。

### 3.7 数据表过滤

- 黑名单：`crockpot:food_values`、`aether:*_placement_ban`、`quark:mixed_exclusion`、`jeed:effect_provider`、`jeed:potion_provider`、`apotheosis:keep_nbt_enchanting`、`apotheosis:add_sockets`、`apotheosis:spawner_modifier`、`farmersdelight:food_serving`、`crockpot:parrot_feeding`、`createaddition:liquid_burning`。
- 启发式：既无输入也无输出 → 跳过（不落库）。
- 有输入无输出 → `parsed=0` + raw_json（可能是未解析类型）。

### 3.8 tag 展开

- 读 `data/<ns>/tags/items/**.json`（兼容 `tags/item`），`values` 支持字符串与 `{"id":...,"required":false}`。
- 同名 tag 默认追加（`replace=false`），只有 `replace=true` 才整体替换。
- 递归展开 `#tag` 引用，DFS + visited 防环。
- 落 `item_tag(tag, item_id)`（展开后的成员）；查询时按成员反查，不保留 `tag -> 直接值`。
- 循环引用 → 告警并跳过该分支；已展开的部分保留。

## 4. 查询

### 4.1 物品解析

`resolve_item(keyword)`：

1. 含 `:` → 直接当 ID。
2. 精确匹配 `items.name_zh` 或 `name_en`（英文名大小写不敏感）；1 条 → 用；多条 → 候选列表。
3. 子串匹配（LIKE，转义 `%`/`_`）；1 条 → 用；多条 → 候选列表。
4. 0 条 → 未找到。

### 4.2 howto / uses

- `howto(item_id)`：`recipe_output` 的 item 命中，或 tag 输出命中（`item_tag` 反查）；`SELECT DISTINCT` 去重。
- `uses(item_id)`：`recipe_input` 中 `kind='item' AND ref=item_id`，或 `kind='tag' AND ref IN (SELECT tag FROM item_tag WHERE item_id=?)`。
- 排序：同类型内时间短优先 → recipe_id。
- 分组：按 `recipe_type`；每类最多 2 条；总数 limit 8（默认）。
- 统计：总条数、涉及类型数；未解析条数（`parsed=0`）单独提示。

### 4.3 文案

```
找到 N 条「X」相关配方（怎么做/用途）：
共 N 条，涉及 M 类机器，这里每类给 2 条：

【工作台】minecraft:crafting_shaped
- 输入：铁锭 ×5 → 输出：铁块 ×1
...
（只显示前 8 条，可用更精确的关键词）
（另有 K 条配方类型暂未解析，未参与匹配；以游戏内 JEI 为准）
```

- 输入/输出名称：join `items` 表拿 `name_zh`/`name_en`；tag 显示 `#tag（如 iron_ingot 等 N 种）`。
- 概率 <1 显示 `75%`；min/max 不同显示 `1~3`。
- 条件 unknown 显示 `（条件配方，以游戏内为准）`。
- 未找到：区分「没有配方」与「该类型暂未解析」。

## 5. 集成点

- `kb/store.py`：`SCHEMA_VERSION=2`；`_SCHEMA` 加表；新增 `write_recipes(db_path, recipes, item_tags)`；`is_built` 不变。
- `kb/recipes.py`：`scan(server_dir) -> RecipeScan`；`rebuild(server_dir, db_path, log=None) -> dict`。
- `kb/builder.py`：先 `recipes.rebuild` 写配方，再 `store.write` 写物品；异常捕获写 `stats["recipes"]`。
- `kb/__init__.py`：`KnowledgeBase.search_recipes(keyword, direction, limit)`。
- `kb/recipe_query.py`：`search(db_path, keyword, direction, limit)` + `format_*`。
- `kb/query.py`：`format_rebuild`/`format_status` 增加配方行。
- `main.py`：新增 `get_recipes` 工具（免权限，只读），docstring 说明 howto/uses。
- `README.md`、`.trellis/spec/backend/recipe-kb.md`、`index.md`。
- `tests/test_recipes.py`。

## 6. 失败与降级

- 单个 jar/JSON 解析失败 → 计数 + 告警，继续；单条配方抽取异常被 `scan()` 捕获，不中断整次扫描。
- 配方重建整体失败 → 物品库保留，`stats["recipes"].status="failed"`，`/mc_kb_status` 显示。
- 未解析类型 → `parsed=0` + raw_json；查询提示「暂未解析」。
- KubeJS 增删 → 文案「以游戏内 JEI 为准」。
- 死配方 → 不落库。

## 7. 取舍

- 独立扫描（实测约 3s）而不是复用物品扫描：失败隔离、代码解耦；总重建约 9s。
- 不建 `recipe_category` 表：v1 用代码映射，少一张表；未来运行时 catalyst 再加。
- 不建 `pack` 列：单服务器单库；多包切换不在范围。
- `raw_json` 只存未解析：控制体积；已解析配方不需要原文。
