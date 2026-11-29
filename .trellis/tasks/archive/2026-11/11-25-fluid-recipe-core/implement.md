# 实施：通用流体格式与查询闭环

执行顺序由上到下；验证命令与真实问题集的唯一来源是父任务
`.trellis/tasks/11-25-fluid-recipe-query/implement.md` §5-§6（本文件不重复命令）。
共享槽位、schema、查询与降级契约见父任务 `design.md` §3-§7。

## 1. 前置门禁

- 父任务 planning 通过后才开始；门禁沿用父任务 `implement.md` §1（保留既有未提交改动、先补失败用例、不改线上库、不重启/不执行 RCON）。

## 2. 执行清单

- [x] 在 `tests/test_recipes.py` 增加真实形状的最小夹具：显式流体别名、`fluidTag` / `fluid_tag`、编号流体输入、SNBT 输入/输出、`outputFluid` 两种形状、Amadron、PNC 物品侧、IEp 小写字段与字符串概率、TConstruct `name` 流体栈、Cyclic `mix`（含 `tag+count`）、空/非空发酵输出、同名 item/fluid/gas tag（气体标签按父设计 §4 的真实嵌套路径）、数据表与 Ad Astra 防护、旧库缺表。
- [x] 修改 `kb/recipes.py` 的通用引用、数量、显式字段和标签扫描；编号键只收集明确流体形状；SNBT 收敛为一个辅助函数；`name` / `mix` 按流体上下文解析；物品/流体/气体 tag 分别收集；排除设计 §3 的非配方与暂不支持类型。
- [x] 修改 `kb/store.py` 到父设计 schema v3，迁移 `write_recipes()` 全部调用方，分别重建 item/fluid/gas tag。
- [x] 修改 `kb/recipe_query.py` 的直接资源匹配、流体/气体标签反查、名称/mB/未知数量与 PneumaticCraft 降级文案；查询 SQL 始终引用 `fluid_tag` 和 `gas_tag`。
- [x] 更新 `main.py` 工具说明与 `kb/__init__.py` 相关文案，保持工具名、参数和免权限只读契约不变。
- [x] 运行子任务一离线验证和临时库 AC1-AC4、AC7、AC11，不开始化学品实现。

## 3. 完成判定

- 本任务 `prd.md` 全部验收通过；父任务 AC1-AC4、AC7、AC11 的临时库查询输出已记录。
- 全量 `unittest` 通过；ruff 按父任务 §5 的“新增行零告警”口径核对。

## 4. 回滚点

- 化学品适配出现问题时，不回退本任务的通用流体闭环，也不扩大通用规则去修普通物品槽位。
- schema 或查询迁移导致旧测试失败时，先修正全部调用方，不保留双写或兼容分支。
