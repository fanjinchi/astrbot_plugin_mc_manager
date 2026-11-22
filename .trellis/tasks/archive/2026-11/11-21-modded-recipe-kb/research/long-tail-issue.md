# Issue 草稿：长尾未解析类型的分层处理

> 已发布：https://github.com/fanjinchi/astrbot_plugin_mc_manager/issues/10 （2026-11-21，经代理 192.168.31.27:7890 创建）。本文件保留为正文存档。

- 标题：`feat(配方): 长尾未解析类型的分层处理（Tier 0/1/2）`
- 标签：`enhancement`、`needs-triage`
- 关联：#1（二期配方知识库）、#9（非 KubeJS 配方魔改来源）

---

## 背景

二期配方知识库（#1）已落地静态扫描 + `get_recipes`。真实数据里仍有一批“未解析”配方类型，需要分层处理：避免为长尾无限投入，也避免把“不是配方的东西”误报成“未解析”。

## 当前实测（2026-11-21，只读扫描）

> 复审修复后基线（同日晚）：CTI0.46 26,834 条 / 1,494 未解析 / 1,245 条“有输出没输入”；
> Farming 28,341 条 / 20 未解析 / 126 条“有输出没输入”。下文为修复前快照，用于说明类型分布。

- CTI0.46：1,101 条未解析 / 43 种类型；另有 2,095 条“有输出但没输入”（66 种类型）。
- Farming：20 条未解析 / 5 种类型。

## 分类

### A. 不是物品配方（应归数据表，跳过）

- `tconstruct:material` 665：材料定义（ingredient + material + value），不是配方。
- `thermal:*_fuel` 54、`tconstruct:melting_fuel` 11、`immersiveengineering:blast_furnace_fuel` 6：燃料表。
- `tconstruct:*_modifier` 约 44、`botania:brew` 20、`thermal:smelter_catalyst` 6：修饰符/酿造效果/催化剂。
- `tconstruct:basin_filling` 10、`touhou_little_maid:altar_crafting` 2、`brewinandchewin:create_potion_pouring` 1：流体/实体输出，不属于物品 howto/uses。

### B. 真物品配方，但 JSON 形状不同（可通用修）

- `immersiveengineering:crusher` 50（`secondaries`）、`metal_press` 46、`arc_furnace` 34（`base_ingredient`）。
- `extradelight:tool_on_block` 15（`blockOut`）、`immersiveengineering:fermenter/squeezer` 15（流体输出）。
- `patchouli:shapeless_book_recipe` 5（`book`）、`youkaisfeasts:simple_fermentation` 13（`results` + `outputFluid`）、`farm_and_charm:stove` 3（`item` + `count`）、`laowu:infiltrating` 1。

### C. 有输出但没输入（输入藏在别的键）

- `mekanism:crushing/enriching/injecting/combining` 约 723：`input: {"ingredient": {...}}`。
- `ars_nouveau:glyph/enchanting_apparatus` 约 150：`inputItems` / `pedestalItems` / `reagent`。
- `tconstruct:*` 约 550：`material`、`fluid`、`entity` 等。
- `crockpot:crock_pot_cooking` 60：`requirements[].ingredient`。
- `industrialforegoing:dissolution_chamber` 49：`input` 是列表。
- `cataclysm:weapon_fusion` 8：`base`/`addition`。
- `refinedstorage:upgrade_with_enchanted_book` 4、`waystones:warp_plate` 2 等。

## 影响

- A 类不影响物品 howto/uses；跳过是对的，但应归为数据表，不再计入“未解析”。
- B/C 类会影响玩家问答：例如“赛特斯石英粉怎么做”“Burst 符文怎么做”“芦笋汤怎么做”“红茶茶叶怎么做”会查不到；`uses` 方向也会漏掉机器用途。若物品只有未解析配方，模型可能说“没有配方”或凭训练知识猜。

## 建议方案

- Tier 0：把 A 类归为数据表（`_DATA_TABLE_TYPES` 或等价分类），未解析从 1,101 降到约 300。
- Tier 1：`_ref_of` 递归下钻 `item`/`ingredient`/`input`/`output`/`result` 的 dict/list；输入增加 `input` 列表、`inputItems`、`pedestalItems`、`reagent`、`requirements`、`material`、`base`/`addition`、`upgrade`/`book`、`blockIn`；输出增加 `secondaries`、`base_ingredient`、`item`+`count`、`outputFluid`、`blockOut`、`book`。预计未解析 <100，no-input 大幅下降。
- Tier 2：只对 Tier 1 后仍高频的 3~5 个类型写专用 adapter。
- Tier 3：剩余保留 `raw_json` + “暂未解析”降级；可选 `get_recipe_raw` 工具（先不做）；KubeJS 运行时校准见 #9。

## 验收

- [ ] A 类不再计入未解析；`/mc_kb_status` 的未解析数反映真实缺口。
- [ ] B/C 类中至少 mekanism、ars nouveau、IE、crockpot、youkaisfeasts、farm_and_charm 的 howto/uses 可查。
- [ ] 真实数据复跑：CTI 未解析 <100，Farming 未解析 <5；现有测试不回归。
- [ ] spec/README 同步更新。

## 参考

- #1 二期配方知识库
- #9 非 KubeJS 配方魔改来源
- `.trellis/tasks/11-21-modded-recipe-kb/`
