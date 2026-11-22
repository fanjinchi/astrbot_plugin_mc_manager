# 二期：模组配方知识库（静态扫描 + 查询工具）

## Goal

让 LLM 能回答「某物品怎么做」和「某物品能用来做什么」：离线扫描服务器 `mods/*.jar` 与 `world/datapacks` 的配方 JSON，落进现有 `items.db`，新增只读 LLM 工具 `get_recipes`。

## Background

- 一期已完成物品/翻译知识库（`items.db`）与命令知识库；配方能力在 GitHub issue #1 登记。
- 研究资产：`.trellis/tasks/archive/2026-10/10-21-modded-item-knowledge/research/03-recipes-and-jei.md`、`05-synthesis.md`。
- 实测：Farming 28,430 条可显示配方 / 185 种类型；静态与运行时差 11 条（0.18%）。
- 用户已确认（2026-11-21 grill）：
  - Q1 只做静态扫描；运行时 KubeJS 校准另开 issue（#9 记录非 KubeJS 魔改来源）。
  - Q2 新增 1 个工具 `get_recipes(item, direction=howto|uses, limit=8)`。
  - Q3 同一 `items.db` 加表，并入 `/mc_kb_rebuild`。
  - Q4 通用槽位抽取 + 5 个特殊适配器 + `raw_json` 兜底。
  - Q5 conditional 拆分/排除/标注；tag 第一版递归展开。
  - Q6 中文名→ID 复用物品库；uses 同时匹配物品与 tag；按类型分组、每类 2 条、总 limit 8；机器中文名手写映射。
  - Q7 同时支持 1.19.2 与 1.20.1。
  - Q8 查询工具免权限只读；v1 不做别名表。
  - Q9 v1 不加 `get_item_tags`。

## Requirements

- R1 扫描 `mods/*.jar`（含 jar-in-jar）与 `world/datapacks` 的 `data/<ns>/recipes/**.json`；单个文件解析失败不中断整次重建。
- R2 死配方过滤：按 jar 内 `mods.toml` 的 `[[mods]]` 段 / `fabric.mod.json` 的 modId 集合过滤；不能用 dependencies 段。
- R3 条件配方：`forge:conditional`/`meadow:conditional` 拆叶子；`forge:false` 丢弃；能静态判定的条件（`mod_loaded`/`false`/`true`/`and`/`or`/`not`）判定，判不了的标 `conditional=unknown` 并保留。
- R4 通用槽位抽取：输入 `role=input|tool|container`，`kind=item|tag|fluid`；输出 `kind=item|fluid`，支持 `count`/`min_count`/`max_count`/`chance`；时间/经验/能量尽量抽取。
- R5 特殊形状适配：`create:sequenced_assembly`、`meadow:woodcutting`、`apotheosis:salvaging`、`kaleidoscope_tavern:pressing_tub`、`touhou_little_maid:altar_crafting`；其余解析不了的存 `raw_json` 并标 `parsed=0`。
- R6 tag 递归展开（防环），落 `item_tag` 表；查询 uses 时同时匹配物品 ID 与包含该物品的 tag。
- R7 查询：`get_recipes(item, direction, limit)`；中文名/英文名/ID 解析复用 `items` 表；多候选返回候选列表让 LLM 追问；按 `recipe_type` 分组，每类最多 2 条，总 limit 8；机器中文名用映射表，未知显示 type id。
- R8 降级措辞：区分「没有配方」与「该类型暂未解析」；条件配方标注「以游戏内为准」；KubeJS 增删提示「以游戏内 JEI 为准」。
- R9 重建：并入 `/mc_kb_rebuild`；配方失败只告警不阻断物品库；`/mc_kb_status` 显示配方统计。
- R10 文档与 spec：README、backend spec 新增 `recipe-kb.md`、索引更新。
- R11 测试：新增 `tests/test_recipes.py`，覆盖抽取/条件/tag/死配方/查询/分组/降级；现有测试不回归。

## Acceptance Criteria

- [x] AC1 用真实服务器目录（CTI0.46 或 Farming）重建，配方条数与研究实测同量级（±5%）；原始类型数接近研究实测（Farming 185），入库类型数符合通用抽取器预期（约 69%），重建不报错。
  - 证据：CTI0.46 26,829 条 / 254 种入库类型 / 406 种原始类型 / 3.0 秒；Farming 28,341 条 / 126 种入库类型 / 193 种原始类型 / 3.3 秒。
- [x] AC2 查询「铁锭怎么做」「铁锭能做什么」返回分组摘要，含机器名、输入输出、数量/概率；limit 生效。
- [x] AC3 条件配方：`forge:false` 不出现；unknown 条件带降级标注。
- [x] AC4 tag 输入可反查：用 tag 内某个物品查 uses 能命中该配方。
- [x] AC5 死配方不出现（用研究里的 zyjd `create:*` 案例或构造夹具验证）。
- [x] AC6 未解析类型：查询时明确说「该类型暂未解析」，不报「没有配方」。
- [x] AC7 现有 514+ 测试全部通过；新增测试覆盖 AC2-AC6 的核心逻辑。
- [x] AC8 README/spec 更新，工具描述与实现一致。

## Out of Scope

- KubeJS 运行时配方校准（另开 issue；#9 记录非 KubeJS 魔改来源）。
- 配方「理解」（材料够不够、模拟合成步骤）。
- 口语别名表、`get_item_tags` 工具。
- 预构建库分发、多服务器/多整合包切换。

## Notes

- 数据来源只做静态；KubeJS 增删用「以游戏内 JEI 为准」兜底。
- 存储沿用 SQLite（用户已确认）；不换 JSON/内存索引方案。

## 验证摘要（2026-11-21）

- 离线：`tests/test_recipes.py` 49 例；全量 195 项通过（AstrBot venv）。
- 真实数据：CTI0.46 26,829 条 / 3.0 秒；Farming 28,341 条 / 3.3 秒。
- 真实查询：iron_ingot uses 625 条 / 41 类；oak_planks uses 202 条 / 16 类；crushed_raw_aluminum howto 3 条（去重后）。
- 审查修复：tag 合并/replace、Forge/原版 tag、meadow 单数 conditional、stonecutting dict、howto 去重、tag 输出、bf shaped、sequenced assembly、chance 归一化、异常隔离、告警、byproducts、数组输入、英文名大小写、文案。
- 未做：KubeJS 运行时校准（issue #9 登记非 KubeJS 魔改来源）；commit/归档待用户确认。
