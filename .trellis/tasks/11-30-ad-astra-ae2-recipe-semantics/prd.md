# 支持 Ad Astra 比例转化与 AE2 相变

## Problem Statement

玩家和 LLM 目前无法通过 `get_recipes` 正确查询 Ad Astra 的流体转化与 AE2 的熵相变。Ad Astra 三种 1.19.2 conversion 为避免伪物品解析而被暂时跳过；1.20.1 的 `millibuckets` 和流体标签上下文未覆盖；AE2 entropy 的方块/流体输入输出与掉落物没有形成完整查询结果。

这些配方不能统一伪装成“固定 mB 输入 → 固定 mB 输出”：比例转化的产出取决于输入和机器批次，相变的方块/流体则没有数量声明。

## Solution

在不改变 `get_recipes` 对外签名的前提下，补全两类模组的静态 JSON 抽取、资源匹配和中文展示：

- Ad Astra 1.19.2 三种 conversion 正确保留物品、流体和流体标签，并解释真实换算比例、批次和取整语义。
- Ad Astra 1.20.1 refining / cryo_freezing 按固定 `millibuckets` 数量展示，不与比例转化混淆。
- AE2 entropy 支持方块、流体和掉落物，显示 heat/cool 与相变语义，不编造 0 mB 或 1000 mB。
- 特殊语义随原始配方保存；不升级数据库 schema，也不引入在线迁移。
- README、Recipe KB spec 与领域术语保持一致。

## User Stories

1. 作为玩家，我想查询燃料怎么做，以便看到油流体标签到燃料的比例转化，而不是不存在的物品配方。
2. 作为玩家，我想查询水的用途，以便知道水可以通过氧气装载转化成氧气，并理解比例和参考数量。
3. 作为玩家，我想查询 ice shard 的用途，以便看到物品输入和 cryo fuel 流体输出同时存在。
4. 作为玩家，我想查询 1.20.1 refining / cryo_freezing，以便看到真实的固定 mB 数量。
5. 作为玩家，我想查询 flowing water 的用途，以便找到 snowball 相变结果，并看到冷却模式。
6. 作为玩家，我想按方块或流体查询 AE2 相变，以便找到 grass→dirt、water→ice、ice→water 等不同方向的配方。
7. 作为玩家，我想在 water→air 配方中看到空气方块输出，以便理解真实相变而不是把它当成无效空产物。
8. 作为 LLM 调用方，我希望结果区分比例转化、固定数量配方和相变，以便不向玩家编造固定产量。
9. 作为整合包维护者，我希望带状态属性的自定义 entropy 至少有明确降级提示，以便不会把特定状态约束误解为所有同 ID 资源都适用。
10. 作为管理员，我希望不执行数据库在线迁移，只通过既有重建流程生成新数据，以便沿用现有运维方式。

## Implementation Decisions

- 技术契约的唯一来源是 `design.md`；官方源码和 CTI 实证见 `research/official-recipe-semantics.md`。
- 本任务不拆父子任务：Ad Astra、AE2 和共享查询语义在同一工作树顺序实施，最终做一次集成验收。
- 不新增 LLM 工具、配置项、数据库字段或 schema 版本。
- 不为当前没有实际样本的 AE2 状态属性建立结构化匹配模型。

## Testing Decisions

- 复用现有最高层离线测试缝隙：配方 JSON → 扫描 → 临时 SQLite → `recipe_query.search()`，同时断言对外文本和查询方向。
- 测试数据采用官方或 CTI 的真实字段形状，不只测试内部辅助函数。
- CTI 服务端只读扫描，线上物品库只复制到临时目录；真实数据验证不执行 RCON、不重启服务器、不重建线上库。
- 1.20.1 的两类 Ad Astra 形状用官方 JSON 做离线契约验证，不冒充真实 1.20.1 服务端实测。
- 全量测试、编译和新增行 lint 按 `implement.md` 的质量门禁执行。

## Out of Scope

- Thermal 概率、隐式水及其他模组长尾。
- 1.21 NeoForge 全平台兼容；本任务只让 AE2 entropy 的 drops 同时接受既有 `item` / `id` 形状。
- AE2 `properties` 的具体匹配/设置规则和 `keep` 的展示或执行模拟。
- JEI 运行时导出、游戏内机器执行、机器增益或自动化教程。
- 数据库在线迁移、结构化比例/mode 查询或按这些字段筛选配方。
- 修改 GitHub #13 的标签、评论或关闭状态。

## Further Notes

- 需求来源：GitHub `fanjinchi/astrbot_plugin_mc_manager#13`。
- 术语遵循根目录 `GLOSSARY.md`：比例转化、相变配方、数量未指定。
- 本任务不发布第二份 GitHub spec，也不创建子 issue。

## Acceptance Criteria

- [x] CTI 的 1 条 fuel conversion、2 条 oxygen conversion、4 条 cryo fuel conversion 均作为已解析逻辑配方入库；物品、物品标签、流体和流体标签类型正确。
- [x] 特殊类型与通用抽取不叠加，不出现物品/流体重复槽位、重复输出或物品输入数量翻倍。
- [x] Ad Astra 流体标签通过 `fluid_tag` 实际成员参与 howto / uses 查询，不与物品标签混用。
- [x] 水→氧气展示 ratio=0.05、每批换算和向下取整语义，并给出准确的 1000 mB→50 mB 参考；ice shard→cryo fuel 给出每个物品 25 mB 的准确参考。
- [x] 比例参考值不写成固定输出槽位数量；缺失 ratio 的模组默认行为与官方 codec 一致。
- [x] 官方 1.20.1 refining 样本显示 5 mB→5 mB，cryo_freezing 样本显示 1 个物品→1 mB，且不套用比例转化文案。
- [x] CTI 的 10 条 AE2 entropy 均形成可查询的已解析逻辑配方，覆盖 block→block、fluid→block、block→fluid、fluid→drops。
- [x] AE2 输入同时含 block / fluid 时保留两个条件；输出 block 优先于 fluid，drops 可与方块或流体输出并存；air 方块输出保留。
- [x] AE2 drops 兼容 `item` / `id` 和缺省 count=1；方块、流体不显示 0 mB、1000 mB 或物品数量。
- [x] AE2 显示 heat / cool 和相变语义；出现 `properties` 时保留原始 JSON 并提示状态约束以 JEI 为准。
- [x] 三类 Ad Astra conversion 与 AE2 entropy 的 `raw_json` 在已解析状态下仍完整保存；schema 版本不变。
- [x] 离线端到端用例、全量 `unittest`、编译与新增行 lint 均通过。
- [x] CTI 临时数据库的代表查询全部通过；审计脚本没有服务端写入路径，线上数据库的 SHA256 与 mtime 在验证前后不变。
- [x] README 与 Recipe KB spec 删除过期的“暂时跳过/后续支持”说明，并记录新语义和实际验证结果。
