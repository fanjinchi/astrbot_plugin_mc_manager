# CTI 真实数据验证

- 服务端：`/home/guigui/mc/CTI0.46`（只读扫描）。
- 数据库：复制线上 `items.db` 到临时目录，仅重建副本的配方表；验证结束后临时目录自动删除。

## Thermal 全量审计

命令：`python3 .trellis/tasks/11-29-thermal-output-water/research/audit_thermal_outputs.py /home/guigui/mc/CTI0.46`

结果：310 个 `chance>1` 物品输出槽位，与原始 JSON 对比缺失 0、额外 0。

| 类型 | 数量 |
|---|---:|
| thermal:sawmill | 29 |
| thermal:centrifuge | 7 |
| thermal:insolator | 201 |
| thermal:pulverizer | 43 |
| thermal:smelter | 29 |
| thermal:refinery | 1 |

Insolator 共 252 条，最终扫描结果中无流体输入的记录为 0。

## 代表性公共查询

- `thermal:machines/sawmill/sawmill_glacian_logs`：`thermal:sawdust` 原始 `chance=1.25`、`count=1`，`howto` 显示保底 1 个、25% 追加 1 个。
- `thermal:machines/insolator/insolator_amaranth`：`water_mod` 样本显示水 750 mB；两个物品输出分别显示 50% / 10% 追加概率。
- `minecraft:water` 的 `uses` 查询（`limit=20`）命中 `thermal:insolator`。
