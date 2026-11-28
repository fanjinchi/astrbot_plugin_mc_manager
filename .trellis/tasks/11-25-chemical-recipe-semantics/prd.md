# 双向与化学品语义适配

## Upstream Contracts

- 父任务：`.trellis/tasks/11-25-fluid-recipe-query/`；共享槽位、查询、数量与多逻辑配方契约以其 `prd.md`、`design.md` 为唯一来源。
- 本任务只拥有 Mekanism 目标配方的气体、泥浆和双向语义，不扩展到全部化学品类型。

## What to Build

让玩家查询 Mekanism Reaction、Washing 和 Rotary 时看到完整材料与产物，并分别查询 Rotary 的流体转气体、气体转流体两个方向。

## Blocked By

- `.trellis/tasks/11-25-fluid-recipe-core/`：复用其 schema v3、直接资源查询、mB 文案和临时库验证基础；未完成前不开始。

## Requirements

- R1 Reaction 收集目标样本中的 `gasInput` / `gasOutput`，补上 `itemOutput` 物品输出（真实样本中共 19 条），保留 `fluidInput` 与 `itemInput` 侧；`itemInput.amount` 的窄修范围见父任务 PRD R14。
- R2 Washing 收集 `slurryInput` 与 `output.slurry`，保留水输入；泥浆是独立资源类型，不冒充流体或物品。
- R3 Rotary 对流体侧与气体侧都能识别的声明生成流体→气体和气体→流体两条逻辑配方，包括 `gasInput.tag` 的气体标签形状；沿用现有多叶子编号和同名覆盖清理。
- R4 气体、泥浆可通过完整 ID 直接查询并显示类型与 mB；气体标签通过 core 的 `gas_tag` 表按实际成员反查。不承诺中文名称、泥浆标签或其他 Mekanism 化学品类型。
- R5 通用流体查询和原物品配方不得因化学品类型加入而回归。

## Acceptance Criteria

- [x] 父任务 AC5-AC6 在公共扫描和查询入口通过（AC7 由 core 验收，本任务只做回归）。
- [x] Reaction 查询包含全部目标气体、流体和物品槽位，5 条 `itemInput.amount` 样本数量正确，不再因缺少可识别输出而标为未解析。
- [x] Washing 查询包含泥浆输入、水输入和泥浆输出。
- [x] Rotary 两个方向的输入输出严格分离；deuterium / fusion_fuel / tritium 的气体标签可按成员反查；同名声明被 datapack/KubeJS 覆盖或禁用时两个旧方向都会清理。
- [x] 通用流体与物品全量测试保持通过，线上数据库未被修改。

## Notes

具体类型映射和双向拆分位置见本任务 `design.md`；执行清单见本任务 `implement.md`，验证命令与真实查询集由父任务 `implement.md` §5-§6 统一拥有。
