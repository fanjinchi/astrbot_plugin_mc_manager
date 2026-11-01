# 修复运行时 dump 自动 reload 副作用

## Goal

让运行时知识库 dump 不再由插件自动执行 `/reload`，为首次部署和脚本更新提供明确、安全的恢复流程，避免导出知识库时触发整合包模组重校验，并防止服务器仍加载旧脚本时静默发布旧产物。

## Background

- `runtime_dump.py:164-170` 当前在脚本缺失或内容变化时部署脚本，并立即通过 RCON 执行 `/reload`。
- GitHub issue #6 已确认 `/reload` 会触发 Curios 重校验并将饰品卸回背包；奖励箱清空的因果仍未证实。
- `assets/runtime_dump.js:146` 通过 `ServerEvents.commandRegistry` 注册 `/researchdump`，因此脚本可随服务器正常启动加载，并非只能通过 `/reload` 生效。
- 磁盘脚本与插件资源一致，不代表服务器已加载该版本。脚本更新后若未重启就直接重试，旧 `/researchdump` 仍可能返回可解析的 `DONE`，现有流程会消费旧产物并重建知识库。
- 脚本已在 `DONE` 统计中返回 `RD_VERSION`，但 `runtime_dump.py` 当前不校验该版本，可用它区分服务器已加载脚本与插件资源版本。
- 用户已确认采用“保留当前 KubeJS 脚本，首次部署或更新后由管理员手动重启”的最小修复；`/kubejs export` 迁移由 GitHub issue #8 后续评估。
- 用户已确认：脚本部署后停止本次 dump；恢复指引优先建议重启服务器，同时保留低峰手工 `/reload` 选项并提示风险。

## Requirements

- R1：插件不得自动执行 `/reload`。
- R2：脚本首次部署或内容更新后，写入脚本并停止本次 dump，不触发 `/researchdump`，不重建知识库，明确告知下一步操作。
- R3：仅在 dump 成功反馈中的 `version` 与当前资源脚本的 `RD_VERSION` 一致时，才允许消费产物并重建；版本缺失或不一致时返回恢复提示，不得显示正常重建成功。
- R4：脚本内容或行为发生变化时必须同步递增 `RD_VERSION`，并将该维护要求写入脚本说明和 backend spec。
- R5：脚本未变化且服务器已加载版本一致时，保留现有 `/researchdump` → 解析 `DONE` → 重建流程。
- R6：部署回执、`MANUAL_FALLBACK` 和 Unknown command 重试耗尽回执都必须优先提示“重启服务器后重新执行 `/mc_kb_dump`”；可提及低峰手工 `/reload`，但必须说明可能触发整合包模组副作用，不得再暗示本次执行过 reload。
- R7：同步更新 `main.py` 进度回执、`assets/runtime_dump.js` 使用说明、`README.md` 和 `.trellis/spec/backend/runtime-dump.md`，使稳定态、部署后停止、重启恢复、版本校验和手工 reload 风险说明一致。
- R8：补充 `RuntimeDumpRunner` 编排测试，使用 fake RCON 和可控 sleep 验证命令序列及 rebuild 调用次数，不只测试解析辅助函数。

## Acceptance Criteria

- [x] AC1（R1/R2）：首次部署和脚本更新时，脚本写入成功；不发送 `reload`，不发送 `researchdump`，不调用 rebuild，并返回可操作的恢复提示。
- [x] AC2（R3/R4）：脚本更新后未重启直接重试，即使旧命令返回带旧版本或不带版本的 `DONE`，也不得消费旧产物或重建；资源脚本变更时有对应的新 `RD_VERSION`。
- [x] AC3（R5）：脚本及已加载版本均一致时，只发送 `researchdump`，成功后 rebuild 一次，现有产物格式与知识库消费方式不变。
- [x] AC4（R1/R6）：首次部署后未重启直接重试，Unknown command 有界重试耗尽时不发送 `reload`，并返回修订后的恢复提示；部署、手工 fallback 与 Unknown 回执均满足同一文案要求。
- [x] AC5（R7）：`main.py`、脚本内说明、README 与 backend runtime-dump spec 不再描述自动 reload，并明确稳定态和恢复流程；README 历史更新日志可保留历史事实。
- [x] AC6（R8）：自动化测试覆盖 AC1-AC4 的 RCON 调用序列、版本不匹配和 rebuild 次数，相关测试全部通过。

## Out of Scope

- 追究 Curios 或奖励箱副作用的具体根因。
- 迁移到 `/kubejs export`，或替换现有 dump 文件格式、命令快照和名称解析管道。
- 重新设计 Unknown command 的有界退避机制。
- 在本任务中替换整个知识库架构或实现教程/配方功能。
