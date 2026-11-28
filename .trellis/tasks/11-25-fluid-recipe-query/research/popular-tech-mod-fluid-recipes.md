# Research: 热门科技模组流体配方与特殊配方语义

- Query: 调查 Create / Mekanism / Thermal / Immersive Engineering / Industrial Foregoing / PneumaticCraft / Tinkers' Construct / Modern Industrialization / GregTech CEu (Modern) / Tech Reborn / Ender IO / Actually Additions / Ad Astra 等模组的流体配方 JSON/codec 形状与特殊语义，判断本项目通用解析器还缺什么。
- Scope: mixed（官方 GitHub 源码/生成数据为主；本地 CTI 1.19.2 与 Farming 1.20.1 服务端 JAR 只读抽样作实证）
- Date: 2026-11-25
- 基线：`.trellis/tasks/11-25-fluid-recipe-query/research/fluid-recipe-audit.md`（下称“现有审计”）。本文只补充其未覆盖或未验证的部分，不重复已确认结论。

## 证据标记

- **【源码】**：模组官方 GitHub 仓库对应版本的 serializer/codec/机器代码。
- **【实测 JSON】**：官方仓库生成资源，或本地整合包 JAR 内的真实配方 JSON。
- **【文档】**：模组官方文档（非百科）。
- **【推断】**：只由代码结构推导、没有找到真实样本；文中会显式标注。
- 本文引用的分支/文件均为 2026-11-25 抓取时的状态；Mekanism/Create 等仓库的“分支 tip”可能比本地 1.19.2/1.20.1 JAR 新一个小版本，形状差异已单独注明。

---

## 0. 结论摘要

1. **现有审计漏掉的最大一类不是“新模组”，而是“同一模组内的字段别名与角色判定”**：
   - Create 材料里的 `fluidTag`（现有 `_ref_of` 完全不识别）；
   - Thermal 的 `fluid_tag`（不是 `fluidTag`）；
   - IE/IEp 的 `input0`、`input1`、`inputfluid`、`resultfluid`、`secondary_result`；
   - PNC 的 `fluid_input` / `fluid_output` / `input1` / `input2`；
   - Mek 的 `fluidInput` / `fluidOutput`；
   - IF 的 `outputFluid`（现有 `_extract_outputs` 没有这个键）。
2. **`chance` 至少有 5 种语义**，不能全局 `chance > 1 → 1.0`：
   - Create 普通加工：0~1 概率；
   - Create `sequenced_assembly`：权重池（120.0 表示权重 120，不是 12000%）；
   - Thermal：>1 表示“保底整数 + 小数概率”（4.5 = 4 个 + 50% 第 5 个）；
   - GTCEu：整数/10000，且有 OR/AND/XOR/FIRST 逻辑；
   - IE Petroleum：字符串 `"0.05"`。
3. **“配方目录里的数据表”比现有审计列出的更多**：IE `generator_fuel`、Thermal 的 `*_fuel` / `*_catalyst`、AA `liquid_fuel`、TCon `material_fluid` / `material_melting`、IF 的激光钻世界生成表等。它们不是可合成配方，误入库会让 AI 把“燃料热值/材料定义/世界生成”说成“怎么做”。
4. **隐式输入**：Thermal 的 Insolator 在 JSON 中没有水，但代码固定把 `water`/`water_mod` 作为流体输入加入；只读 JSON 会漏掉“要水”。
5. **双向/多方向**：Mek `rotary` 一份 JSON 同时声明两个方向；Ender IO `tank` 用 `is_emptying`（1.21 为 `mode`）翻转流体角色；PNC `amadron` 用 `type: FLUID|ITEM` tagged union。不能按“所有输入 → 所有输出”合并。
6. **1.21 是另一套栈**：NeoForge `FluidStack` 输出改为 `{"id":..., "amount":...}`；输入用 `SizedFluidIngredient` 扁平形式 `{"fluid":"...","amount":...}` / `{"fluid":"#tag","amount":...}`；配方目录从 `recipes/` 改为 `recipe/`；物品输出也改为 `{"id":...}`。因此 `id` 不能无条件当物品。
7. **务实范围**：当前 CTI 1.19.2 / Farming 1.20.1 实际安装的模组里，Create、Mekanism、Thermal、IE、IEp、IF、PNC、TCon 必须补；Ad Astra/AE2/Cyclic/CreateAddition 需要小补或明确跳过；MI、GTCEu Modern、Tech Reborn、Ender IO、Actually Additions 当前包没有，建议记后续 issue，不要塞进本任务。

---

## 1. 版本/格式总表（先看这张）

| 模组 | 1.19.2 | 1.20.1 | 1.21.x | 流体输入主键 | 流体输出主键 | 数量键 | tag 写法 |
|---|---|---|---|---|---|---|---|
| Create | 0.5.1.i | 6.0.8 | 6.x | `ingredients[]` 中的 `fluid` / `fluidTag`；1.21 `neoforge:single` / `neoforge:tag` | `results[]` 中 `fluid`；1.21 `id` | `amount` | 1.19/1.20 `fluidTag`；1.21 `type:neoforge:tag` + `tag` |
| Mekanism | 10.3.x | 10.x | 10.7+ | `fluidInput`（1.21 `fluid_input`） | `fluidOutput`（1.21 `fluid_output`） | `amount` | `tag` |
| Thermal | 10.3.x | 11.x | 未验证（无 1.21 分支） | `ingredient(s)` 中 `fluid` / `fluid_tag` | `result(s)` 中 `fluid` | `amount` 或 `count` | `fluid_tag` |
| Immersive Engineering | 9.2.x | 10.x | 11.x | `fluid`、`input0`、`input1` | `fluid`（发酵/压榨）、`result`（精炼/搅拌） | `amount` | `tag` |
| Immersive Petroleum | 4.2.x | 未验证 | 未验证 | `input`、`inputfluid` | `result`、`resultfluid`、`results[]` | `amount` | `tag` |
| Industrial Foregoing | 3.3.x | 3.x | 1.21 | `inputFluid` | `outputFluid` | SNBT `Amount`；1.21 `amount` | 无（1.21 用 `fluid`/`id`） |
| PneumaticCraft | 4.3.x | 6.x | 有 1.21 分支，未验证 | `fluid_input`、`input1`、`input2`、`input` | `fluid_output`、`results[]`、`result` | `amount` | `tag`（`type:pneumaticcraft:fluid`） |
| Tinkers' Construct | 3.8.x | 3.9/3.10 | 无 1.21 分支 | `fluid` | `result`、`byproducts[]`、`fluid`（浇筑类为输入） | `amount` | `tag` |
| Modern Industrialization | — | 1.20.1 | 1.21 分支未验证 | `fluid_inputs` | `fluid_outputs` | `amount`（内部 ×81） | 不支持 tag |
| GTCEu Modern | — | 1.20.1 | 1.21 | `inputs.fluid[].content` | `outputs.fluid[].content` | `amount` | `value.tag` |
| Tech Reborn | 1.19 | 1.20.1 | 1.21 | `tank` 或 cell `holder` | `tank` 或 cell 结果 | `amount`/`droplets` | 无 |
| Ender IO | 1.19.2 | 1.20.1 | 1.21.1 | `fluid`（角色看 `is_emptying`/`mode`） | 同上 | `amount` | 无 |
| Actually Additions | — | 1.20.1 | 1.21 | `ingredient` | `result` | `amount` | 无 |
| Ad Astra | 1.19.2 | 1.20.1 | 1.21.1 | 1.19 `input` 字符串/`#tag`；1.20 `ingredient`；1.21 `common_storage_lib_resources:base` | 1.19 `output` 字符串；1.20 `millibuckets`；1.21 `amount`+`id` | 1.19 比例；1.20 `millibuckets`；1.21 `amount` | 1.19 `#tag`；1.20 `tag`；1.21 `values.tag` |

注：1.21 的 `recipe/` 单数目录、物品 `{"id":...}`、`components` 取代 `nbt` 是平台级变化，不是单个模组行为。项目 `RECIPE_RE` 已兼容 `recipes?`，但输出解析还没兼容 `id` 的流体歧义。

平台级来源（NeoForge 1.21）：

- https://github.com/neoforged/NeoForge/blob/1.21.1/src/main/java/net/neoforged/neoforge/fluids/FluidStack.java
- https://github.com/neoforged/NeoForge/blob/1.21.1/src/main/java/net/neoforged/neoforge/fluids/crafting/SizedFluidIngredient.java
- https://github.com/neoforged/NeoForge/blob/1.21.1/src/main/java/net/neoforged/neoforge/fluids/crafting/FluidIngredient.java
- https://github.com/neoforged/NeoForge/blob/1.21.1/src/main/java/net/neoforged/neoforge/fluids/crafting/SimpleFluidIngredient.java

---

## 2. 按模组

### 2.1 Create

**版本**：本地 CTI 1.19.2 = `create-1.19.2-0.5.1.i.jar`；Farming 1.20.1 = `create-1.20.1-6.0.8.jar`；官方 1.21.1 分支。

**实际 JSON（1.19.2/1.20.1，实测）**

```json
{
  "type": "create:filling",
  "ingredients": [
    {"item": "create:blaze_cake_base"},
    {"amount": 250, "fluid": "minecraft:lava", "nbt": {}}
  ],
  "results": [{"item": "create:blaze_cake"}]
}
```

```json
{
  "type": "create:emptying",
  "ingredients": [{"item": "create:builders_tea"}],
  "results": [
    {"item": "minecraft:glass_bottle"},
    {"amount": 250, "fluid": "create:tea"}
  ]
}
```

```json
{
  "type": "create:mixing",
  "heatRequirement": "heated",
  "ingredients": [
    {"tag": "minecraft:leaves"},
    {"amount": 250, "fluid": "minecraft:water", "nbt": {}},
    {"amount": 250, "fluidTag": "forge:milk"}
  ],
  "results": [{"amount": 500, "fluid": "create:tea"}]
}
```

- `ingredients` 是**物品与流体混排**的数组；`results` 也可同时有物品与流体。
- 1.19/1.20 的流体 tag 键是 **`fluidTag`**，不是 `fluid_tag` / `tag`。
- `nbt: {}` 是 Forge `FluidStack` 的 NBT 字段；空对象很常见。
- `heatRequirement`（`heated`/`superheated`）与 `processingTime` 可选。
- **注意版本号陷阱**：Farming 的 Create 是 6.0.8（1.20.1），但仍使用 `item`/`fluid`/`fluidTag` 旧格式；不能因为“Create 6”就按 1.21 的 `id`/`neoforge:single` 处理。1.21 才切到新格式。

**特殊语义**

- **`sequenced_assembly`**：`sequence` 内是完整的子配方对象（可能是 `create:deploying`、`create:filling` 等），`loops` 表示重复次数，`transitionalItem` 是中间物。`results` 的 `chance` 是**权重**：

```json
{"chance": 120.0, "item": "create:precision_mechanism"},
{"chance": 8.0, "item": "create:golden_sheet"}
```

  `SequencedAssemblyRecipe.rollResult()` 以 `Σchance` 为总权重随机；主产物权重 120 是“几乎必出”，不是 12000%。【源码】
- **普通加工 `crushing` / `milling` / `splashing`**：`chance` 是 0~1 概率（0.75 = 75%），且对 `count` 逐个 roll。`ProcessingOutput.rollOutput()` 中 `chance < 1` 时按 count 循环扣减，`>=1` 直接必出。【源码】
- **`create:filling` 与 `create:emptying` 是同一台机器/两种方向**；`emptying` 的流体在 `results`，`filling` 的流体在 `ingredients`。不能靠“根级 fluid”统一判角色。

**1.21 变化（官方生成资源，实测）**

```json
{
  "type": "create:filling",
  "ingredients": [
    {"item": "minecraft:glass_bottle"},
    {"type": "neoforge:single", "amount": 250, "fluid": "minecraft:lava"}
  ],
  "results": [{"id": "minecraft:honey_bottle"}]
}
```

```json
{
  "type": "create:filling",
  "ingredients": [
    {"item": "minecraft:glass_bottle"},
    {"type": "neoforge:tag", "amount": 250, "tag": "c:honey"}
  ],
  "results": [{"id": "minecraft:honey_bottle"}]
}
```

- 目录：`data/create/recipe/`（单数）。
- 物品结果 `{"id":...}`；流体结果 `{"amount":250,"id":"create:tea"}`。
- 字段：`processing_time`、`heat_requirement`（snake_case）；`ingredients`/`results` 变成 `Either<SizedFluidIngredient, Ingredient>` / `Either<FluidStack, ProcessingOutput>`。【源码】
- `sequenced_assembly` 结构不变，`chance` 仍是权重，只是物品改用 `id`。

**对本项目解析器的影响**

- `_ref_of()` 目前只认 `fluid`、`tag`（且 `tag` 必须带 `amount`），**不认 `fluidTag`** → Create 材料中的牛奶/巧克力等会丢。
- `_out_of()` 先认 `item`/`id`，1.21 的 `{"amount":250,"id":"create:tea"}` 会被误判成物品 `create:tea`。
- `_extract_outputs()` 对 `sequenced_assembly` 已做权重归一，但 `chance > 1` 的全局 clamp 会破坏其它模组（见 §3）。
- `sequence` 已展开为输入，但没有展开子配方里的 `fluidTag`（未来会漏）。
- `fluidTag` 的 tag 需要独立的流体 tag 展开表，不能复用 `item_tag`。

**能否归入当前任务**：**能，P0**。当前两个包都大量使用 Create，`fluidTag` 与 `emptying` 输出是必须补的。

**来源**

- https://github.com/Creators-of-Create/Create/blob/mc1.19/0.5.1/src/main/java/com/simibubi/create/content/processing/recipe/ProcessingRecipe.java
- https://github.com/Creators-of-Create/Create/blob/mc1.20.1/dev/src/main/java/com/simibubi/create/content/processing/recipe/ProcessingOutput.java
- https://github.com/Creators-of-Create/Create/blob/mc1.20.1/dev/src/main/java/com/simibubi/create/content/processing/sequenced/SequencedAssemblyRecipe.java
- https://github.com/Creators-of-Create/Create/blob/mc1.20.1/dev/src/main/java/com/simibubi/create/content/processing/sequenced/SequencedAssemblyRecipeSerializer.java
- https://github.com/Creators-of-Create/Create/blob/mc1.21.1/dev/src/main/java/com/simibubi/create/content/processing/recipe/ProcessingRecipeParams.java
- https://github.com/Creators-of-Create/Create/blob/mc1.21.1/dev/src/main/java/com/simibubi/create/content/processing/recipe/ProcessingOutput.java
- 实测：`create-1.19.2-0.5.1.i.jar!data/create/recipes/{filling,emptying,mixing,compacting,sequenced_assembly}/*.json`；`create-1.20.1-6.0.8.jar!data/create/recipes/*`；1.21 生成资源见上列 GitHub 路径。

---

### 2.2 Mekanism

**版本**：本地 1.19.2 = 10.3.9.13；官方 1.20.x、1.21.x。

**实际 JSON（1.19.2/1.20.1，实测）**

```json
{"type":"mekanism:rotary","fluidInput":{"amount":1,"tag":"forge:brine"},"fluidOutput":{"amount":1,"fluid":"mekanism:brine"},"gasInput":{"amount":1,"gas":"mekanism:brine"},"gasOutput":{"amount":1,"gas":"mekanism:brine"}}
```

```json
{"type":"mekanism:reaction","duration":400,"energyRequired":200,"fluidInput":{"amount":200,"tag":"minecraft:water"},"gasInput":{"amount":100,"gas":"mekanism:ethene"},"gasOutput":{"amount":10,"gas":"mekanism:oxygen"},"itemInput":{"ingredient":{"item":"mekanism:substrate"}},"itemOutput":{"count":8,"item":"mekanism:substrate"}}
```

```json
{"type":"mekanism:washing","fluidInput":{"amount":5,"tag":"minecraft:water"},"output":{"amount":1,"slurry":"mekanism:clean_copper"},"slurryInput":{"amount":1,"slurry":"mekanism:dirty_copper"}}
```

```json
{"type":"mekanism:separating","input":{"amount":10,"tag":"forge:brine"},"leftGasOutput":{"amount":1,"gas":"mekanism:sodium"},"rightGasOutput":{"amount":1,"gas":"mekanism:chlorine"}}
```

```json
{"type":"mekanism:dissolution","gasInput":{"amount":1,"gas":"mekanism:sulfuric_acid"},"itemInput":{"ingredient":{"tag":"forge:ores/copper"}},"output":{"amount":1000,"chemicalType":"slurry","slurry":"mekanism:dirty_copper"}}
```

- 1.19/1.20 全部是 camelCase：`fluidInput`、`fluidOutput`、`gasInput`、`gasOutput`、`slurryInput`、`leftGasOutput`、`rightGasOutput`、`energyRequired`。
- 化学品栈用不同键：`gas` / `slurry` / `infuse_type` / `pigment`；`chemicalType` 可能出现在输出里（`slurry`）。
- `washing` 没有物品输入，只有 `fluidInput` + `slurryInput` → `output.slurry`；只解析流体无法形成完整配方。
- `separating` 的 `input` 用 `tag`，是**流体 tag**；输出是左右两个气体。
- `rotary` 一份 JSON 同时有流体→气体与气体→流体的字段，必须拆成两条方向记录。

**1.21 变化（源码）**

- 常量改为 snake_case：`fluid_input`、`chemical_input`、`item_input`、`energy_required`、`secondary_chance` 等。【源码 `SerializationConstants`】
- 流体输入用 `SizedFluidIngredient.FLAT_CODEC` → `{"amount":1000,"fluid":"minecraft:water"}` 或 `{"amount":1000,"fluid":"#tag"}`；流体输出用 NeoForge `FluidStack.CODEC` → `{"amount":1000,"id":"minecraft:water"}`。【源码】
- `RotaryRecipeSerializer` 同时支持“四字段 / 两字段（液→气）/ 两字段（气→液）”三种 codec 备选。【源码】
- 具体 `reaction` 的 1.21 字段（`main_input`/`extra_input`/`secondary_output`）由常量推断，未找到 1.21 生成 JSON 逐项核对。

**特殊语义**

- 双向 rotary；多输入（流体+气体+物品）；多输出（气体+物品+流体）。
- 化学品体系（gas/slurry/pigment/infuse_type）与流体是并列材料类型，不是“流体子类”。
- `energyRequired` 是总能量；`duration` 是 tick；`per_tick_usage` 在 1.21 才出现。

**对本项目解析器的影响**

- 现有 `_extract_inputs` 完全没有 `fluidInput` / `fluid_input` / `gasInput` / `slurryInput`；`_extract_outputs` 没有 `fluidOutput` / `gasOutput` / `leftGasOutput` / `rightGasOutput`。
- `rotary` 即使补了键，也不能简单“所有输入→所有输出”，必须方向拆分。
- 若要完整支持气体/泥浆，需要新的 `kind` 与查询路径；本任务可只做流体列 + rotary 拆分，化学品记后续。

**能否归入当前任务**：**部分能，P0/P1**。`fluidInput`/`fluidOutput` 别名与 rotary 方向拆分属于当前任务；gas/slurry 全体系查询建议 P1。

**来源**

- https://github.com/mekanism/Mekanism/blob/1.20.x/src/datagen/generated/mekanism/data/mekanism/recipes/rotary/brine.json
- https://github.com/mekanism/Mekanism/blob/1.20.x/src/datagen/generated/mekanism/data/mekanism/recipes/reaction/substrate/water_ethene.json
- https://github.com/mekanism/Mekanism/blob/1.20.x/src/datagen/generated/mekanism/data/mekanism/recipes/separator/brine.json
- https://github.com/mekanism/Mekanism/blob/1.20.x/src/datagen/generated/mekanism/data/mekanism/recipes/processing/copper/slurry/clean.json
- https://github.com/mekanism/Mekanism/blob/1.21.x/src/api/java/mekanism/api/SerializationConstants.java
- https://github.com/mekanism/Mekanism/blob/1.21.x/src/main/java/mekanism/common/recipe/serializer/RotaryRecipeSerializer.java
- https://github.com/mekanism/Mekanism/blob/1.21.x/src/api/java/mekanism/api/recipes/ingredients/FluidStackIngredient.java

---

### 2.3 Thermal Series

**版本**：本地 1.19.2 = thermal_expansion 10.3.1.25；官方 1.20.1（Thermal 11）。无 1.21 分支。

**实际 JSON（1.19.2/1.20.1，实测）**

```json
{
  "type": "thermal:refinery",
  "ingredient": {"fluid_tag": "forge:crude_oil", "amount": 100},
  "result": [
    {"fluid": "thermal:heavy_oil", "amount": 40},
    {"fluid": "thermal:light_oil", "amount": 60},
    {"item": "thermal:bitumen", "chance": 0.10}
  ],
  "energy": 6000,
  "experience": 0.2
}
```

```json
{
  "type": "thermal:bottler",
  "ingredients": [
    {"item": "minecraft:black_concrete_powder"},
    {"fluid": "minecraft:water", "amount": 1000}
  ],
  "result": [{"item": "minecraft:black_concrete"}],
  "experience": 0.1
}
```

```json
{
  "type": "thermal:pyrolyzer",
  "ingredient": {"item": "thermal:bitumen"},
  "result": [
    {"item": "thermal:coal_coke"},
    {"item": "thermal:tar", "chance": 0.50},
    {"fluid": "thermal:heavy_oil", "amount": 50}
  ],
  "energy": 4000,
  "experience": 0.15
}
```

- 流体 tag 键是 **`fluid_tag`**（下划线），不是 Create 的 `fluidTag`。
- `MachineRecipeSerializer` 同时接受 `ingredient`/`ingredients`、`result`/`results`/`output`/`outputs`；流体数量接受 `amount` 或 **`count`**。【源码】
- `experience` 是 1.20 新增（1.19 部分类型没有）；`energy` 为总能量。

**特殊语义**

- **`chance > 1` 是“平均数量”**：`MachineBlockEntity.resolveOutputs()` 中 `chance <= 1` 按概率；`chance > 1` 先给 `(int)chance * count` 个保底，再对小数部分 roll。例：`chance: 4.5` = 4 个 + 50% 第 5 个；`chance: 6.0` = 6 个。全局 `chance > 1 → 1.0` 会把 6 个压成 1 个概率，完全错误。【源码】
- **Insolator 隐式水**：JSON 只有 `water_mod`/`energy_mod`，`InsolatorRecipe` 在读取时把 `Fluids.WATER` 以 `defaultWater * water_mod` 加入 `inputFluids`。AI 若只看 JSON 会说“不需要水”。【源码】
- 催化剂不是普通输入，而是**独立配方类型**修改概率/能耗：`thermal:insolator_catalyst`、`thermal:pulverizer_catalyst`、`thermal:smelter_catalyst`，字段 `primary_mod`/`secondary_mod`/`energy_mod`/`min_chance`/`use_chance`。
- 燃料是独立数据表：`thermal:compression_fuel`、`thermal:magmatic_fuel`、`thermal:numismatic_fuel` 等，字段 `ingredient`（流体 tag/物品）+ `energy`，没有产物。

**对本项目解析器的影响**

- `_ref_of()` 不认 `fluid_tag`；Thermal refinery/crucible 等输入 tag 会丢。
- `_count_of()` 流体只认 `amount`，Thermal 的 `count` 会记 0。
- 全局 clamp 破坏 `chance > 1`。
- `energy`/`experience` 已覆盖；`ingredients` 已覆盖；但 `fluid_tag` 与隐式水需要特殊处理。
- 催化剂/燃料表需要加入 `_DATA_TABLE_TYPES`，否则补了 `fluid_tag` 后会把燃料表当“输入但无输出”的配方入库。

**能否归入当前任务**：**能，P0**（`fluid_tag`、`count`、chance 语义、数据表排除、隐式水提示）。

**来源**

- https://github.com/CoFH/CoFHCore/blob/1.20.1/src/main/java/cofh/lib/common/fluid/FluidIngredient.java
- https://github.com/CoFH/ThermalCore/blob/1.20.1/src/main/java/cofh/thermal/core/util/recipes/machine/InsolatorRecipe.java
- https://github.com/CoFH/ThermalCore/blob/1.20.1/src/main/java/cofh/thermal/lib/common/block/entity/MachineBlockEntity.java
- https://github.com/CoFH/ThermalCore/blob/1.20.1/src/main/java/cofh/thermal/lib/util/recipes/MachineRecipeSerializer.java
- https://github.com/CoFH/ThermalCore/blob/1.20.1/src/main/resources/data/thermal/recipes/fuels/compression/compression_creosote.json
- https://github.com/CoFH/ThermalExpansion/blob/1.20.1/src/main/resources/data/thermal/recipes/machines/refinery/refinery_crude_oil.json
- 实测：`thermal_expansion-1.19.2-10.3.1.25.jar!data/thermal/recipes/machines/*`。

---

### 2.4 Immersive Engineering（含 Immersive Petroleum）

**版本**：本地 IE 1.19.2 = 9.2.4；官方 1.20.1；1.21.1 已移植。Immersive Petroleum 本地 1.19.2 = 4.2.0。

**实际 JSON（1.19.2/1.20.1，实测）**

```json
{"type":"immersiveengineering:bottling_machine","fluid":{"amount":125,"tag":"forge:redstone_acid"},"input":{"item":"minecraft:copper_block"},"results":[{"item":"minecraft:exposed_copper"}]}
```

```json
{
  "type": "immersiveengineering:refinery",
  "catalyst": {"tag": "forge:dusts/saltpeter"},
  "energy": 80,
  "input0": {"amount": 8, "tag": "forge:plantoil"},
  "input1": {"amount": 8, "tag": "forge:ethanol"},
  "result": {"amount": 16, "fluid": "immersiveengineering:biodiesel"}
}
```

- **refinery 可以有两个流体输入槽 `input0`/`input1`**，不是只有 `input0`；`acetaldehyde.json` 只有 `input0`。【实测】

```json
{"type":"immersiveengineering:mixer","energy":3200,"fluid":{"amount":500,"tag":"minecraft:water"},"inputs":[{"base_ingredient":{"tag":"forge:sand"},"count":2},{"tag":"forge:gravel"},{"tag":"forge:clay"}],"result":{"amount":500,"fluid":"immersiveengineering:concrete"}}
```

```json
{"type":"immersiveengineering:fermenter","energy":6400,"fluid":{"amount":80,"fluid":"immersiveengineering:ethanol"},"input":{"item":"minecraft:apple"}}
```

```json
{"type":"immersiveengineering:generator_fuel","burnTime":250,"fluidTag":"forge:biodiesel"}
```

- IE 的流体栈 tag 键是 **`tag`**（不是 `fluidTag`/`fluid_tag`）。
- 根级 `fluid` 的角色随类型变：`bottling_machine`/`mixer` 是输入；`fermenter`/`squeezer` 是输出。
- `refinery` 的 `catalyst` 是独立槽位（不应当普通消耗输入），`result` 是唯一流体输出。
- `generator_fuel` 是燃料数据表（`burnTime`），不是配方。

**Immersive Petroleum（实测）**

```json
{
  "type": "immersivepetroleum:hydrotreater",
  "time": 60, "energy": 61440,
  "result": {"fluid": "pneumaticcraft:plastic", "amount": 1000},
  "input": {"tag": "forge:ethylene", "amount": 100},
  "secondary_result": {"item": "immersivepetroleum:bitumen", "chance": "0.05"}
}
```

- `secondary_result.chance` 是**字符串** `"0.05"`，不是数字。
- `distillation`：`input` 单流体 + `results[]` 多流体 + `time`/`energy`。
- `coker`：`inputfluid` / `resultfluid`（全小写、无下划线）+ 物品 `input`/`result`。
- `reservoirs`：世界生成数据表，`fluid` + `fluidcapacity`/`weight` + 生物群系/维度过滤；不是配方。

**1.21 变化（官方生成资源，实测）**

```json
{
  "type": "immersiveengineering:refinery",
  "catalyst": {"tag": "c:plates/silver"},
  "energy": 120,
  "input0": {"amount": 8, "tag": "c:ethanol"},
  "result": {"amount": 8, "id": "immersiveengineering:acetaldehyde"}
}
```

- 目录 `data/immersiveengineering/recipe/`（单数）；物品/流体结果改用 `id`；流体**输入**仍用 `tag` + `amount`。

**对本项目解析器的影响**

- 现有只读 `input`/`inputs`/`fluid`（根级），不读 `input0`/`input1`；IE refinery 会只剩输出，AI 只能说“怎么做”不能答“用途”。
- 不读 `catalyst` 角色；AI 会把催化剂当普通材料或漏掉。
- `generator_fuel` 的 `fluidTag` 根级不会被读，但应显式跳过，避免未来补 `fluidTag` 后误入库。
- IEp `inputfluid`/`resultfluid`/`secondary_result` 全未读；`chance` 字符串会让 `float()` 失败或忽略。

**能否归入当前任务**：**能，P0**（IE + IEp 都在 CTI 1.19.2 实际安装）。

**来源**

- https://github.com/BluSunrize/ImmersiveEngineering/blob/1.20.1/src/generated/resources/data/immersiveengineering/recipes/refinery/biodiesel.json
- https://github.com/BluSunrize/ImmersiveEngineering/blob/1.20.1/src/generated/resources/data/immersiveengineering/recipes/mixer/concrete.json
- https://github.com/BluSunrize/ImmersiveEngineering/blob/1.20.1/src/generated/resources/data/immersiveengineering/recipes/bottling/copper_aging.json
- https://github.com/BluSunrize/ImmersiveEngineering/blob/1.20.1/src/generated/resources/data/immersiveengineering/recipes/generator_fuel/biodiesel.json
- https://github.com/BluSunrize/ImmersiveEngineering/blob/1.21.1/src/generated/resources/data/immersiveengineering/recipe/refinery/acetaldehyde.json
- 实测：`ImmersiveEngineering-1.19.2-9.2.4-170.jar!data/immersiveengineering/recipes/*`；`ImmersivePetroleum-1.19.2-4.2.0-29.jar!data/immersivepetroleum/recipes/*`。

---

### 2.5 Industrial Foregoing

**版本**：本地 1.19.2 = 3.3.2.4；官方 1.20 / 1.21。

**实际 JSON（1.19.2/1.20.1，实测）**

```json
{
  "type": "industrialforegoing:dissolution_chamber",
  "input": [{"item": "minecraft:glass_pane"}],
  "inputFluid": "{Amount:300,FluidName:\"industrialforegoing:pink_slime\"}",
  "output": {"count": 1, "item": "industrialforegoing:pink_slime"},
  "outputFluid": "{Amount:150,FluidName:\"minecraft:water\"}",
  "processingTime": 200
}
```

```json
{
  "type": "industrialforegoing:fluid_extractor",
  "breakChance": 0.01,
  "defaultRecipe": false,
  "input": {"item": "minecraft:oak_log"},
  "output": "{Amount:2,FluidName:\"industrialforegoing:latex\"}",
  "result": "minecraft:stripped_oak_log"
}
```

```json
{
  "type": "industrialforegoing:laser_drill_fluid",
  "catalyst": {"item": "industrialforegoing:laser_lens15"},
  "entity": "minecraft:empty",
  "output": "{Amount:50,FluidName:\"pneumaticcraft:oil\"}",
  "pointer": 0,
  "rarity": [{"weight": 8, "depth_min": 20, "depth_max": 60, "whitelist": {...}, "blacklist": {}}]
}
```

- 1.19/1.20 的流体栈是 **SNBT 字符串**：`{Amount:...,FluidName:"..."}`，输入/输出都可能。
- `dissolution_chamber` 的 `input` 是**多槽列表**（现有 `_MULTI_SLOT_INPUT_TYPES` 已处理），`inputFluid`/`outputFluid` 都是可选的。
- `laser_drill_fluid` 有 `rarity[].weight` + 生物群系/深度过滤，是世界生成加权池，不是可合成配方；`fluid_extractor` 的 `breakChance` 是“机器/原木损坏概率”，不是产物概率。

**1.21 变化（官方生成资源，实测）**

```json
{
  "type": "industrialforegoing:dissolution_chamber",
  "input": [{"tag": "c:plastics"}, ...],
  "inputFluid": {"amount": 500, "fluid": "industrialforegoing:pink_slime"},
  "output": {"count": 1, "id": "industrialforegoing:machine_frame_advanced"},
  "outputFluid": {"amount": 150, "id": "minecraft:water"},
  "processingTime": 300
}
```

```json
{
  "type": "industrialforegoing:fluid_extractor",
  "output": {"amount": 4, "id": "industrialforegoing:latex"},
  "result": {"Name": "minecraft:stripped_acacia_log", "Properties": {"axis": "y"}}
}
```

- SNBT → 对象；输出流体用 `id`；`fluid_extractor` 的 `result` 从字符串变成 block state 对象。
- 1.21 的 `laser_drill_fluid` 仍是加权世界生成，`output` 变为对象、`rarity` 改为 `biome_filter`/`dimension_filter`。

**对本项目解析器的影响**

- `outputFluid` **完全未读**（现有代码只读 `result`/`results`/`output`/`outputs`）；这是本任务最直接的漏项之一。
- 1.21 `outputFluid` 的 `id` 若按通用 `_out_of` 会被误判为物品。
- `laser_drill_fluid` 的 `output` 是 SNBT 字符串，`_out_of` 会把它当物品 ID（形如 `{Amount:50,...}`），必须跳过或特殊处理。
- `fluid_extractor` 的 `breakChance` 不应被当成产物概率。

**能否归入当前任务**：**能，P0**（CTI 1.19.2 有 IF；Farming 无 IF，但通用解析器应覆盖）。

**来源**

- https://github.com/InnovativeOnlineIndustries/Industrial-Foregoing/blob/1.20/src/generated/resources/data/industrialforegoing/recipes/dissolution_chamber/xp_bottles.json
- https://github.com/InnovativeOnlineIndustries/Industrial-Foregoing/blob/1.20/src/generated/resources/data/industrialforegoing/recipes/fluid_extractor/oak.json
- https://github.com/InnovativeOnlineIndustries/Industrial-Foregoing/blob/1.20/src/generated/resources/data/industrialforegoing/recipes/laser_drill_fluid/oil.json
- https://github.com/InnovativeOnlineIndustries/Industrial-Foregoing/blob/1.21/src/generated/resources/data/industrialforegoing/recipe/dissolution_chamber/pink_slime_ball.json
- 实测：`industrial-foregoing-1.19.2-3.3.2.4-9.jar!data/industrialforegoing/recipes/*`。

---

### 2.6 PneumaticCraft: Repressurized

**版本**：本地 1.19.2 = 4.3.15；官方 1.20.1；1.21 分支存在但未验证。

**实际 JSON（1.19.2/1.20.1，实测）**

```json
{
  "type": "pneumaticcraft:thermo_plant",
  "exothermic": false,
  "fluid_input": {"type": "pneumaticcraft:fluid", "amount": 1000, "tag": "forge:biodiesel"},
  "fluid_output": {"amount": 1000, "fluid": "pneumaticcraft:lubricant"},
  "item_input": {"tag": "forge:dusts/redstone"},
  "temperature": {"min_temp": 373}
}
```

```json
{
  "type": "pneumaticcraft:fluid_mixer",
  "fluid_output": {"amount": 50, "fluid": "pneumaticcraft:biodiesel"},
  "input1": {"type": "pneumaticcraft:fluid", "amount": 25, "tag": "forge:plantoil"},
  "input2": {"type": "pneumaticcraft:fluid", "amount": 25, "tag": "forge:ethanol"},
  "item_output": {"item": "pneumaticcraft:glycerol"},
  "pressure": 2.0,
  "time": 300
}
```

```json
{
  "type": "pneumaticcraft:amadron",
  "id": "pneumaticcraft:amadron/oil_to_emerald",
  "input": {"type": "FLUID", "amount": 5000, "id": "pneumaticcraft:oil"},
  "level": 0,
  "output": {"type": "ITEM", "amount": 1, "id": "minecraft:emerald"},
  "static": true
}
```

```json
{
  "type": "pneumaticcraft:fuel_quality",
  "air_per_bucket": 1500000,
  "burn_rate": 1.5,
  "fluid": {"type": "pneumaticcraft:fluid", "amount": 1000, "tag": "forge:gasoline"}
}
```

- PNC 的流体栈内部多一个 `type: "pneumaticcraft:fluid"` 判别字段；tag 用 `tag`，数量用 `amount`。
- `fluid_mixer` 用 **`input1`/`input2`**，不是 `input0`。
- `amadron` 是 `type: FLUID|ITEM` tagged union，`id` 是资源 ID，`amount` 对物品和流体都生效。
- `refinery`：`input` 单流体 + `results[]` 多流体 + `temperature`。
- `heat_frame_cooling`：`input` 流体 + `max_temp` → `result` 物品；是相变配方。
- `fuel_quality` 是燃料数据表（`air_per_bucket`/`burn_rate`），不是合成配方；`heat_properties` 是方块热属性表。

**对本项目解析器的影响**

- `fluid_input`/`fluid_output`/`input1`/`input2` 都未读；当前只能解析 `fluid_mixer` 的 `item_output`（如果有）或 `refinery` 的 `results`，输入全丢。
- `amadron` 的 `id` 在 `type:FLUID` 下是流体，但 `_ref_of` 先认 `id` → 物品；需要 tagged union 分支。
- `fuel_quality`/`heat_properties` 应在数据表排除列表中（`fuel_quality` 已有，`heat_properties` 没有）。

**能否归入当前任务**：**能，P0**（CTI 1.19.2 有 PNC）。

**来源**

- https://github.com/TeamPneumatic/pnc-repressurized/blob/1.20.1/src/generated/resources/data/pneumaticcraft/recipes/thermo_plant/lubricant_from_biodiesel.json
- https://github.com/TeamPneumatic/pnc-repressurized/blob/1.20.1/src/generated/resources/data/pneumaticcraft/recipes/fluid_mixer/biodiesel.json
- https://github.com/TeamPneumatic/pnc-repressurized/blob/1.20.1/src/generated/resources/data/pneumaticcraft/recipes/amadron/diesel_to_emerald.json
- https://github.com/TeamPneumatic/pnc-repressurized/blob/1.20.1/src/generated/resources/data/pneumaticcraft/recipes/pneumaticcraft_fuels/gasoline.json
- https://github.com/TeamPneumatic/pnc-repressurized/blob/1.20.1/src/generated/resources/data/pneumaticcraft/recipes/heat_frame_cooling/ice.json
- 实测：`pneumaticcraft-repressurized-1.19.2-4.3.15-52.jar!data/pneumaticcraft/recipes/*`。

---

### 2.7 Tinkers' Construct

**版本**：本地 1.19.2 = 3.8.5；官方 1.20.1；无 1.21 分支。

**实际 JSON（1.19.2/1.20.1，实测）**

```json
{
  "type": "tconstruct:casting_table",
  "cast": {"item": "minecraft:book"},
  "cast_consumed": true,
  "cooling_time": 89,
  "fluid": {"amount": 250, "tag": "tconstruct:seared_stone"},
  "result": "tconstruct:mighty_smelting"
}
```

```json
{
  "type": "tconstruct:alloy",
  "inputs": [
    {"amount": 90, "tag": "forge:molten_copper"},
    {"amount": 90, "tag": "forge:molten_zinc"}
  ],
  "result": {"amount": 180, "tag": "forge:molten_brass"},
  "temperature": 605
}
```

```json
{
  "type": "tconstruct:ore_melting",
  "byproducts": [{"amount": 300, "fluid": "tconstruct:molten_quartz"}],
  "ingredient": {"type": "forge:intersection", "children": [...]},
  "result": {"amount": 300, "fluid": "tconstruct:molten_diamond"},
  "temperature": 1450,
  "time": 355
}
```

```json
{
  "type": "tconstruct:melting_fuel",
  "duration": 100,
  "fluid": {"amount": 50, "fluid": "minecraft:lava"},
  "rate": 10,
  "temperature": 1000
}
```

```json
{
  "type": "tconstruct:material_fluid",
  "fluid": {"amount": 90, "tag": "forge:molten_aluminum"},
  "output": "tconstruct:aluminum",
  "temperature": 425
}
```

- 流体栈用 `fluid` + `amount`，tag 键是 `tag`。
- `casting_table`/`casting_basin` 的 `fluid` 是**输入**，`result` 是物品；`cast` 是模具，`cast_consumed` 决定是否消耗。
- `alloy` 的 `inputs[]` 是多个流体，`result` 是单个流体；`temperature` 是条件。
- `ore_melting` 有 `byproducts[]`（额外流体产物）与 `rate`。
- `material_fluid` 的 `output` 是**材料 ID**（`tconstruct:aluminum`），不是物品；`material_melting` 反过来 `input` 是材料 ID → 流体。这两类不是可合成配方，是材料定义。
- `table_filling` / `basin_filling` 只有 `fluid_amount`（数字），没有具体流体 ID；`melting_fuel` 是燃料数据表（1.20 增加 `rate`）；`damagable_melting` 的 `result.unit_size` 表示按耐久折算。

**对本项目解析器的影响**

- 现有 `kind.startswith("tconstruct:")` 时把根级 `fluid` 当输入，基本正确；`result`/`byproducts` 已读。
- 但 `material_fluid`/`material_melting` 会被当配方：`output` 字符串 → 伪物品 `tconstruct:aluminum`；`input` 字符串 → 伪物品。必须跳过或标为材料定义。
- `table_filling`/`basin_filling` 无流体 ID，解析出来只有容器，容易误导。
- `cast` 已被当输入，但 `cast_consumed=false` 时应标为“模具/不消耗”；否则 AI 会说“消耗模具”。

**能否归入当前任务**：**能，P0**（只做 casting/alloy/melting 的流体列与数据表排除；材料定义跳过）。

**来源**

- https://github.com/SlimeKnights/TinkersConstruct/blob/1.20.1/src/generated/resources/data/tconstruct/recipes/common/mighty_smelting.json
- https://github.com/SlimeKnights/TinkersConstruct/blob/1.20.1/src/generated/resources/data/tconstruct/recipes/smeltery/alloys/molten_brass.json
- https://github.com/SlimeKnights/TinkersConstruct/blob/1.20.1/src/generated/resources/data/tconstruct/recipes/smeltery/melting/fuel/lava.json
- 实测：`TConstruct-1.19.2-3.8.5.58.jar!data/tconstruct/recipes/{smeltery/casting,smeltery/alloys,smeltery/melting,tools/materials}/*`。

---

### 2.8 Modern Industrialization

**版本**：官方 `AztechMC/Modern-Industrialization`，1.20.1。1.21 分支存在，未验证。

**实际 JSON（1.20.1，官方生成/资源，实测）**

```json
{
  "type": "modern_industrialization:centrifuge",
  "eu": 32,
  "duration": 600,
  "fluid_inputs": {"fluid": "minecraft:lava", "amount": 1000},
  "item_outputs": [
    {"item": "modern_industrialization:sulfur_dust", "amount": 17},
    {"item": "modern_industrialization:aluminum_nugget", "amount": 3, "probability": 0.5}
  ]
}
```

```json
{
  "type": "modern_industrialization:chemical_reactor",
  "eu": 4, "duration": 400,
  "item_inputs": [{"tag": "c:quartz_dusts", "amount": 4}],
  "fluid_inputs": [
    {"fluid": "minecraft:water", "amount": 250},
    {"fluid": "modern_industrialization:sodium_hydroxide", "amount": 500}
  ],
  "item_outputs": {"item": "minecraft:amethyst_shard", "amount": 4}
}
```

- `item_inputs`/`fluid_inputs`/`item_outputs`/`fluid_outputs` 可以是**单个对象或数组**；解析器必须两种都接受。【源码 `readArray`】
- 物品数量键是 `amount`（也接受 `count`）；流体数量是 `amount`（JSON 单位 mB）。
- `probability` 0~1 可出现在输入和输出；`eu` 是每 tick，`duration` 是 tick，总能量 = `eu * duration`。
- `process_conditions` 是机器处理条件（生物群系/维度/相邻方块），不是配方加载条件。
- **流体输入只支持具体 `fluid`，不支持 tag**：`readFluidInput` 只读 `fluid`，找不到会抛异常。【源码】
- **内部单位换算**：`readFluidAmount` 把 JSON 的 mB 乘 **81** 存内部值；不要把这个内部值当 mB 写回。

**对本项目解析器的影响**

- 现有 `_extract_inputs`/`_extract_outputs` 都不读 `fluid_inputs`/`fluid_outputs`；MI 配方会几乎全部 unparsed。
- 若未来支持，`readArray` 的“对象或数组”与 `probability` 需要通用化，不能按单模组堆 if。
- 当前包未安装 MI，不建议现在写完整适配。

**能否归入当前任务**：**否，P2 后续 issue**。但可以顺手加入通用别名 `fluid_inputs`/`fluid_outputs`，风险低。

**来源**

- https://github.com/AztechMC/Modern-Industrialization/blob/1.20.1/src/main/java/aztech/modern_industrialization/machines/recipe/MachineRecipeType.java
- https://github.com/AztechMC/Modern-Industrialization/blob/1.20.1/src/main/java/aztech/modern_industrialization/machines/recipe/MachineRecipe.java
- https://github.com/AztechMC/Modern-Industrialization/blob/1.20.1/src/main/resources/data/modern_industrialization/recipes/vanilla_recipes/centrifuge/lava.json
- https://github.com/AztechMC/Modern-Industrialization/blob/1.20.1/src/generated/resources/data/modern_industrialization/recipes/alloy/mixer/bronze/dust.json

---

### 2.9 GregTech CEu（Legacy 与 Modern）

#### GregTech CEu Modern 1.20.1

**实际 JSON（第三方整合包真实样本，实测）**

```json
{
  "type": "gtceu:macerator",
  "duration": 200,
  "inputs": {
    "item": [{
      "content": {"type": "gtceu:sized", "count": 1, "ingredient": {"type": "forge:nbt", "item": "productivebees:spawn_egg_configurable_bee", "nbt": "{...}"}},
      "chance": 10000,
      "tierChanceBoost": 0
    }]
  },
  "outputs": {"item": [{...}]},
  "tickInputs": {"eu": [{"content": 4, "chance": 10000, "tierChanceBoost": 0}]},
  "tickOutputs": {},
  "conditions": [{"type": "forge:mod_loaded", "modid": "gtceu"}]
}
```

- 顶层是 capability map：`inputs` / `outputs` / `tickInputs` / `tickOutputs`，每个键是 `item` / `fluid` / `eu` 等 capability，值是 `Content[]`。
- `Content` 的正式 codec 字段：`content`、`chance`（默认 `maxChance`）、`maxChance`（默认 10000）。真实样本中还有 `tierChanceBoost`（旧版字段；不同 GT 版本字段集不同）。【源码 + 实测】
- `chance` 是**整数 / 10000**；`chance: 0` 在文档中表示“不消耗/非消耗输入”（notConsumable）。【文档】
- 物品 content 可以是 `gtceu:sized`（`count` + `ingredient`）、`gtceu:circuit`（`configuration` 1~32）等；`gtceu:circuit` 是程序电路，不消耗。【源码】
- 流体 content 形状：`{"amount":1000, "value":{"fluid":"minecraft:water"}}` 或 `{"amount":1000,"value":{"tag":"forge:water"}}`；可选 `"nbt": "<SNBT 字符串>"`；多 value 为数组。【源码 `FluidIngredient.toJson/fromJson`】
- 能量：`tickInputs.eu[].content` 是 EU/t；`duration` 是 tick；没有单独的 `tier` 字段，电压等级由 EUt 与机器决定（**推断**，基于 codec 无 tier 字段）。
- 条件：正式 codec 字段 `recipeConditions`，但真实旧样本使用 `conditions`；解析器应两者都认（**版本差异**）。
- 文档确认：chance 可写分数或 1/10000 整数；支持 `or` / `and` / `xor` / `first` chance logic；支持 ranged ingredients；`.circuit()`；`.notConsumable()`；`.perTick()`。

**对本项目解析器的影响**

- 现有通用抽取完全无法处理 `inputs`/`outputs` 是 capability map 的形状；GT 配方会 `parsed=0`。
- `chance` 10000 若走通用 `float(...)` 再 clamp，会变成 1.0，产物概率全错。
- GT 的 `content` 包一层、`value` 再包一层，`_ref_of` 需要支持 `value` 与 `content`。
- GT 的 `chance=0` 非消耗输入、circuit、chance logic 都不是当前 schema 能表达的；强行支持会把“程序电路”说成消耗材料。
- GT 生态在整合包中占比大，但当前 CTI/Farming 未安装 GT，不建议塞进本任务。

**能否归入当前任务**：**否，P2 后续 issue（高优先级 issue）**。如果只做“别把 GT 配方解析成错误物品”，可先把 GT 类型整体标记为 unsupported，而不是半解析。

**来源**

- https://github.com/GregTechCEu/GregTech-Modern/blob/1.20.1/src/main/java/com/gregtechceu/gtceu/api/recipe/GTRecipeSerializer.java
- https://github.com/GregTechCEu/GregTech-Modern/blob/1.20.1/src/main/java/com/gregtechceu/gtceu/api/recipe/content/Content.java
- https://github.com/GregTechCEu/GregTech-Modern/blob/1.20.1/src/main/java/com/gregtechceu/gtceu/api/recipe/ingredient/FluidIngredient.java
- https://github.com/GregTechCEu/GregTech-Modern/blob/1.20.1/src/main/java/com/gregtechceu/gtceu/api/recipe/ingredient/SizedIngredient.java
- https://github.com/GregTechCEu/GregTech-Modern/blob/1.20.1/src/main/java/com/gregtechceu/gtceu/api/recipe/ingredient/IntCircuitIngredient.java
- https://github.com/GregTechCEu/GregTech-Modern/blob/1.20.1/docs/content/Modpacks/Recipes/Adding-and-Removing-Recipes.md
- 实测（第三方包）：https://github.com/AllTheMods/ATM-9/blob/main/kubejs/data/gcteu/recipes/macerator/graphite_bee.json

#### GregTech CEu Legacy 1.12

- 官方 `GregTechCEu/GregTech` 2.8.x 的配方由 `src/main/java/gregtech/loaders/recipe/*.java` 代码构建（`AssemblyLineLoader`、`MachineRecipeLoader` 等），**不是 datapack JSON 配方系统**。【源码树】
- 因此本项目静态扫描不需要适配 GTCE 1.12 的“配方 JSON”；如果整合包用 CraftTweaker/脚本改配方，也属于运行时，不在本任务范围。

---

### 2.10 Tech Reborn

**版本**：官方 1.20.1（1.19 分支也存在）。

**实际 JSON（1.20.1，官方资源，实测）**

```json
{
  "type": "techreborn:chemical_reactor",
  "power": 30, "time": 1200,
  "ingredients": [
    {"fluid": "techreborn:sulfur", "holder": "techreborn:cell"},
    {"fluid": "minecraft:water", "holder": "techreborn:cell"}
  ],
  "results": [
    {"item": "techreborn:cell", "count": 2, "nbt": {"fluid": "techreborn:sulfuric_acid"}}
  ]
}
```

```json
{
  "type": "techreborn:distillation_tower",
  "power": 20, "time": 400,
  "ingredients": [
    {"item": "techreborn:cell", "count": 16, "nbt": "empty"},
    {"fluid": "techreborn:oil", "holder": "techreborn:cell", "count": 16}
  ],
  "results": [
    {"item": "techreborn:cell", "count": 16, "nbt": {"fluid": "techreborn:diesel"}},
    {"item": "techreborn:cell", "count": 15, "nbt": {"fluid": "techreborn:sulfuric_acid"}}
  ]
}
```

```json
{
  "type": "techreborn:fluid_replicator",
  "power": 40, "time": 200,
  "tank": {"fluid": "techreborn:beryllium", "amount": 1000},
  "ingredients": [{"item": "techreborn:uu_matter", "count": 10}],
  "results": []
}
```

```json
{
  "type": "techreborn:industrial_grinder",
  "power": 64, "time": 100,
  "tank": {"fluid": "minecraft:water", "amount": 1000},
  "ingredients": [{"item": "minecraft:end_stone_bricks"}],
  "results": [{"item": "techreborn:endstone_dust", "count": 4}]
}
```

- 两种流体表达：
  1. **`tank`**：`{"fluid": "...", "amount": 1000}`；`amount` 也可以是 `{"droplets": N}`。`tank` 是输入还是输出**取决于机器类型**（`fluid_replicator` 是输出，`industrial_grinder` 是输入，`distillation_tower` 根本不用 tank）。
  2. **流体装在物品里**：`ingredients[]` 的 `{"fluid": "...", "holder": "techreborn:cell", "count": N}`，以及 `results[]` 的 cell + `nbt.fluid`。这里“流体”不是独立槽位，而是 cell 的内容物；同时 `nbt` 可为对象或字符串 `"empty"`。
- `power` 是每 tick 能耗，`time` 是 tick。

**对本项目解析器的影响**

- `tank` 完全未读；且角色不能统一（同键可能是输入或输出）。
- cell 的 `holder` 若被当独立流体输入，会漏掉“需要 cell”物品；若当物品，会漏掉流体内容。建议要么按“流体+容器”双槽，要么标注“流体在容器中”。
- `nbt` 的混合形态（对象/`"empty"`）会让现有 `_ref_of` 的 nbt 正则路径不稳定。

**能否归入当前任务**：**否，P2 后续 issue**（当前包未安装）。

**来源**

- https://github.com/TechReborn/TechReborn/blob/1.20.1/RebornCore/src/main/java/reborncore/common/crafting/serde/RebornFluidRecipeSerde.java
- https://github.com/TechReborn/TechReborn/blob/1.20.1/src/main/resources/data/techreborn/recipes/chemical_reactor/sulfuric_acid.json
- https://github.com/TechReborn/TechReborn/blob/1.20.1/src/main/resources/data/techreborn/recipes/distillation_tower/diesel.json
- https://github.com/TechReborn/TechReborn/blob/1.20.1/src/main/resources/data/techreborn/recipes/fluid_replicator/beryllium.json
- https://github.com/TechReborn/TechReborn/blob/1.20.1/src/main/resources/data/techreborn/recipes/industrial_grinder/end_stone_bricks_with_water.json

---

### 2.11 Ender IO

**版本**：1.20.1（官方），1.21.1 已移植。

**实际 JSON（1.20.1/1.21.1，官方生成资源，实测）**

```json
{
  "type": "enderio:tank",
  "fluid": {"amount": 1000, "fluid": "minecraft:water"},
  "input": {"item": "minecraft:black_concrete_powder"},
  "is_emptying": false,
  "output": {"item": "minecraft:black_concrete"}
}
```

```json
{
  "type": "enderio:tank",
  "fluid": {"amount": 250, "fluid": "enderio:xp_juice"},
  "input": {"item": "minecraft:experience_bottle"},
  "is_emptying": true,
  "output": {"item": "minecraft:glass_bottle"}
}
```

- 同一个 `enderio:tank` 类型，`is_emptying` 决定流体是**输入**还是**输出**：
  - `false`：容器物品 + 罐内流体 → 新物品（流体被消耗）；
  - `true`：容器物品 → 新物品 + 罐内流体（流体被产出）。
- 1.21 把 `is_emptying` 改为 `mode: "fill" | "empty"`，物品输出改 `id`+`count`，流体栈仍用 `fluid`+`amount`。

**特殊语义**

- `sag_milling` 的 `outputs[]` 是 `{item, chance, optional}`，`chance` 0~1，多次独立 roll；`optional` 表示是否受研磨球加成。
- 1.20 的 `sag_milling` 还有 `energy`。

**对本项目解析器的影响**

- 现有根级 `fluid` 规则会把 `enderio:tank` 的流体一律当输入；`is_emptying:true` 的配方方向会反。
- 若未来支持，必须按类型 + `is_emptying`/`mode` 决定角色。

**能否归入当前任务**：**否，P2 后续 issue**。

**来源**

- https://github.com/Team-EnderIO/EnderIO/blob/1.20.1/src/machines/java/com/enderio/machines/common/recipe/TankRecipe.java
- https://github.com/Team-EnderIO/EnderIO/blob/1.20.1/src/generated/resources/data/enderio/recipes/tank_fill/black_concrete.json
- https://github.com/Team-EnderIO/EnderIO/blob/1.20.1/src/generated/resources/data/enderio/recipes/tank_empty/glass_bottle.json
- https://github.com/Team-EnderIO/EnderIO/blob/1.21.1/enderio/src/generated/resources/data/enderio/recipe/tank_fill/black_concrete.json
- https://github.com/Team-EnderIO/EnderIO/blob/1.20.1/src/machines/java/com/enderio/machines/common/recipe/SagMillingRecipe.java

---

### 2.12 Actually Additions

**版本**：1.20.1（官方分支 1.20.1/1.20.4/1.21）。

**实际 JSON（1.20.1，官方生成资源，实测）**

```json
{
  "type": "actuallyadditions:fermenting",
  "ingredient": {"amount": 80, "fluid": "actuallyadditions:canola_oil"},
  "result": {"amount": 80, "fluid": "actuallyadditions:refined_canola_oil"},
  "time": 100
}
```

```json
{
  "type": "actuallyadditions:pressing",
  "ingredient": {"item": "actuallyadditions:canola"},
  "result": {"amount": 80, "fluid": "actuallyadditions:canola_oil"}
}
```

```json
{
  "type": "actuallyadditions:liquid_fuel",
  "ingredient": {"amount": 50, "fluid": "actuallyadditions:refined_canola_oil"},
  "result": {"burn_time": 120, "total_energy": 9600}
}
```

```json
{
  "type": "actuallyadditions:crushing",
  "ingredient": {"item": "minecraft:bone"},
  "result": [
    {"chance": 1.0, "count": 6, "item": "minecraft:bone_meal"},
    {"chance": 0.0, "count": 0, "item": "minecraft:air"}
  ]
}
```

- 流体配方形状很干净：`ingredient` 流体 + `result` 流体，或 `ingredient` 物品 + `result` 流体。
- `liquid_fuel` 是燃料数据表（`burn_time`/`total_energy`），不是合成配方。
- `crushing` 固定两个结果槽，第二槽可能是 `minecraft:air`（`chance:0,count:0`）占位；必须跳过空气。
- 1.21 分支存在，但未逐项验证 shape。

**能否归入当前任务**：**否，P2 后续 issue**（当前包未安装）。

**来源**

- https://github.com/Ellpeck/ActuallyAdditions/blob/1.20.1/src/generated/resources/data/actuallyadditions/recipes/fermenting/refined_canola.json
- https://github.com/Ellpeck/ActuallyAdditions/blob/1.20.1/src/generated/resources/data/actuallyadditions/recipes/pressing/canola.json
- https://github.com/Ellpeck/ActuallyAdditions/blob/1.20.1/src/generated/resources/data/actuallyadditions/recipes/liquid_fuel/refined_canola_oil.json
- https://github.com/Ellpeck/ActuallyAdditions/blob/1.20.1/src/generated/resources/data/actuallyadditions/recipes/crushing/bone_crusher.json
- https://github.com/Ellpeck/ActuallyAdditions/blob/1.20.1/src/main/java/de/ellpeck/actuallyadditions/mod/crafting/LiquidFuelRecipe.java

---

### 2.13 Ad Astra

**版本**：本地 CTI 1.19.2 = ad_astra 1.12.7；官方 1.20.1；1.21.1。

**1.19.2 实际 JSON（官方 1.19.2 资源 + 本地实测）**

```json
{
  "type": "ad_astra:fuel_conversion",
  "input": "#ad_astra_platform:oil",
  "output": "ad_astra:fuel",
  "conversion_ratio": 1.0
}
```

```json
{
  "type": "ad_astra:oxygen_conversion",
  "input": "minecraft:water",
  "output": "ad_astra:oxygen",
  "conversion_ratio": 0.05
}
```

```json
{
  "type": "ad_astra:cryo_fuel_conversion",
  "input": {"item": "ad_astra:ice_shard"},
  "output": "ad_astra:cryo_fuel",
  "conversion_ratio": 0.025
}
```

- `input` 可以是 `"#tag"`（带 `#`）或具体流体 ID 字符串，也可以是 `{"item":...}`。
- `output` 是**字符串流体 ID**，不是对象。
- `conversion_ratio` 是换算比例，不是固定 mB；AI 说“1 桶油 → 1 桶燃料”只在 ratio=1 时成立。

**1.20.1 实际 JSON（官方生成资源，实测）**

```json
{
  "type": "ad_astra:refining",
  "cookingtime": 1, "energy": 30,
  "input": {"ingredient": {"tag": "ad_astra:oil"}, "millibuckets": 5},
  "result": {"fluid": "ad_astra:fuel", "millibuckets": 5}
}
```

```json
{
  "type": "ad_astra:cryo_freezing",
  "cookingtime": 120, "energy": 40,
  "ingredient": {"item": "minecraft:ice"},
  "result": {"fluid": "ad_astra:cryo_fuel", "millibuckets": 1}
}
```

- **数量键是 `millibuckets`**（不是 `amount`）！这是最容易漏的别名之一。
- 1.19 的 `fuel_conversion`/`oxygen_conversion` 在 1.20 被 `refining`/`cryo_freezing` 取代。

**1.21.1 实际 JSON（官方生成资源，实测）**

```json
{
  "type": "ad_astra:refining",
  "cookingtime": 1, "energy": 30,
  "input": {
    "type": "common_storage_lib_resources:base",
    "amount": 5,
    "values": {"tag": "ad_astra:oil"}
  },
  "result": {"amount": 5, "id": "ad_astra:fuel"}
}
```

- 1.21 输入用 `common_storage_lib_resources:base` 包装（`values.tag`），数量改 `amount`；输出用 `id`。

**对本项目解析器的影响**

- 1.19 的 `input` 字符串 `#tag` 会被 `_ref_of` 当物品 tag；`output` 字符串会被当物品 ID，**流体全错**。
- 1.20 的 `millibuckets` 未读 → 数量 0；`input.ingredient.tag` 需要按流体上下文识别。
- 1.21 的 `values.tag`、`id` 也未读。

**能否归入当前任务**：**部分能，P1**。CTI 1.19.2 装了 Ad Astra，但现有审计的流体重点不包含它；如果本任务要“当前包流体查询正确”，至少应做到“不要把 conversion 表解析成物品配方”，完整 conversion 语义可记后续。

**来源**

- https://github.com/terrarium-earth/Ad-Astra/blob/1.19.2/common/src/main/resources/data/ad_astra/recipes/conversion/fuel_from_oil.json
- https://github.com/terrarium-earth/Ad-Astra/blob/1.19.2/common/src/main/resources/data/ad_astra/recipes/conversion/oxygen_from_water.json
- https://github.com/terrarium-earth/Ad-Astra/blob/1.20.1/common/src/main/generated/resources/data/ad_astra/recipes/refining/fuel_from_refining_oil.json
- https://github.com/terrarium-earth/Ad-Astra/blob/1.20.1/common/src/main/generated/resources/data/ad_astra/recipes/cryo_freezing/cryo_fuel_from_cryo_freezing_ice.json
- https://github.com/terrarium-earth/Ad-Astra/blob/1.21.1/src/main/generated/resources/data/ad_astra/recipe/refining/fuel_from_refining_oil.json

---

### 2.14 AE2 / Powah / Cyclic / Create Addition（短条目）

#### AE2

- 1.19.2 与 1.21（1.20.x 未单独验证）唯一有流体意义的类型是 `ae2:entropy`：

```json
{
  "type": "ae2:entropy",
  "input": {"fluid": {"id": "minecraft:flowing_water"}},
  "mode": "cool",
  "output": {"drops": [{"item": "minecraft:snowball"}]}
}
```

- 流体输入**没有 amount**，只有 `id`；`mode` 是 `cool`/`heat`；输出可以是 `drops[]` 或 `block`。
- 这是“相变/转化”配方，不是按 mB 消耗的机器配方。AI 不应编造“1000mB 水 → 雪球”。
- AE2 其它机器配方（雕刻、充能、合成）是物品/能量，不涉及流体。
- **能否归入当前任务**：**P1 小补**：识别 `ae2:entropy` 为“数量未知的流体转化”，或在查询时明确“AE2 不提供 mB 数量”。不要把它当普通 mB 配方。
- 来源：https://github.com/AppliedEnergistics/Applied-Energistics-2/blob/main/src/generated/resources/data/ae2/recipe/entropy/cool/flowing_water_snowball.json

#### Powah

- 本地 1.19.2 `Powah-4.0.11.jar` 全量配方扫描中，未发现任何带流体字段的配方类型；其机器（energizing、reactor）是物品/能量体系。
- **【未验证】** 未逐行读 Powah 源码；结论仅来自本地 JAR 扫描。
- **能否归入当前任务**：**无需处理**。

#### Cyclic

- `cyclic:melter`：`result.fluid` + **`count`**（不是 `amount`）；`cyclic:solidifier`：`mix.fluid` + `count`。现有 `_count_of` 只认 `amount`，Cyclic 流体会记 0。
- `cyclic:generator_fluid` 是燃料表（流体 + RF/tick），不是合成配方。
- **能否归入当前任务**：**P1**（CTI 有 Cyclic，42 条 melter）。至少补 `count` 作为流体数量别名 + 跳过 generator 表。

#### Create Addition

- `createaddition:liquid_burning` 已是数据表（现有代码已跳过），字段 `burnTime`/`superheatedBurnTime` + `fluidTag`；不要当配方。
- `create:mixing`/`filling`/`compacting` 沿用 Create 形状。
- **无需新增**（现有跳过已正确）。

---

### 2.15 Create 生态 addon（Farming 的 createdieselgenerators，补充观察）

- `createdieselgenerators:distillation` 直接复用 Create 的 `ingredients`/`results` + `heatRequirement`/`processingTime`，可多流体输出：

```json
{
  "type": "createdieselgenerators:distillation",
  "ingredients": [{"fluidTag": "forge:crude_oil", "amount": 100}],
  "heatRequirement": "heated",
  "processingTime": 60,
  "results": [
    {"fluid": "createdieselgenerators:diesel", "amount": 50},
    {"fluid": "createdieselgenerators:gasoline", "amount": 50}
  ]
}
```

- 这说明 **Create 的 `fluidTag` 别名会直接影响大量 addon**；修 Create 的通用别名收益很高。
- 来源：`[机械动力：柴油动力] createdieselgenerators-1.20.1-1.3.12.jar!data/createdieselgenerators/recipes/distillation/crude_oil.json`（本地实测）。

---

## 3. 横向语义清单：哪些会让 AI 指导错误

### 3.1 `chance` 的 5 种语义（必须按类型区分）

| 模组/类型 | 字段 | 语义 | 证据 |
|---|---|---|---|
| Create `crushing`/`milling`/`splashing` | `chance` 0~1 | 每个 count 的概率 | `ProcessingOutput.rollOutput()` |
| Create `sequenced_assembly` | `chance` 任意正数 | 权重，概率 = chance/Σchance | `SequencedAssemblyRecipe.rollResult()` |
| Thermal 机器 | `chance` 可 >1 | `<=1` 概率；`>1` 保底 `(int)chance` + 小数 roll | `MachineBlockEntity.resolveOutputs()` |
| GTCEu Modern | `chance` 整数/`maxChance`（默认 10000） | 概率；0 = 非消耗；有 OR/AND/XOR/FIRST 逻辑 | `Content`/`ChanceLogic` |
| IE Petroleum `secondary_result` | `chance` 字符串 | 概率 | 实测 JSON |
| Ender IO `sag_milling` | `chance` 0~1 | 每个输出独立概率 | `SagMillingRecipe` |
| Actually Additions `crushing` | `chance` 0~1 + `count` | 固定两槽，含 air 占位 | 实测 JSON |
| Modern Industrialization | `probability` 0~1 | 输入/输出概率 | `MachineRecipeType` |

**结论**：现有 `_process_recipe` 的全局 `if out["chance"] > 1: out["chance"] = 1.0` 只能作为“未知模组的保守兜底”，不能用于 Thermal（会把 6 个变 1 个）、GT（10000→1）、Create 权重（已单独归一，侥幸正确）。建议把 chance 语义做成按类型的策略，或在 schema 中保留 `chance_kind` / `chance_max`。

### 3.2 燃料数据表（不是可合成配方）

| 类型 | 关键字段 | 说明 |
|---|---|---|
| `immersiveengineering:generator_fuel` | `fluidTag`, `burnTime` | 发电机燃料热值 |
| `pneumaticcraft:fuel_quality` | `fluid`, `air_per_bucket`, `burn_rate` | 气动燃料质量 |
| `tconstruct:melting_fuel` | `fluid`, `temperature`, `duration`, `rate` | 熔炼炉燃料 |
| `createaddition:liquid_burning` | `fluidTag`, `burnTime`, `superheatedBurnTime` | 液体燃烧 |
| `actuallyadditions:liquid_fuel` | `ingredient` 流体, `burn_time`, `total_energy` | 液体燃料 |
| `thermal:compression_fuel` / `magmatic_fuel` / `numismatic_fuel` / ... | `ingredient`, `energy` | 各 dynamo 燃料 |
| `cyclic:generator_fluid` | 流体 + RF/tick | 流体发电机燃料 |

这些表如果进配方库，AI 会说“用 X 机器可以做出燃料”，但实际只是“烧它发电/产热”。现有 `_DATA_TABLE_TYPES` 只覆盖了其中 4 个，建议补齐。

### 3.3 非配方数据表 / 材料定义 / 世界生成

- `pneumaticcraft:heat_properties`：方块热属性，不是配方。
- `thermal:insolator_catalyst` / `pulverizer_catalyst` / `smelter_catalyst`：催化剂修正表。
- `tconstruct:material_fluid` / `material_melting` / `material`：材料定义，`output`/`input` 是材料 ID，不是物品。
- `tconstruct:table_filling` / `basin_filling`：只有 `fluid_amount`，没有具体流体 ID。
- `industrialforegoing:laser_drill_ore` / `laser_drill_fluid`：世界生成加权池（`weight`、depth、biome/dimension filter）。
- `immersivepetroleum:reservoirs`：油田世界生成。
- `ad_astra` 的 `fuel_conversion`/`oxygen_conversion` **不是**燃料热值表，而是机器转化配方（有 input/output/ratio），不要和上面的燃料表混为一谈。

### 3.4 隐式输入 / 非消耗输入 / 催化剂

- **Thermal Insolator 隐式水**：JSON 只有 `water_mod`，代码自动加水。AI 只看 JSON 会漏。
- **IE `catalyst`**：精炼厂催化剂槽，不是普通消耗材料；`catalyst` 可能带 tag。
- **TCon `cast` + `cast_consumed`**：模具可能不消耗；AI 说“消耗模具”会错。
- **GT `gtceu:circuit` / `chance:0`**：程序电路/非消耗输入；不能当消耗材料。
- **MI `probability` 输入**：输入也有概率，不是必耗。

### 3.5 双向/多方向

- **Mek `rotary`**：一份 JSON 两个方向；必须拆成“流体→气体”“气体→流体”。
- **Ender IO `tank`**：`is_emptying`（1.21 `mode`）翻转流体角色。
- **Create `filling`/`emptying`**：两个类型，方向相反；不能把 `results` 里的流体统一当输出、`ingredients` 里的流体统一当输入——它们各自是正确的，但根级 `fluid` 规则不能套。
- **Ad Astra `fuel_conversion`/`oxygen_conversion`**：比例转化，输出量随输入量变化，不是固定配方。

### 3.6 数量单位/键

| 键 | 出现位置 | 含义 |
|---|---|---|
| `amount` | 绝大多数 | mB（Forge/NeoForge 标准） |
| `millibuckets` | Ad Astra 1.20 | mB |
| `count` | Cyclic 流体、Thermal 流体 | 流体 mB（但物品上下文是数量） |
| `droplets` | Tech Reborn `tank.amount` | TR 内部单位 |
| ×81 | Modern Industrialization 内部 | JSON mB → 内部单位；不要写回 |
| `unit_size` | TCon `damagable_melting` | 按耐久折算的单位 |
| SNBT `Amount` | IF 1.19/1.20 | mB |

### 3.7 tag 写法

| 写法 | 出现位置 |
|---|---|
| `fluidTag: "forge:milk"` | Create 1.19/1.20、IE `generator_fuel` 根级 |
| `fluid_tag: "forge:crude_oil"` | Thermal |
| `tag: "forge:water"`（在流体栈内） | IE、PNC、TCon、GT `value.tag` |
| `"#ad_astra_platform:oil"` | Ad Astra 1.19 |
| `type: "neoforge:tag", tag: "c:honey"` | Create 1.21 |
| `fluid: "#tag"` | NeoForge 1.21 扁平 ingredient |
| `value: {"tag": ...}` | GTCEu Modern |

**不能只用一个 `TAG_RE`/`_ref_of` 规则**；必须知道“当前上下文是流体还是物品”。

### 3.8 空/占位

- IF 1.19/1.20：`{Amount:0,FluidName:"minecraft:empty"}`；1.21：`{"amount":0,"id":"minecraft:empty"}`（**推断**，按 1.21 输出格式）。
- AA `crushing`：`{"item":"minecraft:air","count":0,"chance":0.0}`。
- Create：`nbt:{}` 不是空流体，只是空 NBT。
- AE2：没有 amount，不等于 0mB；是“数量未指定”。

### 3.9 NBT / SNBT / components

- IF 1.19/1.20：SNBT 字符串 `{Amount:...,FluidName:"..."}`。
- GT：流体 `"nbt": "<SNBT 字符串>"`；物品 `{"type":"forge:nbt","nbt":"..."}`。
- TR：`nbt` 对象或字符串 `"empty"`。
- Create：`nbt: {}`（对象）。
- 1.21 NeoForge：`components: {...}` 取代 `nbt`；不能把 `nbt` 正则硬编码到所有版本。

### 3.10 嵌套/包装

- `forge:conditional`（1.19/1.20）与 `neoforge:conditions`（1.21）——现有 `_leaves` 只处理前者。
- GT `Content` → `content` → `gtceu:sized` → `ingredient` 多层。
- MI `fluid_inputs` 单对象或数组。
- TCon `ingredient` 可能是 `forge:intersection`（children）。
- PNC `fluid_input` 内还有 `type: pneumaticcraft:fluid`。

### 3.11 条件/等级/能量

- GT：`duration` + `tickInputs.eu`（EUt），无显式 `tier`；`recipesConditions`/`conditions`。
- MI：`eu` 每 tick + `duration`；`process_conditions` 是机器条件。
- Mek：`energyRequired` + `duration`；1.21 `per_tick_usage`。
- IE/Thermal：`energy`；单位不统一，不要自行换算。
- PNC：`temperature`/`pressure` 是配方条件，不是能量。
- TCon：`temperature`/`time`。
- Thermal：`experience`；`water_mod`/`energy_mod` 是隐式修正。

### 3.12 其它可能让 AI 说错的“特殊配方”

- **Create `sequenced_assembly`**：不是一步合成；AI 应描述为“多步序列 + 中间物”，不能只说“用 X 压 Y”。
- **Create `mechanical_crafting`**：大网格，不是普通 3×3；现有 pattern/key 通用逻辑已覆盖。
- **IF `laser_drill`**：世界生成加权池，不是“合成”。
- **TCon `material_fluid`**：材料定义，不是“用流体做铝”。
- **AE2 `entropy`**：相变，不是按 mB 的机器配方。
- **Ad Astra `conversion_ratio`**：比例换算，不是固定产出。
- **TR cell**：流体在容器里，不是独立流体槽。
- **EIO `tank`**：同一配方可能“装”或“倒”，方向由布尔值决定。

---

## 4. 对本项目通用解析器的具体影响（对照现有代码）

以下行号基于当前工作区 `kb/recipes.py`（2026-11-25 读取）。

### 4.1 输入侧

| 现有代码 | 缺口 | 影响的模组/类型 | 建议 |
|---|---|---|---|
| `_ref_of()` 只认 `fluid` / `tag`+`amount` | 不认 `fluidTag`、`fluid_tag`、`value` | Create、Thermal、GT | 增加 `fluidTag`/`fluid_tag`；`value` 递归；`id` 需上下文 |
| `_extract_inputs()` 键列表 `inputItem/cast/itemInput/base_ingredient/...` | 缺 `fluidInput`、`fluid_input`、`input0`、`input1`、`input2`、`input1/input2`、`inputfluid`、`slurryInput`、`gasInput` | Mek、PNC、IE、IEp | 增加显式别名；`input1/input2` 按槽位 |
| `_extract_inputs()` 只读 `inputFluid` | 缺 `inputfluid`（IEp） | IEp coker | 增加 |
| `_extract_inputs()` 的 `catalyst` 未处理 | IE refinery/IF laser drill | 增加 `catalyst` role（不消耗） |
| `_extract_inputs()` 的 `tank` 未处理 | TR | 增加 `tank`，但角色按类型 |
| `_extract_inputs()` 对 `fluid` 根级有特殊规则 | EIO tank / IE fermenter/squeezer 特例 | 增加 `is_emptying`/`mode` 与类型白名单 |
| `_extract_inputs()` 不读 `fluid_inputs`（MI）/`inputs` map（GT） | MI/GT | 未来 issue；不要半解析 |
| `_leaves()` 只处理 `forge:conditional` | 1.21 `neoforge:conditions` | 未来 issue；否则会把未装模组配方入库 |
| `TAG_RE` 匹配 fluids，但 `scan()` 只处理 items/item | 流体 tag 从未展开 | 所有 `#fluid` 配方 | 新增 `fluid_tag` 表与展开函数 |
| `_count_of()` 流体只认 `amount` | `count`/`millibuckets`/`droplets`/SNBT `Amount` | Thermal/Cyclic/Ad Astra/TR/IF | 按上下文增加别名 |

### 4.2 输出侧

| 现有代码 | 缺口 | 影响 | 建议 |
|---|---|---|---|
| `_extract_outputs()` 键列表无 `outputFluid` | IF 输出流体完全丢失 | IF | 增加 `outputFluid`（SNBT/对象） |
| 无 `resultfluid` | IEp coker | 增加 |
| 无 `secondary_result` | IEp hydrotreater | 增加（含字符串 chance） |
| 无 `fluid_output` / `fluidOutput` / `fluid_outputs` | PNC/Mek/MI | 增加（按上下文） |
| 无 `leftGasOutput`/`rightGasOutput` | Mek separating | P1 化学品；至少不要丢 |
| 根级 `fluid` 输出规则只对 `_FLUID_OUTPUT_TYPES` | IE squeezer/fermenter、EIO tank、Create emptying | 增加白名单/方向规则 |
| `_out_of()` 对 `{"id":...}` 一律当物品 | 1.21 流体结果、IF 1.21 `outputFluid`、Ad Astra 1.21 | 传入 `fluid_context` 或按父键判断 |
| `_out_of()` 对字符串一律当物品 | Ad Astra 1.19 `output` 流体字符串、AE2 | 按类型/上下文判断；AE2 可特殊处理 |
| `chance` 全局 clamp >1 | Thermal/GT | 改为按类型策略 |

### 4.3 查询侧（`kb/recipe_query.py`）

- `_howto()` / `_uses()` 只匹配 `kind='item'` 与物品 tag；`fluid` / `fluid_tag` 入库后仍查不到（现有审计已指出）。
- 需要新增：
  - 输出侧 `kind='fluid'` 或 `fluid_tag` 直接匹配；
  - 输入侧同理；
  - `fluid_tag` 展开表（类似 `item_tag`），把 `#forge:milk` 反查到具体流体；
  - 文本格式化已有 `_count_text` 的“数量未知 / mB”分支，可复用。
- `store.py` 已有 `recipe_input.kind`/`recipe_output.kind` 字段，存 `fluid`/`fluid_tag` 不需要改表结构；只缺 `fluid_tag` 展开表。

### 4.4 数据表跳过列表（`_DATA_TABLE_TYPES`）

建议新增（按优先级）：

```text
immersiveengineering:generator_fuel
actuallyadditions:liquid_fuel
thermal:compression_fuel
thermal:magmatic_fuel
thermal:lapidary_fuel
thermal:numismatic_fuel
thermal:stirling_fuel
thermal:gourmand_fuel
thermal:disenchantment_fuel
thermal:insolator_catalyst
thermal:pulverizer_catalyst
thermal:smelter_catalyst
pneumaticcraft:heat_properties
industrialforegoing:laser_drill_ore
industrialforegoing:laser_drill_fluid
tconstruct:material_fluid
tconstruct:material_melting
tconstruct:table_filling
tconstruct:basin_filling
cyclic:generator_fluid
```

注意：`ad_astra:fuel_conversion` / `oxygen_conversion` / `cryo_fuel_conversion` **不应**放进“燃料表”跳过；它们是转化配方（有输入/输出/ratio），但需要特殊数量语义。

### 4.5 建议的“通用别名”最小集合（不绑定模组）

输入：
```text
fluidTag, fluid_tag, fluidInput, fluid_input, fluid_output(输出),
inputFluid, inputfluid, input0, input1, input2, input1/input2,
outputFluid, resultfluid, secondary_result,
fluid_inputs, fluid_outputs, tank
```

输出：
```text
fluid, fluidTag, fluid_tag, fluidInput/Output,
outputFluid, resultfluid, secondary_result,
results[], result, outputs[], output,
byproducts[]
```

但**别名只是第一步**；角色（输入/输出/双向）、单位（amount/count/millibuckets/droplets）、chance 语义必须一起处理，否则会把“输出”当“输入”。

---

## 5. 优先级建议（务实）

### 5.1 当前任务必须补（P0，按当前包真实价值排序）

1. **通用流体键/别名**（Create/Thermal/IE/IEp/PNC/IF/TCon 都受益）
   - `_ref_of` 增加 `fluidTag`、`fluid_tag`、`value`；`_count_of` 增加 `count`/`millibuckets`（按上下文）。
   - `_extract_inputs` 增加 `fluidInput`、`fluid_input`、IE 的 `input0`/`input1`、PNC 的 `input1`/`input2`、IEp 的 `inputfluid`。
   - `_extract_outputs` 增加 `outputFluid`、`resultfluid`、`secondary_result`、`fluid_output`/`fluidOutput`/`fluid_outputs`。
2. **Create `fluidTag` + `emptying` 方向**
   - 这是当前两个包最容易漏的流体材料；`emptying` 的流体在 `results`，不要当输入。
3. **Mekanism `fluidInput`/`fluidOutput` + rotary 方向拆分**
   - 至少让 `rotary` 产生两条方向记录；`reaction` 的流体/气体字段按“已知能力”处理，未支持化学品时明确标注“配方含气体/泥浆，未完整解析”。
4. **Thermal `fluid_tag` + `chance` 语义 + 隐式水提示**
   - 不要全局 clamp >1；Insolator 查询结果提示“需要水（JSON 未显式写出）”。
5. **PNC `fluid_input`/`fluid_output`/`input1`/`input2` + `amadron` tagged union**
6. **IF `outputFluid` SNBT + `laser_drill` 跳过**
7. **TCon `result`/`byproducts`（已基本支持）+ `material_*`/`table_filling` 跳过 + `cast_consumed` 标注**
8. **流体 tag 收集/展开 + 查询**
   - `scan()` 处理 `tags/fluids`，新增 `fluid_tag` 表；`_howto`/`_uses` 支持 `fluid`/`fluid_tag`。
9. **数据表排除列表补齐**（§4.4）

**验收样本（来自真实包）**：
- Create `mixing/tea.json`（`fluid` + `fluidTag` + 物品/流体混合输出）。
- Create `emptying/builders_tea.json`（流体在 `results`）。
- Mek `rotary/brine.json`（两个方向）。
- Thermal `refinery/refinery_crude_oil.json`（`fluid_tag` + 多流体 + item chance 0.10）与 `insolator`（chance 6.0 + 隐式水）。
- IE `refinery/biodiesel.json`（`input0`/`input1`/`catalyst`）与 `bottling/copper_aging.json`（根级 fluid 输入）。
- IEp `hydrotreater/ethylene_plastic.json`（`secondary_result.chance` 字符串）。
- IF `dissolution_chamber/pink_slime_ball.json`（`outputFluid` SNBT）。
- PNC `fluid_mixer/biodiesel.json`（`input1`/`input2`）与 `amadron/oil_to_emerald.json`（FLUID union）。
- TCon `casting_table` + `ore_melting` byproducts。
- Cyclic `melter`（`count` 作为流体量）。

### 5.2 应记后续 issue（P1/P2）

**P1（低成本、当前包有或强相关）**
- Ad Astra 1.19 `fuel_conversion`/`oxygen_conversion`/`cryo_fuel_conversion`：至少不要解析成物品；完整支持“ratio 换算”需要新字段。
- AE2 `ae2:entropy`：识别为“数量未知的流体转化”，避免编造 mB。
- Cyclic `melter`/`solidifier` 的 `count` 流体量。
- 1.21 NeoForge 兼容：`recipe/` 目录（已兼容）、`id` 流体输出、`neoforge:conditions`、`components`。
- 流体 tag 查询的 UI 文案（“#tag（流体标签）”已有基础）。

**P2（当前包未安装，但热门）**
- Modern Industrialization：对象/数组多态、`probability`、`eu/duration`、`process_conditions`、×81。
- GTCEu Modern：capability map、`Content` 包装、chance/10000、chance logic、`gtceu:circuit`、`gtceu:sized`、`tickInputs.eu`、`recipeConditions`/`conditions`。
- Tech Reborn：`tank`（角色随机器）、cell `holder`、`droplets`。
- Ender IO：`tank` 的 `is_emptying`/`mode`、sag milling chance。
- Actually Additions：`fermenting`/`pressing`、`liquid_fuel` 跳过、`minecraft:air` 占位。
- Mekanism 化学品体系（gas/slurry/infuse/pigment）与 `chemicalType`。
- GTCEu Legacy 1.12：代码构建，不做 JSON 适配。

### 5.3 无需处理

- **Powah**：本地 1.19.2 JAR 未发现流体配方；不需要为其加适配（如需绝对确认可后续读源码）。
- **GTCEu Legacy 1.12**：没有 datapack JSON 配方系统。
- **Thermal 催化剂 / 燃料表 / TCon 材料定义 / IF 激光钻世界生成 / IEp reservoirs**：应跳过，不应作为可合成配方入库（最多作为“燃料/世界生成”说明，不进入 `get_recipes`）。
- **AE2 除 `entropy` 外的配方**：物品/能量体系，无流体。
- **1.21-only 整合包**：当前不处理；先把 1.19.2/1.20.1 做对。

---

## 6. 未能验证 / 来源限制

1. **PneumaticCraft 1.21**、**Tinkers' Construct 1.21**、**Thermal 1.21**：未验证。TCon/Thermal 仓库没有 1.21 分支（TCon 只有 1.19.2/1.20.1；ThermalExpansion 只有 1.19.x/1.20.x/1.20.1）；PNC 有 1.21 分支但未逐项读。
2. **Mekanism 1.21 `reaction` 的完整字段**：只核对了 `SerializationConstants` 与 `RotaryRecipeSerializer`；`main_input`/`extra_input`/`secondary_output` 的具体组合是**推断**，未找到 1.21 生成 JSON 逐项验证。
3. **GTCEu Modern 1.21 的流体 content 是否仍为 `{amount,value:{fluid|tag}}`**：未验证；1.21 分支的 `FluidIngredient` 路径与 1.20.1 不同，只确认顶层 `GTRecipeSerializer` 结构仍是 `inputs/outputs/tickInputs`。
4. **Modern Industrialization 1.21**：未验证；只确认 1.20.1。
5. **Powah**：只做本地 1.19.2 JAR 扫描，未读源码；“无流体配方”是**未验证的否定结论**。
6. **IE 1.19.2 GitHub 分支**：未逐文件对照；以本地 `ImmersiveEngineering-1.19.2-9.2.4-170.jar` 实测为准。1.20.1/1.21.1 用官方生成资源验证。
7. **Ad Astra 1.19.2**：本地 JAR 与官方 1.19.2 资源一致；1.20.1/1.21.1 用官方生成资源验证。
8. **chance 语义**：Create 0.5.1 的 `SequencedAssemblyRecipe.rollResult()` 未单独抓 0.5.1 源码（用 1.20.1 源码 + 1.19.2 真实 JSON 的 120.0 权重佐证）；Thermal 用 1.20.1 源码，1.19.2 行为应一致但未逐行比对。
9. **单位**：Thermal `energy`、IE `energy` 的具体单位（总 FE vs FE/t）未逐一验证；本文只建议“原样保留，不换算”。
10. **GT `tier`**：1.20.1 codec 无显式 `tier` 字段，但不同 GT 版本/附属可能通过 `RecipeCapability` 或机器属性表达；未验证“所有 GT 配方都无 tier”。

---

## 7. 一句话给主代理

**当前任务先修“别名 + 角色 + chance 语义 + 数据表排除”四件事，覆盖 Create/Mek/Thermal/IE/IEp/IF/PNC/TCon；MI/GT/TR/EIO/AA 只记 issue，不要在本次任务里半解析。** 最关键的三个新事实是：Create 的 `fluidTag`、Thermal 的 `fluid_tag` 与 `chance>1`、1.21 的 `id` 流体输出歧义；最容易被 AI 说错的三件事是：燃料表当配方、Create 序列组装当一步合成、Thermal Insolator 隐式水。


---

## 8. 主会话复核勘误与范围收敛（2026-11-25）

1. 本文 §2.3、§2.14、§4.1、§5.1 中“现有 `_count_of()` 只认 `amount` / Thermal 或 Cyclic 的 `count` 会记 0”的说法不正确。当前代码已先读取 `count` / `min_count`，因此 `count` 不是本任务缺口；Cyclic 的真实缺口是 `solidifier` 的 `mix` 容器没有进入流体上下文。
2. GT 的 `value`、MI 的 `fluid_outputs`、TR/EIO/AA 等当前两个整合包未安装的专用结构，不进入本任务，不能按 §5.1 的初始 P0 建议扩大范围。
3. 用户已决定：Thermal `chance>1`、Insolator 隐式水和 Ad Astra 完整 `conversion_ratio` 另开后续任务；本任务只排除 Ad Astra 伪物品解析。Ad Astra 三种 conversion 不是燃料表，不能误写成燃料数据表。
4. 用户已决定补充 `gas_tag`，并仅窄修 Reaction 的 `itemInput.amount`。复审实测气体标签路径是 `data/mekanism/tags/mekanism/gas/*.json`，不是 `tags/gases/`；同目录的 `infuse_type` / `slurry` 不得混入。
5. 复审新增的当前包真实形状：TConstruct 流体栈可用 `name+amount`，Cyclic solidifier 使用 `mix`；Create Ore Excavation 的 drilling/extracting 和 TConstruct material 属非普通配方，应排除。以最新父/子 PRD、design、implement 为执行口径。
