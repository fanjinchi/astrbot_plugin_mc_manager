# 实施计划：Ad Astra 比例转化与 AE2 相变

执行前阅读 `prd.md`、`design.md`、`research/official-recipe-semantics.md` 和 manifest 中的项目规范。`design.md` 是技术契约唯一来源；本清单不复制语义细节。

## 1. Ad Astra 端到端切片

- [x] 在现有 `tests/test_recipes.py` 夹具中加入三种 1.19.2 conversion 的真实字符串、流体标签、物品/物品标签输入形状、缺失 ratio 样本，以及两种 1.20.1 官方固定数量形状。
- [x] 将原“比例配方跳过”断言改成已解析、资源类型、数量、raw JSON、缺失 ratio=1.0 和标签隔离断言。
- [x] 按 `design.md` §2–3 修改抽取与比例展示，复用现有流体上下文和标签查询。
- [x] 通过真实 `search()` 断言 howto / uses、ratio、批次、取整和参考示例；断言专用/通用路径没有重复槽位、重复输出或物品计数翻倍，普通配方文本不变；1.20.1 两类结果显式断言不含 ratio / 比例转化文案。

验证：

```bash
PYTHONDONTWRITEBYTECODE=1 /home/guigui/code/AstrBot/.venv/bin/python -m unittest discover -s tests -p 'test_recipes.py' -v
```

## 2. AE2 端到端切片

- [x] 在测试服务端安装 `ae2` 命名空间，并为 items 测试库补充方块名称行；否则死配方过滤会丢弃 entropy，方块名称断言也缺少数据。
- [x] 加入 CTI 四类输入输出组合、air 输出、双输入条件、block 优先、drops 并存、`item` / `id` / count 和 properties 降级用例。
- [x] 按 `design.md` §2、§4–5 实现 block / fluid / drops 抽取、block 查询与相变文案，断言通用路径不重复提取 fluid 输出。
- [x] 断言 10 条 CTI 真实形状都能形成已解析结果，且没有 0 mB、虚构 1000 mB 或 ×0。
- [x] 重跑上述 `test_recipes.py`，同时检查 Ad Astra 与既有物品/流体/气体查询未回归。

## 3. CTI 真实数据验证

- [x] 在本任务 `research/` 编写可重复运行的只读审计脚本，扫描 `/home/guigui/mc/CTI0.46`。
- [x] 将线上 `items.db` 复制到临时目录，只在副本中重建配方表；不调用 RCON，不写服务端或线上数据库。
- [x] 在验证前后记录线上 `items.db` 的 SHA256 与 `mtime_ns` 并断言一致；检查审计脚本的服务端访问只有读取/ZipFile 路径，没有任何服务端写入调用。
- [x] 校验 7 条 Ad Astra conversion、10 条 AE2 entropy 的最终数量和 parsed 状态。
- [x] 通过真实 `recipe_query.search()` 验证 oil→fuel、water→oxygen、ice shard→cryo fuel、flowing water→snowball，以及 block→block、fluid→block、block→fluid 和 water→air。
- [x] 核对流体标签成员反查、raw JSON、比例文案和相变文案；保存简洁验证记录与真实统计。

## 4. 文档与全量质量门禁

- [x] 更新 README、`get_recipes` docstring 和 Recipe KB spec，使功能、限制、重建要求和验证证据与实现一致。
- [x] 检查 GLOSSARY 术语使用一致；不新增 ADR。
- [x] 清理本次运行产生且不属于交付物的临时文件，不触碰用户已有未提交内容。

```bash
PYTHONDONTWRITEBYTECODE=1 /home/guigui/code/AstrBot/.venv/bin/python -m compileall -q main.py kb/ tests/
PYTHONDONTWRITEBYTECODE=1 /home/guigui/code/AstrBot/.venv/bin/python -m unittest discover -s tests
/home/guigui/code/AstrBot/.venv/bin/ruff check --output-format=concise main.py kb/recipes.py kb/recipe_query.py
git -c core.whitespace=cr-at-eol diff --check
git diff --exit-code HEAD -- kb/store.py
```

Ruff 按项目既有基线判断：不得引入新增行告警，不为清零历史告警做无关重排。最终报告分别列出离线测试、CTI 临时库验证和 1.20.1 官方 JSON 契约验证，不混称为真机验证。

## 5. 审查与交付

- [x] Phase 2.2 按 PRD 验收标准和项目规范审查完整 diff；现实发现修复后复审。
- [x] 更新 Recipe KB spec 的验证记录，确认所有文档不再描述旧行为。
- [x] 保持 task 为待收尾状态，向用户报告改动、真实输出和剩余限制。
- [x] 不自动 commit、push、修改 GitHub issue 或归档任务；这些动作等待用户明确要求。
