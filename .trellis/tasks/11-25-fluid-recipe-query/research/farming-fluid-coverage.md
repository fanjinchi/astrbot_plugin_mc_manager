# 流体配方覆盖审计：Farming

原始计数包含同名覆盖前的来源；最终计数是覆盖/死配方/数据表过滤后的逻辑配方。

## 总览

- 最终逻辑配方：28343
- 物品 tag 成员：38030；流体 tag 成员：79；气体 tag 成员：0
- `item` 槽位：61915
- `tag` 槽位：8435
- `fluid` 槽位：1490
- `fluid_tag` 槽位：52
- `gas` 槽位：0
- `gas_tag` 槽位：0
- `slurry` 槽位：0

## 含流体/化学品字段的类型

| 类型 | 原始字段 | 最终逻辑配方 | fluid/fluid_tag | gas/gas_tag/slurry | parsed=0 |
|---|---|---:|---:|---:|---:|
| `create:compacting` | fluidTag:2 | 13 | 9 | 0 | 0 |
| `create:filling` | fluidTag:10 | 89 | 89 | 0 | 0 |
| `create:mixing` | fluidTag:42 | 1166 | 1146 | 0 | 0 |
| `createaddition:liquid_burning` | fluidTag:15 | 0 | 0 | 0 | 0 |
| `createdieselgenerators:bulk_fermenting` | fluidTag:1 | 4 | 4 | 0 | 0 |
| `createdieselgenerators:distillation` | fluidTag:2 | 2 | 4 | 0 | 0 |
| `youkaisfeasts:simple_fermentation` | inputFluid:18,outputFluid:18 | 18 | 15 | 0 | 0 |

## 疑似有输出但缺输入（需人工区分合法世界转化与缺口）

- `create:mixing`：`laowu:liquid_cat_mixing`

## 显式排除的数据表（原始出现次数）

- `createaddition:liquid_burning`：14
- `crockpot:food_values`：80
- `crockpot:parrot_feeding`：13
- `farmersdelight:food_serving`：1
- `jeed:effect_provider`：4
- `jeed:potion_provider`：1
- `quark:mixed_exclusion`：3

## 已登记的后续语义

- Thermal `chance>1` 保底+概率：见 #12；当前未在本任务改写。
- MI/GTCEu/Tech Reborn/Ender IO 等未安装模组：见 #10 后续清单。
