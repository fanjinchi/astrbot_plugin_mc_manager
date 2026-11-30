# 官方配方语义与 CTI 实证

- 日期：2026-11-30
- 范围：Ad Astra 1.19.2 / 1.20.1，AE2 1.19.2 与新版 entropy 形状。
- 用途：为 `../design.md` 提供一手证据；展示契约以 design 为准。

## 1. Ad Astra

### 1.19.2 流体比例转化

官方 `FluidUtils.convertFluid()` 将每次实际提取量乘 `conversionRatio`，再强制转为 Java `long`；燃油精炼机和氧气装载机每次传入 20 mB。正数转换等价于向下取整，且每次操作独立进行。

关键源码：

- `ConversionRecipe`：<https://github.com/terrarium-earth/Ad-Astra/blob/1.19.2/common/src/main/java/earth/terrarium/ad_astra/common/recipe/ConversionRecipe.java>
- 比例实际计算：<https://github.com/terrarium-earth/Ad-Astra/blob/1.19.2/common/src/main/java/earth/terrarium/ad_astra/common/util/FluidUtils.java>
- 燃油精炼机批次：<https://github.com/terrarium-earth/Ad-Astra/blob/1.19.2/common/src/main/java/earth/terrarium/ad_astra/common/block/machine/entity/FuelRefineryBlockEntity.java>
- 氧气装载机批次：<https://github.com/terrarium-earth/Ad-Astra/blob/1.19.2/common/src/main/java/earth/terrarium/ad_astra/common/block/machine/entity/OxygenLoaderBlockEntity.java>
- 水→氧气官方 JSON：<https://github.com/terrarium-earth/Ad-Astra/blob/1.19.2/common/src/main/resources/data/ad_astra/recipes/conversion/oxygen_from_water.json>

三种 conversion 的 codec 均将缺失的 `conversion_ratio` 默认设为 1.0。官方 1.19.2 资源与既有 CTI 研究记录为 fuel 1 条、oxygen 2 条、cryo fuel 4 条。

JEI 的 conversion 类别固定展示一桶输入和一桶输出，没有使用真实 ratio，不能作为数量来源：

<https://github.com/terrarium-earth/Ad-Astra/blob/1.19.2/common/src/main/java/earth/terrarium/ad_astra/common/compat/jei/category/FuelConversionCategory.java>

### 1.19.2 低温冷冻

`CryoFreezerBlockEntity` 对每个物品按一桶当量乘 ratio，再转为 `long`。因此 ice shard 的 0.025 对应每个 25 mB；其余内置物品为 ice 1 mB、packed ice 2 mB、blue ice 5 mB。

`CryoFuelConversionRecipe` 的 `input` 明确由 `IngredientCodec.CODEC` 读取，属于物品/物品标签，不是流体 HolderSet：

<https://github.com/terrarium-earth/Ad-Astra/blob/1.19.2/common/src/main/java/earth/terrarium/ad_astra/common/recipe/CryoFuelConversionRecipe.java>

- 机器计算：<https://github.com/terrarium-earth/Ad-Astra/blob/1.19.2/common/src/main/java/earth/terrarium/ad_astra/common/block/machine/entity/CryoFreezerBlockEntity.java>
- JEI 同样使用 1000×ratio：<https://github.com/terrarium-earth/Ad-Astra/blob/1.19.2/common/src/main/java/earth/terrarium/ad_astra/common/compat/jei/category/CryoFuelConversionCategory.java>

### 1.20.1 固定数量

官方资源确认 refining / cryo_freezing 使用 `millibuckets`，不是 1.19.2 的 ratio 结构：

- refining 油→燃料 5 mB→5 mB：<https://github.com/terrarium-earth/Ad-Astra/blob/1.20.1/common/src/main/generated/resources/data/ad_astra/recipes/refining/fuel_from_refining_oil.json>
- cryo freezing 1 个 ice→1 mB：<https://github.com/terrarium-earth/Ad-Astra/blob/1.20.1/common/src/main/generated/resources/data/ad_astra/recipes/cryo_freezing/cryo_fuel_from_cryo_freezing_ice.json>

限制：本次阅读了官方 1.19.2 源码与资源，没有逐类反编译本地 CTI 的 Ad Astra 1.12.7 JAR；1.20.1 仅有官方 JSON 形状证据，没有真实 1.20.1 服务端运行结果。

## 2. AE2 entropy

### 官方结构

- 输入 `block` / `fluid` 都是可选的 `{id, properties?}`；同时出现时是两个匹配条件。
- 输出支持 `block` / `fluid` / `drops`。运行时 block 优先于 fluid，drops 额外掉落。
- block / fluid 没有数量；只有 drops 有物品 count，缺省为 1。
- 1.19.2～1.20.4 drops 使用 `item`；新版使用 `id`。项目现有 `recipes?` 正则已覆盖新旧目录。
- `properties` 支持状态匹配/设置；`keep` 与当前内置样本无关，不做执行语义来源。

源码与样本：

- 1.19.2 serializer：<https://github.com/AppliedEnergistics/Applied-Energistics-2/blob/forge/1.19.2/src/main/java/appeng/recipes/entropy/EntropyRecipeSerializer.java>
- 当前 recipe / 输入输出 codec：<https://github.com/AppliedEnergistics/Applied-Energistics-2/blob/main/src/main/java/appeng/recipes/entropy/EntropyRecipe.java>
- 运行时应用顺序：<https://github.com/AppliedEnergistics/Applied-Energistics-2/blob/main/src/main/java/appeng/items/tools/powered/EntropyManipulatorItem.java>
- grass→dirt：<https://github.com/Applied-Energistics/Applied-Energistics-2/blob/main/src/generated/resources/data/ae2/recipe/entropy/cool/grass_block_dirt.json>
- water→ice：<https://github.com/Applied-Energistics/Applied-Energistics-2/blob/main/src/generated/resources/data/ae2/recipe/entropy/cool/water_ice.json>
- ice→water：<https://github.com/Applied-Energistics/Applied-Energistics-2/blob/main/src/generated/resources/data/ae2/recipe/entropy/heat/ice_water.json>
- flowing water→snowball：<https://github.com/Applied-Energistics/Applied-Energistics-2/blob/main/src/generated/resources/data/ae2/recipe/entropy/cool/flowing_water_snowball.json>

### CTI 0.46 本地实证

只读检查 `/home/guigui/mc/CTI0.46/mods/appliedenergistics2-forge-12.9.9.jar`，共 10 条 entropy：

| 组合 | 条数 | 样本 |
|---|---:|---|
| block→block | 4 | grass_block_dirt、stone_bricks_cracked_stone_bricks、stone_cobblestone、cobblestone_stone |
| fluid→block | 3 | lava_obsidian、water_ice、water_air |
| block→fluid | 2 | ice_water、snow_water |
| fluid→drops | 1 | flowing_water_snowball |

全部输入输出只有资源 ID；没有双输入、多输出、properties 或 keep 的实际样本。drops 使用 `item` 且 count 缺省 1。整个 CTI 实例的其他模组、KubeJS 和 datapack 来源没有额外 entropy 配方。

因此 CTI 验收必须覆盖 water→air，不能只挑 snowball；properties 降级用例由离线构造样本覆盖，不宣称 CTI 实测存在。

## 3. 相关既有研究

- 模组字段与版本差异：`.trellis/tasks/archive/2026-11/11-25-fluid-recipe-query/research/popular-tech-mod-fluid-recipes.md`
- JEI 展示数量不可信：`.trellis/workspace/guigui/research/jei-runtime-export.md`
- 既有 CTI 验证方法：`.trellis/tasks/archive/2026-11/11-25-fluid-recipe-query/research/verification.md`
