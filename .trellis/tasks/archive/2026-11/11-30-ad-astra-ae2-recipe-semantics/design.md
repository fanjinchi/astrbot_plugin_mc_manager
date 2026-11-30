# 技术设计：Ad Astra 比例转化与 AE2 相变

## 1. 边界与复用

改动限制在现有配方链路：

- `kb/recipes.py`：类型排除、窄类型抽取、流体数量别名、特殊配方原始 JSON 保留。
- `kb/recipe_query.py`：资源匹配、名称与特殊语义文案。
- `main.py`：只更新 `get_recipes` docstring 中的方块查询说明，不改工具签名或装配。
- `tests/test_recipes.py`：现有端到端测试缝隙。
- `README.md`、`.trellis/spec/backend/recipe-kb.md`：对外说明与长期契约。

复用 `_ref_of(..., fluid=True)`、`_merge_inputs()`、`_out_of()`、`_fluid_stack()`、`fluid_tag` 表和现有 howto / uses 查询，不新建通用语义层。全局字符串仍默认按物品解释，只有明确的特殊类型进入流体或方块上下文。

三种 conversion 与 `ae2:entropy` 的同名输入输出键由专用分支整体接管并直接返回槽位，不得再叠加通用抽取；`ad_astra:refining` 的 `input` 同样由专用输入分支独占。复用底层归一函数不代表两条抽取路径都运行。裸流体字符串先经 `_fluid_stack()` 或显式构造无 amount 的对象，避免裸字符串被 `_count_of()` 当成数量 1。

## 2. 数据与存储契约

数据库保持 schema v3，不修改 `store.py` 表结构或版本。

- 普通输入输出槽位继续承担资源类型、ID、数量和 howto / uses 匹配。
- `ad_astra:fuel_conversion`、`ad_astra:oxygen_conversion`、`ad_astra:cryo_fuel_conversion`、`ae2:entropy` 即使有完整输出，也必须保存对应叶子的 `raw_json`。
- `conversion_ratio`、entropy 的 `mode` / `properties` 只从特殊记录的 `raw_json` 读取；`keep` 只随 raw JSON 保留，不进入查询。1.20.1 固定数量配方不要求保存 raw JSON。
- 查询 SELECT / 行映射补充 `raw_json`，但普通配方仍为 `None`。只有特殊类型执行 JSON 解析；缺失或无效时不得导致整个查询失败，也不得编造特殊数值。
- 新增资源 `kind="block"` 只使用现有文本列，不是 schema 升级。howto / uses 的直接资源匹配、名称收集和 `_ref_text()` 增加 block；不引入方块标签。

## 3. Ad Astra 契约

### 3.1 类型与抽取

从 `_DATA_TABLE_TYPES` 删除三种 1.19.2 conversion，让它们进入正常覆盖、条件求值和死配方过滤。

三种 conversion：

- fuel / oxygen conversion 的 `input` 通过 `_fluid_stack()` 和流体上下文归一：字符串 ID 是流体，`#...` 是流体标签。
- cryo fuel conversion 的 `input` 是官方 `IngredientCodec` 定义的物品输入，保持物品/物品标签上下文；不能统一按流体上下文处理。
- 三种类型的 `output` 都强制为流体，专用输出分支不得与通用 `output` 循环叠加。
- 物品输入 count=1；流体输入和流体输出的数量字段保持 0（数量未指定），比例参考值不落入槽位数量。
- `conversion_ratio` 缺失时按官方 codec 默认 1.0；数值读取失败不得生成伪造的固定数量结果。

1.20.1：

- `ad_astra:refining` 的 `input` 整体进入流体上下文，使 `input.ingredient.tag` 成为流体标签。
- 流体 `_count_of()` 在外层或嵌套流体对象中接受 `millibuckets`，与 `amount` 一样表示 mB；物品计数规则不变。
- `ad_astra:cryo_freezing` 复用通用物品 ingredient；result 复用流体引用和新增数量别名。
- 这两类是固定数量配方，不读取或展示 `conversion_ratio`。

### 3.2 真实换算语义

官方源码证据见 `research/official-recipe-semantics.md` §1。本节是展示契约的唯一来源：

- fuel / oxygen conversion 每次最多处理 20 mB 输入；单次产出为 `floor(20 × ratio)` mB，每次独立截断，不按总输入累积小数。
- 1000 mB 的参考产出为 `50 × floor(20 × ratio)` mB，仅在文案中标注为参考；它不改变槽位的“数量未指定”状态。
- cryo fuel conversion 每消耗 1 个物品，产出 `floor(1000 × ratio)` mB；物品配方不套用 20 mB 批次说明。
- ratio=0.05 的水→氧气参考结果为 1000 mB→50 mB；ratio=0.025 的 ice shard→cryo fuel 为每个 25 mB。
- 不模拟 tick、能耗、机器槽位或剩余流体的卡住行为；批次与取整只用于避免错误总量公式。

## 4. AE2 entropy 契约

官方源码与 CTI 全量样本见 `research/official-recipe-semantics.md` §2。

entropy 的 `input` 和 `output` 由专用分支独占并直接返回完整槽位；即使通用 `_ref_of()` 已能识别部分 `fluid.id`，也不得再让通用路径重复提取同一输出。

### 4.1 输入

- 从 `input.block.id` 产生 `kind=block`，从 `input.fluid.id` 产生 `kind=fluid`；两者均可选。
- 同一输入同时含 block 和 fluid 时，两个槽位都保留，语义是同时满足两个匹配条件，不是二选一。
- block / fluid 输入 count=0；entropy 两者在 UI 中统一显示“数量未知”（领域语义为数量未指定），block 不得落入默认物品的 ×0 文案；`properties` 不改变资源 ID 和类型。

### 4.2 输出

- `output.block.id` 存在时产生 block 输出；只有 block 缺失时才读取 `output.fluid.id`，与运行时 block 优先规则一致。
- block / fluid 输出的数量字段保持 0，不使用 mB 或物品个数文案。
- `output.drops[]` 始终额外展开为 item 输出，可与 block / fluid 并存；条目接受 `item` / `id`，count 缺省为 1。
- `minecraft:air` 是合法 block 输出，不能按空产物删除。
- 没有输出时沿用现有 parsed=0 降级；单条异常继续由扫描边界隔离。

### 4.3 状态字段降级

- `properties` 始终只保留在 raw JSON，不解释字符串、数组或 min/max 匹配规则。
- 输入或输出出现 `properties` 时，追加“含状态约束，以 JEI 为准”。
- `keep` 不参与展示和查询，不为其兼容空字符串键等版本细节编写执行模拟。

## 5. 查询与文案

保持 `get_recipes(item, direction=howto|uses, limit=8)` 不变。

- 为涉及的 Ad Astra 类型和 AE2 entropy 补机器中文名。
- 普通槽位仍走现有分组、数量、条件和概率格式化；特殊配方只追加或替换必要的数量语义，不改普通配方结果。
- Ad Astra conversion 显示比例转化、ratio、真实批次/物品公式和参考示例，不能显示成固定 1000 mB 配方。
- AE2 显示 heat=加热 / cool=冷却及“相变”；block / fluid 不显示 0 mB、1000 mB 或 ×0，drops 正常显示物品数量。
- block 显示“方块”并使用 items 表中的方块名称；流体标签继续显示“流体标签”。
- “数量未指定”是领域语义；普通缺数量槽位沿用现有 UI 文案“数量未知”，不做全局改名。特殊分支只按本节处理，避免出现两套无关实现。
- `main.py` 的 `get_recipes` docstring 补充方块查询，保持工具名、参数和权限语义不变。
- `properties` 降级提示与条件配方、KubeJS 等现有提示可以共存。

## 6. 兼容、失败与回滚

- 旧 v3 库在未重建时继续提供旧查询；新类型只有运行 `/mc_kb_rebuild` 后才出现。文档必须说明这一内容更新条件，但不把旧库强制判为版本过旧。
- 不修改线上库做验证；所有验证均在临时副本或测试数据库完成。
- 回滚只需撤回代码并重建派生缓存，没有在线迁移或不可逆数据变更。
- 单任务顺序实施，不创建子任务；Ad Astra 与 AE2 各自离线验收后再做共享查询和真实数据集成验收。

## 7. 文档同步

- Recipe KB spec 记录 raw JSON 的新适用范围、block 资源类型、Ad Astra / AE2 语义和重建要求，删除临时跳过说明。
- README 更新功能说明、限制和 CTI 静态扫描/临时库验证结果；1.20.1 只宣称官方 JSON 离线契约验证。
- 根目录 GLOSSARY 已记录比例转化、相变配方、数量未指定；无需 ADR。
