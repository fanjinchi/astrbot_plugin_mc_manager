# Thermal 保底产物与 Insolator 隐式水

## Problem Statement

配方知识库当前会丢失 Thermal 机器配方的保底产量，并漏掉 Insolator 运行时加入的水输入。玩家因此会得到错误的产物数量、材料指导和水用途查询结果。

## Solution

在不改变 `get_recipes` 公开接口的前提下，正确呈现 Thermal 基础配方的“保底 + 追加概率”语义，并让 Insolator 配方包含符合目标版本真实行为的隐式水输入。普通概率、Create 权重池和非 Thermal 模组保持既有行为。

## User Stories

1. 作为玩家，我希望看到 Thermal 副产物的保底数量与追加概率，以便准备产出存储空间并判断实际收益。
2. 作为玩家，我希望普通概率产物仍按概率展示，以便区分“可能产出”和“必然产出”。
3. 作为玩家，我希望 Insolator 配方列出所需的水，以便准备完整材料。
4. 作为玩家，我希望按水反查用途时能找到真实需要水的 Insolator 配方，以便了解水在整合包中的用途。
5. 作为管理员，我希望插件依据对应版本源码计算 Insolator 水量，以便查询结果与实际机器行为一致。

## Requirements

- 覆盖 GitHub #12 的 Thermal 保底概率与 Insolator 隐式水两项语义。
- 只呈现 JSON 基础配方，不模拟催化剂或机器增益修改后的最终概率。
- Thermal 的保底和追加数量都必须考虑原始输出 `count`。
- Insolator 隐式水行为须与目标版本模组源码一致，具体契约见 `design.md` §3。
- 保持现有数据库 schema 和 `get_recipes` 工具签名不变。
- 同步更新 Recipe KB spec 与 README 的实际支持边界。

## Acceptance Criteria

- [ ] Thermal `chance=4.5, count=1` 显示保底 4 个、50% 追加 1 个；`count=2` 显示保底 8 个、50% 追加 2 个。
- [ ] Thermal `chance=6.0` 显示保底 6 个且无追加概率；`chance=0.5` 仍显示普通 50% 概率产物。
- [ ] 不出现 `450%`，也不把保底 + 追加语义显示成容易被理解为整体概率的 `×4~5（50%）`。
- [ ] Create `sequenced_assembly` 权重池、普通概率和其他模组输出数量不回归；非 Thermal `chance>1` 仍按既有行为截断。
- [ ] Insolator 无显式流体输入时，1.19.2 与 1.20.1 均按官方源码补 500 mB 默认水。
- [ ] 显式 `water` 先覆盖默认值，再乘 `water_mod` 并用 `int()` 截断；计算结果与对应版本源码一致。
- [ ] Insolator 已有显式流体输入时不重复补水。
- [ ] 水的 `uses` 查询能命中真实需要水的 Insolator 配方，且不因隐式水规则产生伪命中。
- [ ] 修改后 `scan()` 中 Thermal `chance>1` 输出槽位与原始 JSON 逐项一致；CTI 既有基线为 310 处，按 sawmill 29、centrifuge 7、insolator 201、pulverizer 43、smelter 29、refinery 1 分解，若基线变化则记录数据来源变化。
- [ ] 使用 CTI 临时数据库完成代表性 `howto` / `uses` 查询，不修改线上知识库。
- [ ] 新增上述离线用例，编译检查与全量 `unittest` 通过。
- [ ] Recipe KB spec 与 README 同步。

## Out of Scope

- Thermal 催化剂、燃料数据表及催化剂/机器增益的最终效果模拟。
- Thermal `tree_extractor` 的方块输入。
- Ad Astra 比例转化、AE2 熵相变和其他模组的长尾适配。
- 数据库结构升级、在线迁移或新查询工具。

## Further Notes

- 来源 Issue：https://github.com/fanjinchi/astrbot_plugin_mc_manager/issues/12
- 技术方案见 `design.md`；执行顺序与验证见 `implement.md`。
