# 实施计划：Thermal 保底产物与 Insolator 隐式水

## 实施顺序

### 1. 已核实的版本事实

- 版本事实与计算契约已核实，见 `design.md` §3；无需为目标版本实现未知水量分支。

### 2. 切片 A：Thermal 保底与追加产物

- 先在现有扫描与查询测试中加入 `4.5 / 6.0 / 0.5`、`count>1` 和非 Thermal `chance=8.0` 仍截断为 1.0 的用例，确认当前实现无法满足新增预期。
- 修改 `_process_recipe()`，按 `design.md` §2 的谓词仅对 Thermal 保留原始 `chance>1`；其他类型的截断和 Create 权重归一保持原顺序。
- 修改 `_format_recipe()`，仅对 Thermal 物品输出生成保底与追加文案，不把该文案套到流体输出。
- 运行 `python3 -m unittest tests.test_recipes`，确认普通概率与 Create 回归用例通过。

### 3. 切片 B：Insolator 隐式水

- 先加入默认水 500 mB、显式 `water`、`water_mod` 整数截断和已有流体输入的扫描/查询测试。
- 在通用输入抽取后补隐式水，不另建平行查询路径或目标版本用不到的未知水量分支。
- 通过临时 SQLite 验证水的 `uses` 能命中需要水的配方，已有显式流体输入不会产生额外伪命中。
- 运行 `python3 -m unittest tests.test_recipes`。

### 4. 真实 CTI 验证

- 在任务 `research/` 编写可重复运行的只读审计脚本：从原始 JSON 独立计算期望，再与修改后 `recipes.scan()` 中 Thermal `chance>1` 物品输出逐项对比，不复用查询格式化函数作为审计期望。
- 按 `design.md` §4 的口径统计 CTI 输出槽位；既有基线 310 及六类分解只用于发现数据变化，不包含 Create 权重池。若数量变化先记录原因。
- 扫描 `/home/guigui/mc/CTI0.46`，将 `/home/guigui/code/AstrBot/data/plugin_data/astrbot_plugin_mc_manager/items.db` 复制到临时目录，只在副本中重建配方表。
- 用临时副本验证代表性 Thermal 产物 `howto`、至少一条带 `water_mod` 的 Insolator 配方，以及水 `uses`；反查使用 `limit=20`，避免分组与条数限制遮住 Insolator。
- 不运行线上 `/mc_kb_rebuild`，不修改真实知识库。

### 5. 文档与收尾

- 更新 Recipe KB spec 的概率与隐式水契约，以及 README 的支持边界，并修正 spec 中已归档的流体审计脚本路径。
- 检查并清理因本次行为变化而过期的注释。
- 运行完整验证，再按 Standards + Spec 两轴审查；只修复本次改动引入的问题。

## 验证命令

```bash
python3 -m compileall -q main.py rcon_client.py rcon_help.py log_watcher.py text_outbound.py runtime_dump.py tools/ kb/ tests/
python3 -m unittest tests.test_recipes
python3 -m unittest discover -s tests -v
```

只对本次改动的 Python 文件运行 AstrBot 根项目既有 Ruff 规则；发现存量告警时不做全仓格式化。

## 完成门槛

- `prd.md` 的验收标准全部有对应证据。
- 离线测试、编译、CTI 全量概率校验和临时数据库代表性查询均通过。
- spec / README 与代码行为一致。
- 评审确认没有非 Thermal 概率、Create 权重池或显式流体输入回归。

## 回滚

改动集中在解析、查询、测试和文档；若真实数据验证发现语义错误，回退对应垂直切片，保留另一切片与既有测试。无需数据库回滚，因为只有重建后的派生缓存内容变化。
