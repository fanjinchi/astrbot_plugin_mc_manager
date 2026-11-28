# 流体配方覆盖审计：CTI0.46

原始计数包含同名覆盖前的来源；最终计数是覆盖/死配方/数据表过滤后的逻辑配方。

## 总览

- 最终逻辑配方：25541
- 物品 tag 成员：28144；流体 tag 成员：1454；气体 tag 成员：7
- `item` 槽位：52628
- `tag` 槽位：14038
- `fluid` 槽位：3365
- `fluid_tag` 槽位：1544
- `gas` 槽位：89
- `gas_tag` 槽位：4
- `slurry` 槽位：14

## 含流体/化学品字段的类型

| 类型 | 原始字段 | 最终逻辑配方 | fluid/fluid_tag | gas/gas_tag/slurry | parsed=0 |
|---|---|---:|---:|---:|---:|
| `create:compacting` | fluidTag:2 | 15 | 7 | 0 | 0 |
| `create:filling` | fluidTag:8 | 20 | 20 | 0 | 0 |
| `create:mixing` | fluidTag:11 | 234 | 23 | 0 | 0 |
| `createaddition:liquid_burning` | fluidTag:15 | 0 | 0 | 0 | 0 |
| `cyclic:melter` | fluidTag:1 | 42 | 42 | 0 | 0 |
| `cyclic:solidifier` | mix:135 | 117 | 117 | 0 | 0 |
| `forge:conditional` | <SNBT>:1 | 0 | 0 | 0 | 0 |
| `immersiveengineering:generator_fuel` | fluidTag:5 | 0 | 0 | 0 | 0 |
| `immersivepetroleum:coker` | inputfluid:3,resultfluid:3 | 3 | 6 | 0 | 0 |
| `immersivepetroleum:hydrotreater` | secondary_input:6 | 5 | 10 | 0 | 0 |
| `industrialforegoing:dissolution_chamber` | <SNBT>:56,inputFluid:49,outputFluid:1 | 49 | 49 | 0 | 0 |
| `industrialforegoing:fluid_extractor` | <SNBT>:7 | 7 | 7 | 0 | 0 |
| `industrialforegoing:laser_drill_fluid` | <SNBT>:2 | 0 | 0 | 0 | 0 |
| `mekanism:dissolution` | gasInput:24 | 24 | 0 | 0 | 24 |
| `mekanism:nucleosynthesizing` | gasInput:24 | 24 | 0 | 0 | 0 |
| `mekanism:reaction` | fluidInput:26,gasInput:26,gasOutput:23 | 25 | 25 | 25 | 0 |
| `mekanism:rotary` | fluidInput:40,fluidOutput:40,gasInput:40,gasOutput:40 | 46 | 46 | 46 | 0 |
| `mekanism:washing` | fluidInput:7,slurryInput:7 | 7 | 7 | 7 | 0 |
| `pneumaticcraft:fluid_mixer` | fluid_output:5 | 6 | 8 | 0 | 0 |
| `pneumaticcraft:pressure_chamber` | <SNBT>:1 | 32 | 0 | 0 | 0 |
| `pneumaticcraft:thermo_plant` | fluid_input:35,fluid_output:26 | 37 | 52 | 0 | 0 |
| `thermal:bottler` | fluid_tag:10 | 45 | 45 | 0 | 0 |
| `thermal:compression_fuel` | fluid_tag:1 | 0 | 0 | 0 | 0 |
| `thermal:refinery` | fluid_tag:2 | 7 | 9 | 0 | 0 |

## 疑似有输出但缺输入（需人工区分合法世界转化与缺口）

- `tconstruct:ore_melting`：`tcintegrations:smeltery/melting/metal/calorite/ore_singular`
- `tconstruct:ore_melting`：`tcintegrations:smeltery/melting/metal/cloggrum/ore_singular`
- `tconstruct:ore_melting`：`tcintegrations:smeltery/melting/metal/desh/ore_singular`
- `tconstruct:ore_melting`：`tcintegrations:smeltery/melting/metal/froststeel/ore_singular`
- `tconstruct:ore_melting`：`tcintegrations:smeltery/melting/metal/ostrum/ore_singular`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/slime`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/regeneration`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/strider`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/creeper`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/bee`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/water_breathing`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/skeletons`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/illager`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/guardian`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/night_vision`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/ender_slime`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/shulker`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/piglin`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/turtle`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/magma_cube`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/snow_golem`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/spider`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/drowned`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/strength`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/phantom`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/swiftness`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/meat_soup`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/frog`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/villager`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/silverfish`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/ender`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/sky_slime`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/iron_golem`
- `tconstruct:entity_melting`：`tconstruct:smeltery/entity_melting/terracube`
- `tconstruct:ore_melting`：`tconstruct:smeltery/melting/diamond/ore_singular`
- `tconstruct:melting`：`tconstruct:smeltery/melting/scorched/gauge`
- `tconstruct:ore_melting`：`tconstruct:smeltery/melting/emerald/ore_singular`
- `tconstruct:ore_melting`：`tconstruct:smeltery/melting/metal/silver/ore_singular#1`
- `tconstruct:ore_melting`：`tconstruct:smeltery/melting/metal/silver/ore_singular#2`
- `tconstruct:ore_melting`：`tconstruct:smeltery/melting/metal/tungsten/ore_singular#1`
- `tconstruct:ore_melting`：`tconstruct:smeltery/melting/metal/tungsten/ore_singular#2`
- `tconstruct:ore_melting`：`tconstruct:smeltery/melting/metal/osmium/ore_singular`
- `tconstruct:ore_melting`：`tconstruct:smeltery/melting/metal/tin/ore_singular`
- `tconstruct:ore_melting`：`tconstruct:smeltery/melting/metal/gold/ore_singular`
- `tconstruct:ore_melting`：`tconstruct:smeltery/melting/metal/cobalt/ore_singular`
- `tconstruct:ore_melting`：`tconstruct:smeltery/melting/metal/lead/ore_singular#1`
- `tconstruct:ore_melting`：`tconstruct:smeltery/melting/metal/lead/ore_singular#2`
- `tconstruct:ore_melting`：`tconstruct:smeltery/melting/metal/uranium/ore_singular#1`
- `tconstruct:ore_melting`：`tconstruct:smeltery/melting/metal/uranium/ore_singular#2`
- `tconstruct:ore_melting`：`tconstruct:smeltery/melting/metal/copper/ore_singular`
- 其余 82 条省略。

## 显式排除的数据表（原始出现次数）

- `ad_astra:cryo_fuel_conversion`：4
- `ad_astra:fuel_conversion`：1
- `ad_astra:oxygen_conversion`：2
- `aether:block_placement_ban`：3
- `aether:item_placement_ban`：4
- `createaddition:liquid_burning`：18
- `createoreexcavation:drilling`：11
- `createoreexcavation:extracting`：1
- `cyclic:generator_fluid`：11
- `farmersdelight:food_serving`：1
- `immersiveengineering:generator_fuel`：5
- `immersivepetroleum:reservoirs`：4
- `industrialforegoing:laser_drill_fluid`：2
- `industrialforegoing:laser_drill_ore`：9
- `jeed:effect_provider`：2
- `jeed:potion_provider`：2
- `pneumaticcraft:fuel_quality`：7
- `pneumaticcraft:heat_properties`：33
- `tconstruct:basin_filling`：10
- `tconstruct:material`：695
- `tconstruct:material_fluid`：305
- `tconstruct:material_melting`：297
- `tconstruct:melting_fuel`：18
- `tconstruct:table_filling`：6
- `thermal:compression_fuel`：6
- `thermal:disenchantment_fuel`：1
- `thermal:gourmand_fuel`：19
- `thermal:insolator_catalyst`：4
- `thermal:lapidary_fuel`：8
- `thermal:magmatic_fuel`：2
- `thermal:numismatic_fuel`：17
- `thermal:pulverizer_catalyst`：2
- `thermal:smelter_catalyst`：6
- `thermal:stirling_fuel`：5

## 已登记的后续语义

- `ad_astra:cryo_fuel_conversion`（原始 4）：conversion_ratio 留 #13
- `ad_astra:fuel_conversion`（原始 1）：conversion_ratio 留 #13
- `ad_astra:oxygen_conversion`（原始 2）：conversion_ratio 留 #13
- `ae2:entropy`（原始 10）：相变/无固定 mB 留 #13
- `thermal:insolator`（原始 252）：隐式水与 water_mod 留 #12
- Thermal `chance>1` 保底+概率：见 #12；当前未在本任务改写。
- MI/GTCEu/Tech Reborn/Ender IO 等未安装模组：见 #10 后续清单。
