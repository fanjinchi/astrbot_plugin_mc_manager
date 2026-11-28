# 设计：双向与化学品语义适配

## 1. 最小化学品映射

共享类型和查询契约见 `.trellis/tasks/11-25-fluid-recipe-query/design.md` §3、§5、§6。

- `gasInput.gas` → `kind=gas` 输入；`gasOutput.gas` → `kind=gas` 输出。
- `gasInput.tag` → `kind=gas_tag` 输入，通过 core 建立的独立气体标签表反查实际成员；标签名不能当成员 ID。不能复用通用 `_ref_of` 的 `tag`+`amount`→`fluid_tag` 分支，气体上下文必须显式产出 `gas_tag`。
- `slurryInput.slurry` → `kind=slurry` 输入；`output.slurry` → `kind=slurry` 输出。
- 数量读取这些显式化学品对象的 `amount`，文案使用 mB；名称保留完整 ID。
- 映射只挂到本任务目标字段，不扫描全部 `gas` / `slurry` 字样，也不顺带实现 infusion、pigment 或泥浆标签。

## 2. 常规 Reaction 与 Washing

Reaction 和 Washing 都是单向配方，继续走“所有输入共同产生所有输出”的普通抽取路径。新增字段只补足槽位，不改变条件、能量、时间和物品输出逻辑。

Reaction 的 `itemOutput` 作为物品输出补入。仅在 `mekanism:reaction` 的 `itemInput` 边界把 `amount` 归一为嵌套物品的 `count`，保证父任务 PRD R14 的样本正确；sawing、combining 等其他类型不读取普通物品 `amount`。

## 3. Rotary 双向拆分

Rotary 在配方处理层生成两个内部变体，而不是把所有字段交给一次通用抽取：

1. 仅保留 `fluidInput` 作为输入、`gasOutput` 作为输出。
2. 仅保留 `gasInput` 作为输入、`fluidOutput` 作为输出。

两个变体复用现有多叶子 `#1` / `#2` 编号、`multi_leaf` 计数和 `_drop_recipe()` 清理，不新增特殊后缀。每个变体独立计算输入输出、解析状态与原始 JSON 降级；`recipe_type` 保持 `mekanism:rotary`，便于按机器分组。

任一变体缺少该方向的输入或输出时整条不写入，避免生成无材料或无产物的伪配方。变体按叶子顺序统一编号，单叶 rotary 也要把 `multi_leaf` 登记为变体数，保证同名覆盖/禁用能清理全部方向。

拆分属于配方语义，不下沉到通用 `_ref_of()`，也不污染条件包装拆解。

## 4. 测试边界

除三类目标形状外，必须构造 Rotary 同名覆盖、禁用和空对象覆盖用例，证明两个逻辑配方同步清理；另加 gas 标签成员反查、`itemOutput` 物品输出、Reaction `itemInput.amount`、其他 Mekanism 类型数量不变，以及单叶 rotary 的 `multi_leaf` 编号用例。查询测试分别验证流体输出和气体输出方向，防止只验证“入库条数翻倍”却遗漏串线。
