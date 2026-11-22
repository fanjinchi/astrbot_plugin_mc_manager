# 实施计划：模组配方知识库

## 0. 前置

- [x] 读 `.trellis/spec/backend/index.md`、`directory-structure.md`、`error-handling.md`、`quality-guidelines.md`、`database-guidelines.md`。
- [x] 确认工作区干净、当前任务 `11-21-modded-recipe-kb`。

## 1. 数据层

- [x] `kb/store.py`：`SCHEMA_VERSION=2`；加 `recipe`/`recipe_input`/`recipe_output`/`item_tag` 表与索引；新增 `write_recipes`。
- [x] 验证：`python3 -c "import kb.store"`；临时库建表成功。

## 2. 扫描与抽取

- [x] 新建 `kb/recipes.py`：
  - [x] `_iter_recipe_sources(server_dir)`：mods jar + datapacks。
  - [x] `_installed_mods(z)`：mods.toml `[[mods]]` + fabric.mod.json。
  - [x] `_eval_conditions`。
  - [x] `_leaves`（conditional 拆分）。
  - [x] `_ref_of` / `_count_of` / `_out_of` / `_time_of` / `_xp_of` / `_energy_of`。
  - [x] `_extract_inputs` / `_extract_outputs`（含 5 个特殊适配器）。
  - [x] `_scan_tags` + `_expand_tags`（防环）。
  - [x] `scan(server_dir)` → `RecipeScan`。
  - [x] `rebuild(server_dir, db_path, log)` → stats。
- [x] 验证：用真实服务器目录跑 `recipes.scan`，打印条数/类型数/未解析/死配方；与研究报告对比。

## 3. 查询层

- [x] 新建 `kb/recipe_query.py`：`resolve_item`、`search`、`format_howto`、`format_uses`、`format_not_found`。
- [x] `kb/query.py`：`format_rebuild`/`format_status` 加配方统计。
- [x] 验证：临时库插入夹具，跑 howto/uses/多候选/未解析/条件配方。

## 4. 集成

- [x] `kb/builder.py`：物品落库后调用 `recipes.rebuild`，异常捕获。
- [x] `kb/__init__.py`：`KnowledgeBase.search_recipes`。
- [x] `main.py`：`get_recipes` 工具 + docstring。
- [x] 验证：`python3 -m compileall`；导入冒烟；`/mc_kb_rebuild` 回执含配方统计。

## 5. 测试

- [x] `tests/test_recipes.py`：夹具 jar（shaped/smelting/conditional/forge:false/tag/死配方/未解析/特殊类型）+ 查询断言。
- [x] 验证：`python3 -m unittest discover -s tests -v` 全绿。

## 6. 文档与 spec

- [x] `.trellis/spec/backend/recipe-kb.md` + `index.md` 索引。
- [x] `README.md`：工具说明、重建时间、降级措辞。
- [x] 验证：`git diff --check`；文档与实现一致。

## 7. 真实数据验证

- [x] 用 CTI0.46 或 Farming 的 mods 目录跑一次重建（只读扫描，不写服务器）。
- [x] 记录条数、类型数、耗时、未解析/死配方数量。
- [x] 用真实物品查 howto/uses，人工核对 3~5 条配方。

## 8. 收尾

- [x] `ruff format`/`ruff check` 改动文件。
- [x] 全量测试。
- [x] 更新 journal、归档任务（用户确认后）。

## 验证记录（2026-11-21）

- 离线：`tests/test_recipes.py` 49 例通过；全量 `/home/guigui/code/AstrBot/.venv/bin/python -m unittest discover -s tests` 195 项通过。
- 真实数据（只读扫描）：
  - CTI0.46：26,829 条 / 254 种入库类型 / 406 种原始类型 / 28,144 条 tag 展开 / 1,494 条未解析 / 3.0 秒。
  - Farming：28,341 条 / 126 种入库类型 / 193 种原始类型 / 38,030 条 tag 展开 / 20 条未解析 / 3.3 秒。
- 真实查询（复制线上 items.db 到临时目录 + 写入 CTI 配方）：
  - `minecraft:iron_ingot` uses：625 条 / 41 类机器（Forge tag 补齐后）。
  - `minecraft:oak_planks` uses：202 条 / 16 类机器（原版 planks tag 补齐后）。
  - `create:crushed_raw_aluminum` howto：3 条（DISTINCT 去重后）。
- 审查修复（2026-11-21）：tag 合并/replace、Forge/原版 tag、meadow 单数 conditional、stonecutting dict、
  howto 去重、tag 输出、bf shaped、sequenced assembly、chance 归一化、异常隔离、告警、byproducts、
  数组输入、英文名大小写、文案；新增 12 个回归用例（31 例）。
- 审查修复第二轮（2026-11-21）：顶层 list 输入、嵌套 `ingredient`、pattern+key 不再早返回、
  twilightforest uncrafting 特判、显式 chance 1.0、KubeJS/datapack 覆盖先删后写（含 `#idx`）；
  新增 12 个回归用例（43 例）。
- 审查修复第三轮（2026-11-21）：多槽 `input` 类型逐项计入、序列组装 chance 权重池归一化、
  0 字节/坏 JSON 覆盖删旧记录、ars_nouveau 忽略 pattern/key；新增 4 个回归用例（47 例）。
- 审查修复第四轮（2026-11-22）：nbt 输出兜底顺序（item/id 优先，附魔书不再取成附魔 id）；
  新增 2 个回归用例（49 例）。
- 已知边界：KubeJS `server_scripts` 运行时增删未覆盖（#9 非 KubeJS 来源、#11 运行时校准评估）；
  未解析类型 1,494 条（CTI）/ 20 条（Farming）以「暂未解析」降级。
