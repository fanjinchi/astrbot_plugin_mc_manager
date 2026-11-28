# 设计：流体配方解析与查询闭环

## 1. 结论与边界

保留现有静态扫描、SQLite 派生缓存和唯一 `get_recipes` 工具，不建立第二套流体知识库。改动集中在现有抽取、存储、查询与文案链路；通用流体格式和双向/化学品语义分成两个端到端子任务，父任务负责跨整合包集成验收。

## 2. 事实归属

| 事实 | 唯一 owner | 引用方 |
|---|---|---|
| 用户需求、范围与验收 | 父任务 `prd.md` | 两个子任务、最终检查 |
| 共享槽位、数据库、查询与降级契约 | 本文 §3-§6 | 两个子任务 |
| 通用流体形状与常规单向配方适配 | `.trellis/tasks/11-25-fluid-recipe-core/design.md` | 父任务集成验收 |
| 气体、泥浆与 Rotary 拆分 | `.trellis/tasks/11-25-chemical-recipe-semantics/design.md` | 父任务集成验收 |
| 各子任务执行清单与门禁 | 子任务 `implement.md` | 父任务集成验收 |
| 验证命令与真实查询集 | 父任务 `implement.md` §5-§6 | 两个子任务 |
| 真实样本和审计证据 | `research/fluid-recipe-audit.md` | 测试夹具与真机验证 |

## 3. 共享槽位契约

- 继续使用 `recipe_input` / `recipe_output`，槽位由角色、类型、资源 ID、数量组成，不为流体另建平行配方表。
- 输入角色保持 `input|tool|container`。本任务新增资源类型仅限目标配方需要的 `fluid|fluid_tag|gas|gas_tag|slurry`，既有 `item|tag` 语义不变。
- 类型由显式字段上下文决定：流体字段中的 `id` 是流体，Amadron 由 `type: FLUID|ITEM` 区分；禁止把全部 `id+amount` 全局推断成流体。
- 流体、气体和泥浆数量统一按 mB 展示；已知数量保存整数值，缺失数量沿用 0 表示未知。`minecraft:empty` 或非正数量流体不形成槽位。
- 流体输入输出两侧的 SNBT 使用同一解析规则；输出复用输入已有的 `FluidName` / `Amount` 识别，不维护第二套正则。
- 同时具有明确 `fluid` ID 和 `fluidTag` 的输出优先明确 ID；燃料数据表、条件表达式中的 `fluidTag` 不作为配方槽位。

## 4. 存储与标签契约

- `SCHEMA_VERSION` 升到 3，新增 `fluid_tag(tag, fluid_id)`、`gas_tag(tag, gas_id)` 及各自成员索引；不重用 `item_tag`，避免同名标签串查。
- 扫描收集 `tags/items`、`tags/fluids`，以及 Mekanism 气体标签的真实嵌套路径 `data/<pack>/tags/mekanism/gas/<name>.json`（`tags/` 下多一层标签命名空间 `mekanism`，标签 ID 为 `mekanism:<name>`，如 `mekanism:deuterium`，成员是 `mekanismgenerators:deuterium`）；使用三套独立原始映射，分别递归展开、处理 `replace`、防环并落各自表。
- 现有 `TAG_RE` 只覆盖 `tags/<type>/` 的直接路径（items/fluids 等），气体标签多一层 `mekanism/gas/`，必须单独识别后再复用同一展开函数；不得把 `infuse_type` / `slurry` 标签落进 `gas_tag`。
- 物品、流体、气体 tag 不得共享原始映射；标签名不能冒充成员 ID（`forge:milk` 物品/流体同名，`mekanism:deuterium` 标签名与成员 ID 不同）。
- `write_recipes()` 在同一事务中全量重建三类标签和配方表；重复重建保持幂等。
- 线上旧库必须先重建再使用新查询。代码部署后的离线验证只写临时库，不主动重建线上库。

## 5. 查询与展示契约

- 保持 `get_recipes(item, direction=howto|uses, limit=8)` 的函数签名和免权限只读属性；参数名 `item` 为兼容保留，文档明确可接受物品、流体或必要化学品 ID。
- `howto` 直接匹配物品、流体、气体、泥浆输出；`uses` 直接匹配这些类型的输入。
- 物品、流体、气体 tag 分别通过 `item_tag`、`fluid_tag`、`gas_tag` 反查；泥浆只承诺完整 ID 直接匹配，不新增泥浆标签体系。
- 名称解析继续复用 `items` 表。流体展示优先中文名/英文名并标注“流体”；气体、泥浆显示完整 ID 和对应类型，避免错误借用流体译名。
- 数量文案对 mB、未知数量和物品个数分别处理；现有概率、时间、条件配方、分组与 `limit` 行为保持不变。
- 有压力/温度条件的 PneumaticCraft 目标类型（`thermo_plant`、`fluid_mixer` 等）追加“压力/温度等条件以 JEI 为准”的降级提示；Amadron 交易没有这类条件，不追加。不在本轮扩展条件表结构。

## 6. 逻辑配方与覆盖

- 普通声明保持一条 JSON 叶子对应一条逻辑配方。
- Rotary 是共享契约允许的多逻辑配方例外：利用现有多叶子编号与覆盖清理机制生成两个方向，不能新增无法被同名覆盖清理的特殊后缀。
- 每个方向的输入和输出独立计算；气体标签通过成员反查，不影响逻辑配方的方向。查询只能看到该方向的材料与产物。
- 其他多输入输出配方仍表示所有列出的材料共同产生所有列出的产物，不因本任务改变语义。

## 7. 失败与兼容

- 单条坏 JSON 或抽取异常继续隔离；未解析配方继续保留 `raw_json` 和降级提示。
- 空流体跳过若导致没有有效输入输出，沿用数据表/空配方过滤；有物品侧时仍保留物品配方。
- 新查询遇到未重建的旧 schema 时沿用现有“请重建知识库”错误面，不尝试在线迁移正在使用的数据库。
- 该错误面依赖查询 SQL 始终引用 `fluid_tag` 和 `gas_tag`（物品查询也走同一条语句）：未重建的旧库因此落到 `sqlite3.Error`，而不是静默返回不完整的空结果。新增缺表回归用例固定这一行为。
- 重建中途失败可能留下空标签表和旧配方行；该状态由 `/mc_kb_status` 的配方失败态提示，查询层不做额外迁移或探测。
- Ad Astra 三种比例转化在完整比例语义落地前作为不支持类型跳过，避免字符串流体被当成物品；不在本任务伪造固定 mB 数量。
- KubeJS 静态覆盖与动态运行时行为的边界不变。

## 8. 验证缝

- 单元测试优先走 `recipes.scan()` 和 `recipe_query.search()` 两个现有公共缝，分别验证 JSON→逻辑配方和玩家问题→查询文案。
- 真实验证在临时数据库上执行同样的查询函数，而不是只检查私有解析函数或数据库行数。
- 真实服务端目录只读；临时库查询覆盖父任务 PRD 的 AC1-AC7、AC11，全量回归与文档覆盖 AC8-AC10。
