# 设计：通用流体格式与查询闭环

## 1. 归一化策略

共享槽位、数量、schema 和查询契约见 `.trellis/tasks/11-25-fluid-recipe-query/design.md` §3-§7。本任务只增加通用形状归一化，不建立模组专用解析器树。

- 在引用识别中支持 `fluidTag` 和 `fluid_tag`，并保持明确 `fluid` ID 优先。
- 流体上下文中的 `name` + `amount`（Mantle/TConstruct 的 `fluid` 与 `inputs` 栈）按流体 ID 解析；只在有 `amount` 且无 item/id/tag/fluid 时生效，不能把普通名称当流体。
- `mix`（Cyclic solidifier）按流体上下文解析：`fluid` + `count` 或 `tag` + `count` 都产出 `fluid` / `fluid_tag`，`count` 是 mB，不得因缺少 `amount` 落成物品 tag。
- 显式流体字段进入流体上下文解析，使其中的 `id` 不被通用物品规则抢先消费。
- 把 SNBT 流体栈解析收敛为一个内部辅助函数，输入输出共同调用；现有字符串物品引用不受影响。
- `outputFluid` 有两种真实形状：SNBT 字符串（Industrial Foregoing：`{Amount:150,FluidName:"minecraft:water"}`）与流体字典（妖怪们的飨宴：`{"amount":1000,"fluid":"..."}`）。两者都走同一流体解析，前者不能落进字符串物品分支。
- SNBT 缺 `Amount` 时数量记 0（数量未知），不默认 1；只有 `Amount<=0` 或 `FluidName:"minecraft:empty"` 才跳过。
- 编号输入键按数字顺序检查，只有引用解析结果为 `fluid` / `fluid_tag` 才加入原料，避免把本任务扩大为普通物品槽位修复。
- `item_input` / `item_output` 是显式物品字段别名，可与流体字段同时存在。
- IEp 使用全小写 `inputfluid` / `resultfluid`；`secondary_result` 是通用副产物输出键，字符串 `chance` 由现有 `float()` 转换。`count` 已被现有数量函数覆盖，不重复新增规则；`millibuckets` 留给 Ad Astra 后续适配。

## 2. Amadron

Amadron 的输入输出是带类型标签的栈：`FLUID` 映射流体 ID 与 mB，`ITEM` 映射物品 ID 与个数。该判断发生在通用引用/数量归一化边界，不能先按 `id` 当物品再补救。

## 3. 非配方与暂不支持类型

以下类型在 CTI 真实存在，但不属于普通可合成配方，应显式排除而不是依赖“无输入输出”偶然跳过：

- 燃料/催化剂：IE `generator_fuel`、Thermal 各 `*_fuel` 与 `*_catalyst`、PNC `heat_properties`、Cyclic `generator_fluid`。
- 材料或填充定义：TConstruct `material`、`material_fluid`、`material_melting`、`table_filling`、`basin_filling`。
- 世界生成：IF `laser_drill_ore`、`laser_drill_fluid`，Create Ore Excavation `drilling`、`extracting`（带 `biomeWhitelist`/`weight`/`neverFinite` 的矿脉/流体抽取表）。

Ad Astra `fuel_conversion`、`oxygen_conversion`、`cryo_fuel_conversion` 是比例转化而非燃料表，但当前 schema 不能表达比例；本任务将其作为暂不支持类型跳过，防止字符串输入输出被当成物品，后续单独实现比例语义。

Thermal `chance>1` 和 Insolator 隐式水不在本任务改变；它们由后续专用任务处理，不能借本任务随意 clamp、猜水量或换算比例。

## 4. 存储与查询调用方迁移

- `scan()` 按父设计 §4 产出物品、流体、气体三套标签（现有 `TAG_RE` 不覆盖气体标签的嵌套路径，需单独识别后再复用同一展开函数）；`rebuild()` 将它们交给 `write_recipes()`。
- `write_recipes()` 的签名在本任务一次性迁移全部调用方和测试，不保留无人使用的兼容参数层。
- `_howto()` / `_uses()` 扩展直接资源类型及流体/气体标签反查；物品 SQL 分支保持原语义。
- 流体名称通过现有名称查询集合取得；mB、空数量和 PneumaticCraft 降级文案集中在现有格式化路径。

## 5. 测试边界

夹具取自研究记录中的真实结构，但使用最小资源 ID。公共扫描入口验证槽位，公共查询入口验证玩家可见结果；另测同名 item/fluid/gas tag 隔离（气体标签夹具必须按父设计 §4 的真实嵌套路径构造，不能用不存在的 `tags/gases` 自证）、SNBT 输入输出、`outputFluid` 两种形状、Amadron 双向交易、编号流体输入、TConstruct `name` 流体栈、Cyclic `mix`（含 `tag+count`）、IEp 小写字段与字符串概率、空发酵输出、数据表排除（含 `tconstruct:material`、Create Ore Excavation）、Ad Astra 伪物品防护，以及未重建旧库缺表时返回父设计 §7 的「请重建知识库」文案。
