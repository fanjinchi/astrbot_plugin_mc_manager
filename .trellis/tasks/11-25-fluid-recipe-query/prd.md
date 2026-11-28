# 补全流体配方解析与查询

## Problem Statement

玩家已经能通过 AI 查询不少物品配方，但整合包中大量机器配方包含流体。当前知识库只有部分流体抽取能力，而且查询只按物品匹配，导致“某种流体怎么做”“水能用于哪些配方”等问题无法可靠回答。部分 Mekanism 与 PneumaticCraft 配方即使只补流体字段，也会因缺少气体、泥浆或物品侧而不完整。

## Solution

在现有配方知识库和同一个 `get_recipes` 工具上补齐流体配方闭环：正确抽取真实整合包中的物品、流体及必要化学品槽位，支持流体标签反查，以 mB 展示数量，并通过 `howto` / `uses` 返回方向正确的制作与用途摘要。双向 Rotary 声明拆成多条逻辑配方，避免 AI 得到错误的输入输出关系。

## User Stories

1. 作为玩家，我希望询问“塑料流体怎么做”，以便知道所需流体、物品和数量。
2. 作为玩家，我希望询问“水能用来做什么”，以便找到直接引用水或通过水流体标签引用水的配方。
3. 作为玩家，我希望询问“润滑油怎么获得”，以便看到 Amadron 交易所需的正确物品数量和流体产量。
4. 作为玩家，我希望流体配方同时显示物品输入输出，以便准备全部材料而不是只准备流体。
5. 作为玩家，我希望看到 Mekanism 反应的气体材料与产物，以便正确连接机器。
6. 作为玩家，我希望查询流体洗涤时看到泥浆输入输出，以便理解完整加工链。
7. 作为玩家，我希望 Rotary 的流体转气体和气体转流体分别查询，以便不会把两个方向误认为一个同时发生的反应。
8. 作为玩家，我希望流体数量以 mB 显示，以便准备储罐和管道产能。
9. 作为玩家，我希望数量缺失和空流体被明确区分，以便不会把空产物或未知数量当成 1mB。
10. 作为玩家，我希望继续使用原来的物品配方查询，以便本次扩展不会影响已有能力。
11. 作为管理员，我希望在临时库完成真实整合包验证，以便运行中的服务器和线上知识库不受测试干扰。
12. 作为管理员，我希望重建后看到更新后的静态数据降级提示，以便知道 KubeJS 动态增删和机器额外条件仍以 JEI 为准。

## Requirements

- R1 保留并增量完善工作区已有流体抽取改动，不回退用户已有修改。
- R2 支持真实样本中的显式流体输入输出字段、流体上下文中的编号输入槽位、`fluidTag` / `fluid_tag`、流体上下文 ID/数量结构，以及输入输出两侧的 SNBT 流体栈；这些形状优先归入通用规则，不按模组重复实现。
- R3 PneumaticCraft 目标配方必须同时保留流体侧与物品侧；Amadron 的流体和物品数量都必须正确。
- R4 Industrial Foregoing 的非空流体输出与妖怪们的飨宴发酵流体输出必须可查询；空流体必须跳过。
- R5 Mekanism `reaction`、`washing`、`rotary` 必须形成完整且方向正确的逻辑配方；仅最小支持这些配方所需的气体、气体标签与泥浆，不承诺覆盖全部化学品类型。
- R6 同一个 `get_recipes` 支持物品、流体以及必要化学品 ID 的 `howto` / `uses` 查询，不新增平行查询工具。
- R7 流体标签和目标 Rotary 所需的气体标签必须展开并能按具体成员反查；物品、流体、气体标签不得混用。
- R8 流体复用物品库中的名称；气体和泥浆至少显示完整 ID 与数量，不套用可能错误的流体译名。
- R9 保持现有静态扫描、条件配方、覆盖、异常隔离和未解析降级语义；KubeJS 动态增删继续提示以 JEI 为准。
- R10 PneumaticCraft 的压力、温度和机器搭建不结构化为教程；相关查询必须提示这些额外条件以 JEI 为准。
- R11 更新测试、README、领域术语和 Recipe KB spec，并以 CTI0.46、Farming 的只读扫描和临时数据库完成端到端验证。
- R12 实施和验证不得重启服务器、执行 RCON 或重建线上 `items.db`；只有用户随后明确操作时才能执行线上重建。
- R13 补齐 CTI 实际存在的 Immersive Petroleum 流体字段；排除真实燃料、材料定义和世界生成数据表。Ad Astra 比例转化在完整语义支持前不得继续冒充物品配方。
- R14 仅在 Reaction 内读取 `itemInput.amount`，保证其 5 条真实配方的物品数量正确；其他 Mekanism 类型的普通物品 `amount` 不在本任务修改。

## Implementation Decisions

共享技术契约见 `design.md`；各子任务只拥有自己的配方类型适配，不在 PRD 重复技术细节。

## Testing Decisions

最高验收缝是现有配方查询入口对临时数据库返回的玩家可读结果；扫描器公共入口负责验证真实 JSON 到逻辑配方的转换。沿用现有标准库 `unittest` 和真实服务端只读扫描，不引入新测试框架。具体命令与真实问题集见 `implement.md`。

## Acceptance Criteria

- [x] AC1 在 CTI 临时库中，塑料流体 `howto`（`pneumaticcraft:plastic`）返回石脑油（`immersivepetroleum:naphtha`）100mB + 煤炭（`minecraft:coal`）→ 塑料流体 1000mB，并带额外机器条件提示。
- [x] AC2 在 CTI 临时库中，Amadron 润滑油 `howto`（`immersivepetroleum:lubricant`）返回 5 个绿宝石 → 1000mB 润滑油；物品侧没有被误当成流体，数量也没有退回 1。
- [x] AC3 水的 `uses` 能命中直接水输入和 `#minecraft:water` 标签输入；流体标签成员反查与物品标签查询互不影响。
- [x] AC4 Industrial Foregoing 的 SNBT 非空流体输出（`minecraft:water`）可查询；Farming 发酵样本中的 15 条非空流体输出正确入库，3 条空输出不产生流体产物。
- [x] AC5 每条有效 Rotary 声明生成流体→气体、气体→流体两条逻辑配方，两个方向的 `howto` / `uses` 均不串线；deuterium / fusion_fuel / tritium 的气体标签输入也能按实际成员反查。
- [x] AC6 Reaction 包含气体与 `itemOutput` 物品输出槽位，5 条 `itemInput.amount` 样本显示正确数量；Washing 包含泥浆与水流体槽位。这些目标配方不再被当作无输入输出的数据表丢弃或标为未解析。
- [x] AC7 未知流体数量显示“数量未知”，有效数量显示 mB，空流体不显示为 1mB 或真实产物。
- [x] AC8 原有物品 `howto` / `uses`、tag、条件、概率和分组查询不回归；全量标准库测试通过，改动文件通过项目约定的静态检查。
- [x] AC9 CTI 与 Farming 真实扫描和临时库查询完成，线上 `items.db` 未被验证过程修改，服务器进程未受干扰。
- [x] AC10 README、GLOSSARY 与 Recipe KB spec 同实际行为一致，明确静态数据、额外机器条件和化学品名称的降级边界。
- [x] AC11 IEp coker/hydrotreater 的流体输入输出与副产物可查询；真实燃料/材料/世界生成表不作为配方返回，Ad Astra 比例转化不再产生伪物品配方。

## Out of Scope

- KubeJS 或其他运行时配方校准，继续由既有 #11 等工作跟踪。
- 压力、温度、机器搭建、自动化、材料持有量判断和完整机器教程。
- Thermal `chance>1` 的保底+概率语义、Insolator 隐式水、Ad Astra `conversion_ratio` 的完整比例换算，另开后续任务；本任务只记录并防止 Ad Astra 伪物品解析。
- 全部 Mekanism 化学品类型、泥浆标签、化学品中文名称知识库及口语别名表。
- Reaction 与 Amadron 之外的普通物品 `amount` 计数缺口（如 sawing/combining），不顺带修改。
- IE/IEp 的嵌套 `base_ingredient`（含 coker 的 bitumen）与 Thermal `tree_extractor` 的 `trunk`/`leaves` 等普通物品/方块输入属既有物品侧缺口，本任务只补流体字段；审计把它们列为疑似缺失输入。
- 当前两个整合包未安装的 MI、GTCEu、Tech Reborn、Ender IO、Actually Additions 等专用语义；网络调研仅作后续适配依据。
- 多服务器/多整合包切换、预构建库分发。
- 未经用户明确请求的线上重建、commit、push、PR 或后续 issue 发布。

## Further Notes

真实字段、样本路径、统计口径和只读审计方法见 `research/fluid-recipe-audit.md`。任务拆分采用两个端到端子任务：`.trellis/tasks/11-25-fluid-recipe-core/` 负责通用流体格式与查询闭环；`.trellis/tasks/11-25-chemical-recipe-semantics/` 负责双向与化学品语义适配并阻塞于前者。父任务负责最终集成验收和可重复运行的覆盖审计。

后续跟踪已发布：GitHub #12（Thermal 概率与隐式水）、#13（Ad Astra 比例与 AE2 相变）、#14（1.21 NeoForge）；其他热门模组和物品侧长尾清单已补充到 #10 的评论。
