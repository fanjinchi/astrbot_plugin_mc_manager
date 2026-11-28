# 热门科技模组配方调研摘要（供实施/审查注入）

完整官方源码与 JSON 证据见同目录 `popular-tech-mod-fluid-recipes.md`（约 76KB，不宜直接注入）；本地真实样本见 `fluid-recipe-audit.md`。本摘要只保留当前任务所需结论和后续边界。

## 当前任务必须覆盖的真实形状

- Create 及 addon：材料/结果数组中的 `fluid`、`fluidTag`、`amount`；物品与流体可混排。Farming 的 Create 6.0.8 仍使用 1.20 格式，不能按 1.21 的 `id` 规则处理。
- Thermal：`fluid_tag`；`count` 已被当前 `_count_of()` 支持，不是缺口。`chance>1` 与 Insolator 隐式水留后续。
- IE/IEp：编号流体 `input0/input1`；IEp 的 `inputfluid`、`resultfluid`、`secondary_result`，其中副产物 chance 可以是字符串，现有 `float()` 可处理。
- IF：`inputFluid` / `outputFluid` 可为 SNBT 字符串；`outputFluid` 在其他模组也可为字典，必须走流体上下文。
- PNC：`fluid_input`、`fluid_output`、`input1/input2`、`item_input/item_output`；Amadron 以 `type: FLUID|ITEM` 区分 `id+amount`。
- TConstruct：除 `fluid/tag` 外，真实 addon 还大量使用 `name+amount` 表示流体；仅在无 `item/id/tag/fluid` 且有 `amount` 的明确形状下识别。
- Cyclic：`solidifier.mix` 是流体上下文，内部可为 `fluid` 或 `tag`，`count` 是 mB。
- Mekanism：Reaction 需要 `itemOutput`、气体和仅本类型的 `itemInput.amount`；Washing 需要 slurry；Rotary 拆两个方向。气体标签真实路径为 `data/mekanism/tags/mekanism/gas/*.json`，不是 `tags/gases/`。
- 标签：物品、流体、气体使用三套独立原始映射和表；同名 tag 不可共享。schema v3 为 `item_tag`、`fluid_tag`、`gas_tag`。

## 非配方与暂不支持类型

当前包真实的燃料、催化剂、材料定义、世界生成必须排除，避免 AI 将热值/材料 ID/资源生成说成合成：

- IE generator_fuel、Thermal fuel/catalyst、PNC heat_properties、Cyclic generator_fluid。
- TConstruct material、material_fluid、material_melting、table_filling、basin_filling。
- IF laser_drill_ore/laser_drill_fluid、IEp reservoirs。
- Create Ore Excavation drilling/extracting。

Ad Astra `fuel_conversion`、`oxygen_conversion`、`cryo_fuel_conversion` 是比例转化，不是燃料表；当前没有比例槽位契约，先跳过以防伪物品配方，后续实现 ratio。

## 后续任务，不阻塞当前流体闭环

- Thermal `chance>1` 表示保底整数 + 小数概率，不能全局 clamp；Insolator 隐式水需要机器语义。
- Ad Astra `conversion_ratio` 不是固定 mB 数量。
- TConstruct `cast_consumed`、IE catalyst 等非消耗角色可进一步完善工具提示。
- IEp coker 的嵌套 `base_ingredient` 物品输入、Thermal tree_extractor 的 trunk/leaves 是物品/方块侧既有缺口，不伪装成流体问题。
- 1.21 NeoForge：`id` 物品/流体歧义、`neoforge:conditions`、`components` 等需要独立版本适配。

## 当前包未安装的热门模组

- Modern Industrialization：`fluid_inputs/fluid_outputs` 单对象或数组、probability、EU/duration、内部 ×81。
- GTCEu Modern：capability map、Content 包装、chance/10000、chance logic、非消耗电路。
- Tech Reborn：tank 角色随机器、cell holder、droplets。
- Ender IO：tank 由 `is_emptying` / `mode` 决定流体方向。
- Actually Additions：流体形状简单，但 liquid_fuel 是数据表，air 是占位输出。

这些只作未来适配依据，不在当前任务半解析。Powah 本地 JAR 未发现流体配方；AE2 entropy 是数量未指定的相变，均不阻塞当前任务。

## 关键官方来源

完整 URL 和版本限制见完整报告，核心一手来源包括：

- Create ProcessingRecipe / SequencedAssemblyRecipe：`https://github.com/Creators-of-Create/Create/blob/mc1.20.1/dev/src/main/java/com/simibubi/create/content/processing/sequenced/SequencedAssemblyRecipe.java`
- Thermal chance 与 Insolator：`https://github.com/CoFH/ThermalCore/blob/1.20.1/src/main/java/cofh/thermal/lib/common/block/entity/MachineBlockEntity.java`、`https://github.com/CoFH/ThermalCore/blob/1.20.1/src/main/java/cofh/thermal/core/util/recipes/machine/InsolatorRecipe.java`
- Mekanism Rotary：`https://github.com/mekanism/Mekanism/blob/1.21.x/src/main/java/mekanism/common/recipe/serializer/RotaryRecipeSerializer.java`
- MI MachineRecipeType：`https://github.com/AztechMC/Modern-Industrialization/blob/1.20.1/src/main/java/aztech/modern_industrialization/machines/recipe/MachineRecipeType.java`
- GTCEu serializer：`https://github.com/GregTechCEu/GregTech-Modern/blob/1.20.1/src/main/java/com/gregtechceu/gtceu/api/recipe/GTRecipeSerializer.java`
- Ender IO TankRecipe：`https://github.com/Team-EnderIO/EnderIO/blob/1.20.1/src/machines/java/com/enderio/machines/common/recipe/TankRecipe.java`
