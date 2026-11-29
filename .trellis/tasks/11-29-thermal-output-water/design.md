# 技术设计：Thermal 保底产物与 Insolator 隐式水

## 1. 边界与现有入口

改动限制在现有配方链路：

- `kb/recipes.py` 的 `_process_recipe()`、`_extract_inputs()`：保留 Thermal 原始概率并补 Insolator 隐式水。
- `kb/recipe_query.py` 的 `_format_recipe()`：把 Thermal 原始概率解释为玩家可读的保底与追加产出。
- `tests/test_recipes.py`：复用现有扫描、临时 SQLite 和查询测试入口。
- `.trellis/spec/backend/recipe-kb.md` 与 `README.md`：记录实际契约。

不修改 `kb/store.py`、数据库 schema、`get_recipes` 工具装配或命令接口。

## 2. Thermal 概率的数据表达

### 决策

复用现有 `count_min / count_max / chance`，保留扫描到的 Thermal 原始值，不在落库前把语义换算成另一组数量：

- `count_min` / `count_max` 继续保存原始输出 `count`。
- `chance` 保存原始浮点值，包括大于 1 的值。
- `_process_recipe()` 在数据表过滤后，以 `kind.startswith("thermal:")` 判断豁免现有 `chance>1 -> 1.0` 截断；其他类型沿用现状。
- Create 权重池仍在既有分支先归一化，不进入 Thermal 分支。
- 新增非 Thermal `chance>1` 仍截断为 1.0 的回归测试，防止豁免范围扩大。

### 查询解释

`_format_recipe()` 已能取得 `recipe_type`，因此对 Thermal 物品输出按原始 `count` 和 `chance` 计算展示值：

- `chance <= 1`：沿用普通概率文案。
- `chance > 1`：保底为 `floor(chance) * count`；小数部分是追加概率，追加数量为原始 `count`。
- 小数部分为 0 时只显示保底，不显示 0% 追加。

推荐文案：`×4，50% 概率追加 ×1`。流体输出不使用物品概率文案。

### 取舍

保留原始值比扫描阶段预计算 `count_min=4 / count_max=5 / chance=0.5` 更合适：少一次语义转换，数据库仍能追溯模组原始声明，也避免通用范围字段被误读为“整体 50% 产出 4~5 个”。当前输出字段的唯一语义消费者是现有查询链路，因此无需新字段或迁移。

## 3. Insolator 隐式水

在通用输入抽取完成后处理 `thermal:insolator`：

1. 若已有 `fluid` 或 `fluid_tag` 输入，保持原样，不补隐式水。
2. 否则从 500 mB 默认水量开始；显式 `water` 覆盖默认值，再乘可选 `water_mod`。
3. 与 Java 的复合赋值一致，使用 `int(water * water_mod)` 截断为整数结果，不使用 `round()`。
4. 将计算后的 `minecraft:water` 写入现有 `recipe_input`，无需新增未知水量文案。

Thermal 1.19.x 与 1.20.1 官方源码均确认默认水量为 `BUCKET_VOLUME / 2`，即 500 mB；1.19.x 的 `water` 覆盖、`water_mod` 乘法与无流体输入才补水的规则也已核实：

- https://github.com/CoFH/ThermalCore/blob/1.19.x/src/main/java/cofh/thermal/core/util/managers/machine/InsolatorRecipeManager.java
- https://github.com/CoFH/ThermalCore/blob/1.19.x/src/main/java/cofh/thermal/core/util/recipes/machine/InsolatorRecipe.java
- https://github.com/CoFH/CoFHCore/blob/1.19.x/src/main/java/cofh/lib/util/Constants.java

补水进入现有 `recipe_input`，因此现有 `_uses()` 会自然支持水的反查，不新增专用 SQL。

## 4. 测试入口

只使用现有高层入口验证外部行为：

- `recipes.scan()`：断言 Thermal 原始 `count` / `chance` 保真，以及 Insolator 输入是否包含正确水量。
- `recipe_query.search()`：断言保底、追加概率、普通概率与隐式水文案。
- 临时 SQLite：沿用现有测试夹具验证 `uses(minecraft:water)`，不新增测试框架或内部专用断言接口。

真实数据验证分两层：修改后的 `recipes.scan()` 结果中，统计 `recipe_type` 以 `thermal:` 开头且 `chance>1` 的物品输出槽位，并与原始 JSON 独立计算的期望逐项对比；Create 权重池不在该统计内。既有 CTI 基线 310 按 sawmill 29、centrifuge 7、insolator 201、pulverizer 43、smelter 29、refinery 1 分解。将只读审计写成任务 `research/` 下可重复运行的脚本，不复用查询格式化函数计算审计期望值。

公共查询入口只验证代表性样本，避免把分组和条数限制误当成全量文本快照测试；至少包含一条带 `water_mod` 的 Insolator 配方。

## 5. 文档与兼容性

Recipe KB spec 是 Thermal 概率与 Insolator 水规则的契约所有者；README 只更新玩家可见能力与剩余边界，并指向同一语义，不另建一套不同规则。

本方案不改变已有非 Thermal 数据、表结构或公开接口，无需数据迁移；现有数据库必须重建才能获得新语义，沿用项目既有重建流程。
