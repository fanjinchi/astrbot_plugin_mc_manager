# GitHub #13 CTI 临时库验证

- 服务端：`/home/guigui/mc/CTI0.46`（只读静态扫描）
- 配方总数：25552
- Ad Astra conversion：7 / 7
- AE2 entropy：10 / 10
- 油流体标签：7 个成员，查询成员 `ad_astra:flowing_oil`
- 线上库 SHA256 前后一致：`3c93acc2b28abc66e87487caec6dad00ca4c45b779f06ed3256a110c571dab25`
- 线上库 mtime_ns 前后一致：`1795950021120135985`
- 线上库仅在临时目录副本中重建；未执行 RCON 或服务端写入。
- 1.20.1 Ad Astra 为官方 JSON 离线契约验证，不在本 CTI 1.19.2 实测范围内。

## oil_to_fuel

```text
找到 46 条「ad_astra:flowing_oil」相关配方（用途）：
共 46 条，涉及 18 类机器，这里每类给 2 条：

【mekanism:reaction】mekanism:reaction
- 输入：#minecraft:water（流体标签） 10 mB、mekanism:oxygen（气体） 10 mB、#forge:rods/wooden（如 aether:skyroot_stick、immersiveengineering:stick_treated、minecraft:stick 等 3 种） ×3 → 输出：mekanism:hydrogen（气体） 10 mB（15 tick）
- 输入：#minecraft:water（流体标签） 10 mB、mekanism:oxygen（气体） 10 mB、#minecraft:wooden_slabs（如 ad_astra:aeronos_slab、ad_astra:glacian_slab、ad_astra:strophar_slab 等 42 种） ×1 → 输出：mekanism:hydrogen（气体） 10 mB（15 tick）

【mekanism:washing】mekanism:washing
- 输入：#minecraft:water（流体标签） 5 mB、mekanism:dirty_copper（泥浆） 1 mB → 输出：mekanism:clean_copper（泥浆） 1 mB
- 输入：#minecraft:water（流体标签） 5 mB、mekanism:dirty_gold（泥浆） 1 mB → 输出：mekanism:clean_gold（泥浆） 1 mB

【immersivepetroleum:coker】immersivepetroleum:coker
- 输入：#minecraft:water（流体标签） 125 mB → 输出：沥青 ×2、裂解混合物（流体） 100 mB（2 tick）
- 输入：#minecraft:water（流体标签） 125 mB → 输出：石油焦 ×2、裂解混合物（流体） 100 mB（2 tick）

【immersivepetroleum:hydrotreater】immersivepetroleum:hydrotreater
- 输入：#minecraft:water（流体标签） 100 mB、#forge:diesel_sulfur（流体标签） 100 mB → 输出：immersivepetroleum:diesel（流体） 100 mB、硫磺粉 ×1（50%）（1 tick）
- 输入：#minecraft:water（流体标签） 100 mB、#forge:naphtha（流体标签） 100 mB → 输出：immersivepetroleum:naphtha_cracked（流体） 100 mB、石蜡 ×1（50%）（2 tick）

【pneumaticcraft:refinery】pneumaticcraft:refinery
- 输入：#forge:crude_oil（流体标签） 10 mB → 输出：Diesel（流体） 4 mB、LPG（流体） 2 mB（压力/温度等条件以 JEI 为准）
- 输入：#forge:crude_oil（流体标签） 10 mB → 输出：Diesel（流体） 2 mB、煤油（流体） 3 mB、LPG（流体） 2 mB（压力/温度等条件以 JEI 为准）

【immersiveengineering:bottling_machine】immersiveengineering:bottling_machine
- 输入：泥土 ×1、#minecraft:water（流体标签） 250 mB → 输出：泥巴 ×1
- 输入：海绵 ×1、#minecraft:water（流体标签） 1000 mB → 输出：湿海绵 ×1

【immersiveengineering:mixer】immersiveengineering:mixer
- 输入：#forge:gravel（如 immersiveengineering:slag_gravel、minecraft:gravel 等 2 种） ×1、#forge:clay（如 minecraft:clay_ball 等 1 种） ×1、#minecraft:water（流体标签） 500 mB → 输出：混凝土（流体） 500 mB
- 输入：#forge:dusts/redstone（如 minecraft:redstone 等 1 种） ×1、#minecraft:water（流体标签） 250 mB → 输出：immersiveengineering:redstone_acid（流体） 250 mB

【immersiveengineering:turn_and_copy】immersiveengineering:turn_and_copy
- 输入：#forge:sand（如 ad_astra:mars_sand、ad_astra:moon_sand、ad_astra:venus_sand 等 6 种） ×4、#forge:clay（如 minecraft:clay_ball 等 1 种） ×2、#forge:gravel（如 immersiveengineering:slag_gravel、minecraft:gravel 等 2 种） ×2、#minecraft:water（流体标签） 1000 mB → 输出：混凝土 ×8
- 输入：#forge:sheetmetals/steel（如 immersiveengineering:sheetmetal_steel 等 1 种） ×4、#forge:plates/copper（如 create:copper_sheet、immersiveengineering:plate_copper、thermal:copper_plate 等 3 种） ×4、#minecraft:water（流体标签） 1000 mB → 输出：散热器方块 ×4

【thermal:refinery】thermal:refinery
- 输入：#forge:crude_oil（流体标签） 200 mB → 输出：thermal:heavy_oil（流体） 200 mB、thermal:light_oil（流体） 200 mB、沥青 ×1，20% 概率追加 ×1
- 输入：#forge:crude_oil（流体标签） 100 mB → 输出：thermal:heavy_oil（流体） 40 mB、thermal:light_oil（流体） 60 mB、沥青 ×1（10%）

【燃油精炼机】ad_astra:fuel_conversion
- 输入：#ad_astra_platform:oil（流体标签） 数量未知 → 输出：燃油（流体） 数量未知（比例转化 ratio=1；每 20 mB 输入产出 20 mB，向下取整；参考 1000 mB → 1000 mB）

【immersiveengineering:refinery】immersiveengineering:refinery
- 输入：#forge:benzene（流体标签） 10 mB、#minecraft:water（流体标签） 10 mB → 输出：immersiveengineering:creosote（流体） 20 mB

（只显示前 20 条，可用更精确的关键词）
（另有 698 条配方因类型未解析，未参与匹配；以游戏内 JEI 为准）
```

## water_to_oxygen

```text
找到 2 条「ad_astra:oxygen」相关配方（怎么做）：
共 2 条，涉及 1 类机器，这里每类给 2 条：

【氧气装载机】ad_astra:oxygen_conversion
- 输入：#ad_astra_platform:oxygen（流体标签） 数量未知 → 输出：氧气（流体） 数量未知（比例转化 ratio=1；每 20 mB 输入产出 20 mB，向下取整；参考 1000 mB → 1000 mB）
- 输入：水（流体） 数量未知 → 输出：氧气（流体） 数量未知（比例转化 ratio=0.05；每 20 mB 输入产出 1 mB，向下取整；参考 1000 mB → 50 mB）
（另有 698 条配方因类型未解析，未参与匹配；以游戏内 JEI 为准）
```

## ice_shard_to_cryo_fuel

```text
找到 6 条「ad_astra:ice_shard」相关配方（用途）：
共 6 条，涉及 6 类机器，这里每类给 2 条：

【低温冷冻机】ad_astra:cryo_fuel_conversion
- 输入：寒冰碎片 ×1 → 输出：凛冰燃料（流体） 数量未知（比例转化 ratio=0.025；每个物品产出 25 mB，向下取整）

【extendedcrafting:shaped_table】extendedcrafting:shaped_table
- 输入：超致密锭 ×21、寒冰碎片 ×4、鼓风机 ×3、石墨烯 ×11、化学结晶器 ×3、ME接口 ×4 → 输出：大气提取器 ×1

【工作台】minecraft:crafting_shaped
- 输入：寒冰碎片 ×4 → 输出：冰 ×1

【tconstruct:casting_table】tconstruct:casting_table
- 输入：寒冰碎片 ×1、炽热星钢流体（流体） 90 mB → 输出：星钢锭 ×1

【tconstruct:melting】tconstruct:melting
- 输入：寒冰碎片 ×1 → 输出：凛冰燃料（流体） 200 mB（10 tick）

【tconstruct:modifier】tconstruct:modifier
- 输入：紫金板 ×2、下界合金航天服 ×1、寒冰碎片 ×2 → 输出：cti:space_suit ×1
（另有 698 条配方因类型未解析，未参与匹配；以游戏内 JEI 为准）
```

## flowing_water_to_snowball

```text
找到 6 条「minecraft:snowball」相关配方（怎么做）：
共 6 条，涉及 6 类机器，这里每类给 2 条：

【熵变器相变】ae2:entropy
- 输入：minecraft:flowing_water（流体） 数量未知 → 输出：雪球 ×1（冷却相变）

【biomancy:decomposing】biomancy:decomposing
- 输入：流浪者头颅 ×1 → 输出：骨头碎片 ×1、雪球 ×1、矿物碎块 ×1（200 tick）

【botania:mana_infusion】botania:mana_infusion
- 输入：雪球 ×1 → 输出：雪球 ×2

【thermal:chiller】thermal:chiller
- 输入：水（流体） 500 mB、球形铸模 ×1 → 输出：雪球 ×4

【thermal:press】thermal:press
- 输入：雪块 ×1、解包模具 ×1 → 输出：雪球 ×4

【thermal:pulverizer】thermal:pulverizer
- 输入：暴雪立方 ×1 → 输出：暴雪粉 ×3、雪球 ×1（25%）
（另有 698 条配方因类型未解析，未参与匹配；以游戏内 JEI 为准）
```

## grass_to_dirt

```text
找到 6 条「minecraft:dirt」相关配方（怎么做）：
共 6 条，涉及 6 类机器，这里每类给 2 条：

【熵变器相变】ae2:entropy
- 输入：草方块（方块） 数量未知 → 输出：泥土（方块） 数量未知（冷却相变）

【cyclic:crusher】cyclic:crusher
- 输入：砂土 ×1 → 输出：泥土 ×1（条件配方，以游戏内为准）

【mekanism:metallurgic_infusing】mekanism:metallurgic_infusing
- 输入：#forge:sand（如 ad_astra:mars_sand、ad_astra:moon_sand、ad_astra:venus_sand 等 6 种） ×1 → 输出：泥土 ×1

【工作台】minecraft:crafting_shaped
- 输入：碎石粉 ×5、生物质 ×4 → 输出：泥土 ×1

【工作台】minecraft:crafting_shapeless
- 输入：堆肥 ×1、#forge:sand（如 ad_astra:mars_sand、ad_astra:moon_sand、ad_astra:venus_sand 等 6 种） ×1、#forge:slag（如 immersiveengineering:slag、thermal:slag 等 2 种） ×1 → 输出：泥土 ×1

【熔炉】minecraft:smelting
- 输入：霜冻泥土 ×1 → 输出：泥土 ×1（200 tick）（0.1 经验）
（另有 698 条配方因类型未解析，未参与匹配；以游戏内 JEI 为准）
```

## water_to_ice

```text
找到 15 条「minecraft:ice」相关配方（怎么做）：
共 15 条，涉及 13 类机器，这里每类给 2 条：

【cyclic:solidifier】cyclic:solidifier
- 输入：雪块 ×3、水（流体） 500 mB → 输出：冰 ×1
- 输入：雪块 ×1、水（流体） 1000 mB → 输出：冰 ×1

【工作台】minecraft:crafting_shapeless
- 输入：奥法指环 ×1、水桶 ×1 → 输出：冰 ×1
- 输入：水桶 ×1、瀑冰弹 ×1 → 输出：冰 ×1

【熵变器相变】ae2:entropy
- 输入：水（流体） 数量未知 → 输出：冰（方块） 数量未知（冷却相变）

【aether:freezing】aether:freezing
- 输入：#aether:freezable_buckets（如 aether:skyroot_water_bucket、水桶 等 2 种） ×1 → 输出：冰 ×1（4 tick）（0.1 经验）

【botania:mana_infusion】botania:mana_infusion
- 输入：雪块 ×1 → 输出：冰 ×1

【cfm:freezer_solidify】cfm:freezer_solidify
- 输入：水桶 ×1 → 输出：冰 ×1（1000 tick）（1 经验）

【压块机】create:compacting
- 输入：雪块 ×9 → 输出：冰 ×1

【cyclic:crusher】cyclic:crusher
- 输入：浮冰 ×1 → 输出：冰 ×8（条件配方，以游戏内为准）

【工作台】minecraft:crafting_shaped
- 输入：寒冰碎片 ×4 → 输出：冰 ×1

【pneumaticcraft:heat_frame_cooling】pneumaticcraft:heat_frame_cooling
- 输入：#minecraft:water（流体标签） 1000 mB → 输出：冰 ×1

【pneumaticcraft:pressure_chamber】pneumaticcraft:pressure_chamber
- 输入：雪块 ×4 → 输出：冰 ×1

【thermal:chiller】thermal:chiller
- 输入：水（流体） 1000 mB → 输出：冰 ×1

【thermal:press】thermal:press
- 输入：浮冰 ×1、解包模具 ×1 → 输出：冰 ×9
（另有 698 条配方因类型未解析，未参与匹配；以游戏内 JEI 为准）
```

## ice_to_water

```text
找到 1 条「minecraft:flowing_water」相关配方（怎么做）：
共 1 条，涉及 1 类机器，这里每类给 2 条：

【熵变器相变】ae2:entropy
- 输入：雪（方块） 数量未知 → 输出：minecraft:flowing_water（流体） 数量未知（加热相变）
（另有 698 条配方因类型未解析，未参与匹配；以游戏内 JEI 为准）
```

## water_to_air

```text
找到 2 条「minecraft:air」相关配方（怎么做）：
共 2 条，涉及 2 类机器，这里每类给 2 条：

【熵变器相变】ae2:entropy
- 输入：水（流体） 数量未知 → 输出：空气（方块） 数量未知（加热相变）

【industrialforegoing:fluid_extractor】industrialforegoing:fluid_extractor
- 输入：#minecraft:logs（如 ad_astra:glacian_log、ad_astra:stripped_glacian_log、aether:golden_oak_log 等 143 种） ×1 → 输出：空气 ×1、block.industrialforegoing.latex（流体） 1 mB
（另有 698 条配方因类型未解析，未参与匹配；以游戏内 JEI 为准）
```
