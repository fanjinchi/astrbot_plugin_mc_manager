# 流体配方任务验证记录

## 离线验证

- `test_recipes.py`：85 例通过。
- 全量 `unittest discover -s tests`：231 例通过。
- `compileall`：通过。
- ruff 按项目“新增行零告警”口径：0 个新增命中；历史存量未清理。
- `git -c core.whitespace=cr-at-eol diff --check`：通过。

## 真实数据验证

服务端目录全程只读，未执行 RCON、未重启服务器、未重建线上库。临时数据库由线上物品库复制后仅重建配方表，最终线上 `items.db` 的 SHA256 与 mtime 均未变化：

- SHA256：`d6a4334ebcbe6ea72944f6520b1f2a6ecb52c64fa8adebfb94ae063a6aa678fe`
- mtime_ns：`1793518244913255829`

### CTI0.46

最终统计：

- 25,541 条逻辑配方 / 236 类型；45,567 输入槽位、26,115 输出槽位、702 条 parsed=0。
- 物品 tag 28,144 对、流体 tag 1,454 对、气体 tag 7 对。
- Rotary 23 份有效声明 → 46 条逻辑配方；Reaction 25 条；Washing 7 条，全部 parsed。

通过 `recipe_query.search(..., limit=20)` 的真实查询：

- PNC 塑料：石脑油 100mB + 煤炭 → 塑料 1000mB，含压力/温度降级提示；IEp hydrotreater 副产物 5% 同时可见。
- Amadron：5 个绿宝石 → 1000mB 润滑油。
- IE 精炼：两个 8mB 流体输入 → 16mB 生物柴油。
- IF dissolution：粉色史莱姆 300mB + 玻璃板 → 水 150mB。
- IF fluid_extractor：7 条通用 `output` SNBT 配方正确生成流体；代表查询 latex 4mB，不再把整段 SNBT 当物品。
- IEp coker：水 125mB → 柴油硫 27mB。
- TConstruct `name` 流体与根级流体列表、Cyclic `mix` 均可按流体反查。
- Reaction 木气化：木板 ×20、水与氧气各 400mB → 木炭粉与氢气，气体类型正确。
- Washing：水 5mB + dirty_copper 泥浆 1mB → clean_copper 泥浆 1mB。
- Rotary：普通样本两个方向分离；deuterium/fusion_fuel/tritium 的气体标签均可按实际成员进行 howto/uses 查询。
- 非配方排除：TConstruct 材料定义、COE、Thermal 燃料、Ad Astra 比例转化未作为普通配方返回。

### Farming

- 28,343 条逻辑配方 / 126 类型；43,089 输入槽位、28,803 输出槽位、7 条 parsed=0。
- 物品 tag 38,030 对、流体 tag 79 对、气体 tag 0 对。
- `youkaisfeasts:simple_fermentation`：15 条非空流体输出通过；3 条空输出不产生流体产物。代表查询 `youkaisfeasts:burgundy` 成功返回 1000mB。

## 覆盖审计

可重复运行：

```bash
PYTHONDONTWRITEBYTECODE=1 /home/guigui/code/AstrBot/.venv/bin/python \
  .trellis/tasks/11-25-fluid-recipe-query/research/audit_fluid_coverage.py \
  /home/guigui/mc/CTI0.46 \
  --output .trellis/tasks/11-25-fluid-recipe-query/research/cti-fluid-coverage.md
```

Farming 同理。输出：`cti-fluid-coverage.md`、`farming-fluid-coverage.md`。

CTI 审计列出 132 条“有流体输出但无输入”的候选，而不是宣称无缺口：

- `tconstruct:entity_melting` 57、`tconstruct:ore_melting` 43、`tconstruct:melting` 2：实体或复合 Ingredient 类型未展开，属于 #10 物品侧长尾。
- `thermal:tree_extractor` 28：trunk/leaves 方块输入未展开，已在父任务 Out of Scope 明确保留。
- `ae2:entropy` 2：相变语义留 #13。

Farming 唯一候选 `laowu:liquid_cat_mixing` 的输入是自定义物品类型 `laowu:cat_pancake`，属于 #10 物品侧长尾，不是流体字段漏解析。

## 审查

- core Standards/Spec 两轴各完成初审与复审，发现项清零。
- chemical Standards/Spec 审查未发现真实语义错误；指出的 lint、不可达分支和 Washing 附加输出问题已修复。
- 最终全范围审查发现 IF 通用 `output` SNBT、审计口径和 TConstruct 根级流体列表遗漏，均已补测试并修复；状态回执已补物品/流体/气体标签计数。
- 最终 Standards/Spec 复审确认所有真实发现均已关闭；审计已按最后代码重新生成，文档统计已同步到本记录与 Recipe KB spec。
