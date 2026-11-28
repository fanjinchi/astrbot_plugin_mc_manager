# 实施：双向与化学品语义适配

阻塞于 `.trellis/tasks/11-25-fluid-recipe-core/`，未完成前不开始。
验证命令与真实问题集的唯一来源是父任务
`.trellis/tasks/11-25-fluid-recipe-query/implement.md` §5-§6（本文件不重复命令）。

## 1. 前置门禁

- core 子任务验收通过：schema v3、直接资源查询、流体/气体标签展开与 mB 文案已在位。
- 只补 reaction / washing / rotary 的目标形状；不扩展泥浆标签或其他化学品体系。

## 2. 执行清单

- [x] 增加 Reaction 气体与 `itemOutput`、Reaction `itemInput.amount`、Washing 泥浆、Rotary 两方向及 `gasInput.tag` 成员反查、同名覆盖/禁用/空覆盖的失败用例；另验证其他 Mekanism 类型普通物品数量未改。
- [x] 在 `kb/recipes.py` 增加目标字段的最小 gas/gas_tag/slurry 映射、Reaction `itemOutput` 与窄范围数量归一、Rotary 双变体处理，复用现有多叶子清理。
- [x] 按需补齐 `kb/recipe_query.py` 的 gas/gas_tag/slurry 类型与 mB 展示；直接 ID 和气体标签查询复用子任务一的共享 SQL。
- [x] 运行子任务二离线验证和临时库 AC5-AC6，确认通用流体及物品测试不回归。

## 3. 完成判定

- 本任务 `prd.md` 全部验收通过；父任务 AC5-AC6 的临时库查询输出已记录，AC7 回归通过。
- 全量 `unittest` 通过；ruff 按父任务 §5 的“新增行零告警”口径核对。

## 4. 回滚点

- 化学品适配出问题时收窄到目标字段，不回退或改写 core 的通用流体规则。
- 不新增特殊 `recipe_id` 后缀；覆盖清理必须复用现有多叶子机制。
