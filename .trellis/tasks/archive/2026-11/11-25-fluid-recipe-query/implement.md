# 实施计划：流体配方解析与查询闭环

## 1. 执行顺序与门禁

1. 实施 `.trellis/tasks/11-25-fluid-recipe-core/`，通过其子任务验收。
2. 核心任务完成后实施 `.trellis/tasks/11-25-chemical-recipe-semantics/`，通过双向和化学品验收。
3. 回到父任务做 CTI/Farming 集成查询、可重复覆盖审计、全量回归和文档检查。

每个阶段先补失败用例，再做最小实现；不得覆盖或回退任务开始前已有的 5 个未提交文件改动。未经用户明确请求，不 commit、不 push、不重建线上数据库、不发布后续 issue。

## 2. 子任务一：通用流体闭环

执行清单与门禁见 `.trellis/tasks/11-25-fluid-recipe-core/implement.md`；本节不重复子任务步骤。

## 3. 子任务二：双向与化学品语义

执行清单与门禁见 `.trellis/tasks/11-25-chemical-recipe-semantics/implement.md`；阻塞于子任务一。

## 4. 父任务集成与覆盖审计

- [x] 在 `research/` 留一个只读、可重复运行的流体覆盖审计脚本，输入服务端目录，按模组/配方类型报告流体字段、已抽取槽位和疑似缺失输入；不写入服务端或线上库。
- [x] 用审计脚本扫描 CTI0.46 与 Farming，保存摘要；剩余差异按“通用别名 / 语义适配 / 数据表或条件 / 超出范围”分类，不隐瞒部分解析。审计需单列被当作无输入输出数据表丢弃的流体类型（rotary/washing）、气体标签成员、显式排除的数据表、Thermal 后续语义与 Ad Astra 暂不支持类型，而不只统计 `parsed=0`。
- [x] 在临时目录复制物品库作为名称数据，只对副本执行配方重建和 `recipe_query.search()`；不修改线上 `items.db`。重建前记录线上库 `sha256` 与 mtime，验证结束后复核不变。
- [x] 逐项执行父任务 AC1-AC11 的真实问题集，保存关键查询输出到任务研究记录。
- [x] 更新 `README.md`、`.trellis/spec/backend/recipe-kb.md` 和必要的 `GLOSSARY.md`，使 schema、类型、查询和降级边界与实现一致；README 明确升级到 schema v3 后必须先 `/mc_kb_rebuild`，并写明 Thermal 概率/隐式水、Ad Astra 比例和其他化学品体系的已知边界。
- [x] 全量回归、静态检查、diff 检查和工作树检查后，向用户报告剩余缺口；是否线上重建、提交或发布后续 issue 由用户另行决定。

## 5. 验证命令

离线测试与编译使用 AstrBot venv：

```bash
PYTHONDONTWRITEBYTECODE=1 /home/guigui/code/AstrBot/.venv/bin/python -m unittest discover -s tests -p 'test_recipes.py' -v
/home/guigui/code/AstrBot/.venv/bin/python -m compileall -q main.py kb/ tests/
/home/guigui/code/AstrBot/.venv/bin/python -m unittest discover -s tests
/home/guigui/code/AstrBot/.venv/bin/ruff check --output-format=concise main.py kb/recipes.py kb/store.py kb/recipe_query.py tests/test_recipes.py
git -c core.whitespace=cr-at-eol diff --check
```

静态检查按 `quality-guidelines` 的“新增行零告警”口径：ruff 对上述文件的存量告警不清理，也不要求全文件清零；逐条核对命中行是否落在本次 `git diff -U0` 的新增行，落在未改动行即视为基线存量。

真实扫描统一设置 `PYTHONDONTWRITEBYTECODE=1`，服务端目录只读。临时数据库和审计输出放在任务目录或 `data/temp/` 的专用子目录；验证后删除无需保留的临时数据库，保留研究摘要和可重复审计脚本。

## 6. 真实查询集

统一在临时库上用 `recipe_query.search(..., limit=20)`（接口上限）执行，并记录 total 与可见类型；默认 `limit=8` 加上“每类 2 条”会截断目标类型：

- CTI：`pneumaticcraft:plastic` howto；`immersivepetroleum:lubricant` howto；`minecraft:water` uses；IE 精炼输入流体 uses；Industrial Foregoing 水输出 howto；IEp coker 的流体输出 howto 与水 uses、hydrotreater 副产物概率；TConstruct 浇筑/合金的 `uses`；Cyclic solidifier 的 `uses`。
- 水的两组查询命中类型数远多于默认 `limit=8` 能展示的 4 类，`mekanism:washing` 与 `industrialforegoing:dissolution_chamber` 会被“每类 2 条 + limit”截断；验收必须用 `limit=20` 并核对具体行。
- 名称缺失时按完整 ID 判定：当前 `immersivepetroleum:naphtha` / `immersivepetroleum:lubricant` 没有译名，输出会显示 ID；`pneumaticcraft:plastic` 显示「熔融塑料」。
- Farming：选取非空发酵流体做 howto/uses，并确认空流体样本没有流体输出。
- Mekanism：目标 Reaction 的物品/流体 howto 与 uses，含 `itemInput.amount` 样本；Washing 泥浆 howto、水 uses；Rotary 选普通样本与 deuterium/fusion_fuel/tritium 气体标签样本，分别验证流体与气体两个方向和标签成员反查。
- 数据表与暂不支持类型：确认 TConstruct 材料定义（含 `material`）不以配方出现在 howto/uses，IF 激光钻、Create Ore Excavation 钻探/抽取表和 Thermal 燃料不作为配方返回，Ad Astra 比例转化不生成伪物品输出；Thermal 概率、隐式水与 `tree_extractor` 的方块输入只记录后续缺口，不在本任务猜测实现。

## 7. 回滚点

- 子任务一和子任务二各自保持独立可审查 diff；化学品适配出现问题时，不扩大修改通用流体闭环。
- schema 或查询迁移导致旧测试失败时，先修正全部调用方，不保留双写或兼容分支。
- 真实审计发现通用规则影响普通物品配方时，收窄到明确流体形状并补回归用例，不用删除测试掩盖行为变化。
