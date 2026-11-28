# 通用流体格式与查询闭环

## Upstream Contracts

- 父任务：`.trellis/tasks/11-25-fluid-recipe-query/`；需求、共享槽位、schema、查询和降级契约分别以其 `prd.md`、`design.md` 为唯一来源。
- 本任务只拥有通用流体形状和常规单向配方适配，不重复父任务契约。

## What to Build

让玩家通过现有 `get_recipes` 查询常规单向流体配方的制作与用途。扫描器识别通用显式流体字段、流体标签、编号流体槽位和 SNBT 流体栈，数据库分别展开流体与气体标签，查询返回完整物品/流体输入输出及正确 mB 数量。

## Blocked By

None，可在父任务规划批准后首先实施。

## Requirements

- R1 通用识别 `fluidInput` / `fluid_input`、`fluidOutput` / `fluid_output` / `outputFluid`、`fluidTag` / `fluid_tag`，以及流体上下文中的 `id+amount`、`name+amount`（TConstruct/Mantle）和 `mix`（Cyclic solidifier）。
- R2 `input0/input1/input2` 等编号键只在值可明确判定为流体或流体标签时收集，避免顺手改变 Bloodmagic、IE 合金等普通物品槽位的既有行为。
- R3 输入输出 SNBT 共用解析；空流体与非正数量按父契约跳过。
- R4 PneumaticCraft 的 `item_input` / `item_output` 与流体侧一并收集；压力/温度只显示降级提示。
- R5 Amadron 按 `type: FLUID|ITEM` 解析，`amount` 分别作为 mB 或物品数量。
- R6 Industrial Foregoing 非空 SNBT 流体输出和妖怪们的飨宴发酵流体输出进入同一查询闭环。
- R7 Immersive Petroleum 的 `inputfluid` / `resultfluid` 与 `secondary_result` 进入通用输入输出；字符串概率沿用现有 `float()` 转换，不新增概率语义。
- R8 完成父任务 schema v3、流体/气体标签展开、直接资源查询、流体名称与 mB 文案；保留物品查询行为。
- R9 为 Create、Thermal、TConstruct、IE、IEp、PNC、Cyclic 等常规形状补回归用例，不按模组复制解析器。
- R10 排除本任务设计中列出的真实燃料、材料定义、世界生成表；Ad Astra 三种比例转化暂按不支持类型跳过，避免伪物品配方。

## Acceptance Criteria

- [x] 父任务 AC1-AC4、AC7、AC11 在临时数据库查询层通过。
- [x] IE 精炼厂的编号流体输入可通过流体 `uses` 反查，普通物品编号槽位没有因本任务被批量改写。
- [x] Create/Thermal/TConstruct/Cyclic 的既有通用流体配方仍能查询，`fluidTag` / `fluid_tag` 材料可通过具体流体成员反查。
- [x] TConstruct 浇筑/合金的 `name` 流体栈与 Cyclic solidifier 的 `mix` 流体栈（含 `tag+count`）可通过 `uses` 反查。
- [x] 同名物品、流体、气体标签不会串查，重复重建不产生重复标签成员。
- [x] 真实数据表不再污染配方查询；Thermal 概率、隐式水和 Ad Astra 比例语义仍明确留给后续任务。
- [x] 本子任务相关单元测试和全量测试通过，线上数据库未被修改。

## Notes

技术归一化与调用点见本任务 `design.md`；执行清单见本任务 `implement.md`，验证命令与真实查询集由父任务 `implement.md` §5-§6 统一拥有。
