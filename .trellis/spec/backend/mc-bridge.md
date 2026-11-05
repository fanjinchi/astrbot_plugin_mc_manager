# MC Chat Bridge Contract

> 交叉契约：游戏内聊天行 ↔ LogWatcher 解析 ↔ 转发判定 ↔ AstrBot 事件管线。
> 改动任一段都要同步其它段；这里记录的坑都来自真实实例回归（2026-11 游戏内 `#mc喊话` 只能报错不转发）。

## 1. Scope / Trigger

改以下任一项前先读本文件：

- `log_watcher.py` 的 `CHAT_PATTERN` / `_process_log_line`
- `main.py` 的 `_on_mc_chat` / `_strip_wake_prefix` / `_forward_to_bound_group` / `_send_fake_event`
- `main.py` 里 `mc_bridge_prefix`、`mc_message_prefix` 的读取与使用
- 任何 `@filter.command` 对 `_is_mc_fake_event` 的拒绝逻辑
- AstrBot 全局配置 `wake_prefix` 相关的行为假设

触发原因：一条游戏内聊天会被**双路消费**（转发到群 + 伪造事件进管线），而转发前缀默认与 QQ 侧命令同名，
两端规则不一致时会静默失效或回吐误导性报错。

## 2. Signatures

| 层 | 契约 | 位置 |
|---|---|---|
| 日志解析 | `CHAT_PATTERN = ^<(?P<player>[^>]+)>\s+(?P<message>.*)`，只认 vanilla 的 `<玩家> 内容` 行 | `log_watcher.py:72` |
| 分发 | `_process_log_line(log_line)` 先剥 `[Server thread/INFO]` 等前缀，聊天匹配放最后（最宽松） | `log_watcher.py:348` |
| 回调注册 | `set_chat_callback(cb)`，`cb: async (player: str, message: str)` | `log_watcher.py:175` |
| 聊天回调 | `_on_mc_chat(player, message)`：转发 + 提交伪造事件 | `main.py:184` |
| 前缀剥离 | `_strip_wake_prefix(message) -> str`：按 `wake_prefix` 列表剥一个前缀 | `main.py:209` |
| 转发 | `_forward_to_bound_group(text)`：`send_message(umo, f"{mc_message_prefix} {text}")` | `main.py:265` |
| 伪造事件 | `_send_fake_event(player, message)`：`GroupMessage`，`self_id=FAKE_EVENT_SELF_ID`，`is_wake=False` | `main.py:344` |
| 来源判定 | `_is_mc_fake_event(event)`：`event.get_self_id() == "astrbot_mc_plugin"` | `main.py:247` |
| 命令拒绝 | `_ignore_mc_fake_command(event, command) -> bool`：MC 伪造事件命中 QQ 命令时静默跳过 | `main.py:251` |
| 桥接命令 | `mc绑定` / `mc解绑` / `mc喊话` 三个 handler，权限判定前先调 `_ignore_mc_fake_command` | `main.py:846/898/924` |

## 3. Contracts

### 3.1 双路消费（一条聊天，两个消费者）

```
latest.log 行  <Steve> mc喊话 你好
      │ log_watcher._process_log_line
      ▼
_on_mc_chat("Steve", "mc喊话 你好")
      ├─(A) 转发路：按 mc_bridge_prefix 判定 → _forward_to_bound_group("<Steve> 你好")
      └─(B) 管线路：_send_fake_event(player, event_text) → AstrBot waking_check → 命令/LLM
```

- **(A) 转发路**只用于聊天桥，不依赖 AstrBot 的 `wake_prefix`。
- **(B) 管线路**走框架原生逻辑，会受 `wake_prefix`、命令过滤器、LLM 唤醒共同影响。
- 两路**不可互相假设**：A 成功不代表 B 不炸，B 命中命令也不代表 A 没转发。

### 3.2 前缀剥离规则（`_strip_wake_prefix`）

- 从 `self.context.get_config().get("wake_prefix", [])` 取列表，按顺序找到第一个匹配前缀并剥掉（`strip()` 后返回）。
- 只认**首部**前缀；不匹配或配置不可读时返回原文本（早期初始化/测试桩不得抛异常）。
- 与框架 `waking_check` 的剥离口径一致：`event.message_str = message_str[len(prefix):].strip()`。
- **为什么必须有**：`_on_mc_chat` 在事件管线**之前**执行，拿不到框架剥好的文本；而玩家按 QQ 群习惯打
  `#mc喊话 内容` 时，直接用原文匹配 `mc_bridge_prefix` 会失败。
- 空字符串前缀必须跳过（`if prefix and ...`），否则 `startswith("")` 恒真、剥离长度 0 造成语义混乱。

### 3.3 伪造事件文本的选择（`event_text`）

| 条件 | 转发 | 提交给管线的文本 | 原因 |
|---|---|---|---|
| `mc_bridge_prefix` 非空且剥前缀后 `startswith(prefix)` | `<玩家> 去掉前缀的内容` | **剥掉 wake_prefix 的文本** | 防止框架剥 `#` 后再命中同名 QQ 命令，也避免误唤醒 LLM |
| `mc_bridge_prefix` 非空但没匹配 | 不转发 | **原始文本** | 普通聊天要保留 `#唤醒词`，游戏内触发 LLM 的行为不能变 |
| `mc_bridge_prefix = ""`（全转发） | 剥前缀后的全文 | **原始文本** | 全转发也要保留唤醒能力 |

> 关键点：`event_text` 与 `forward_text` 是**两个独立决策**，不要合并成一个变量。

### 3.4 桥接命令对 MC 伪造事件的拒绝契约

`mc绑定` / `mc解绑` / `mc喊话` 在任何权限判定之前先调 `_ignore_mc_fake_command`：

- 命中（`FAKE_EVENT_SELF_ID`）时：**不回任何消息**、记一条 `logger.info`、调 `event.should_call_llm(True)` 禁止回落到 LLM，
  然后 `return`。
- 不命中时返回 `False`，命令继续走原有权限与业务逻辑。
- 为什么静默：游戏内聊天本来就该走 (A) 转发路，回「该命令只能在QQ群内使用」对玩家是误导；
  且这条伪造事件的 `unified_msg_origin` 指向绑定群，错误信息会砸到群里而不是玩家。
- 为什么必须 `should_call_llm(True)`：框架 `process_stage` 的回落条件是
  `not _has_send_oper and is_at_or_wake_command and not call_llm`；静默后事件没有发送操作且已被唤醒，
  不禁止就会把游戏内聊天送进 LLM。

### 3.5 群绑定是转发的前置条件

- `unified_group_umo` 为空时 `_forward_to_bound_group` 直接 return（不报错、不补日志）。
- `_send_fake_event` 的 `session_id` 优先取绑定群 UMO 的第三段，否则回退 `mc_server_chat`。
- 因此「游戏内喊话没反应」先查群绑定，再查 `mc_bridge_prefix` 与聊天行格式。

## 4. Validation & Error Matrix

配置：`wake_prefix=["#"]`，`mc_bridge_prefix="mc喊话"`，已绑定群。

| 游戏内输入 | 转发到群 | 管线文本 | 命中 QQ 命令 | 结果 |
|---|---|---|---|---|
| `mc喊话 你好` | `<Steve> 你好` | `mc喊话 你好` | 否（原文无唤醒前缀） | 正常转发 |
| `#mc喊话 你好` | `<Steve> 你好` | `mc喊话 你好` | 否（提交时已去前缀） | 正常转发 |
| `#今晚八点集合` | 无 | `#今晚八点集合` | 否 | 唤醒 LLM（保留原语义） |
| `普通聊天` | 无 | `普通聊天` | 否 | 仅进上下文 |
| `#mc绑定` | 无 | `#mc绑定` | 是（剥离后命中） | 静默忽略 + 禁止 LLM |
| `mc喊话`（空内容） | 无（`forward_text` 为空） | `mc喊话` | 否 | 不转发 |

异常/降级：

| 条件 | 行为 |
|---|---|
| `context.get_config()` 不可用（早期初始化、测试桩） | `_strip_wake_prefix` 返回原文，等价于修复前的旧行为 |
| 聊天行不是 `<Player> msg`（插件服自定义格式） | `CHAT_PATTERN` 不匹配，整条链路不触发 |
| 未绑定群 | 转发静默跳过，伪造事件仍进管线 |
| `context.send_message` 失败 | 记 `logger.warning/error`，不打断监听（QQ官方机器人有配额限制） |

## 5. Good/Base/Bad Cases

- **Good**：玩家在游戏内打 `#mc喊话 今晚八点集合`，群里收到 `[MC] <Steve> 今晚八点集合`，游戏内无报错、LLM 不插嘴。
- **Base**：玩家打 `mc喊话 今晚八点集合`（不带唤醒前缀），行为与 Good 一致。
- **Bad**：直接用 `message` 做前缀判定并原样提交伪造事件 —— 转发丢失 + 群里收到「❌ 该命令只能在QQ群内使用」。
- **Bad**：为了消掉报错把三个命令的拒绝改成静默，却没处理 `event_text` —— 转发恢复了，但 `is_wake` 仍为真，
  游戏内聊天会回落触发 LLM 并在群里冒出一条无关回复。
- **Bad**：全转发模式下也剥掉 `wake_prefix` 再提交 —— 游戏内 `#唤醒词` 再也唤不醒 LLM。

## 6. Tests Required

`tests/test_mc_bridge.py`（全部离线，stub 掉转发与伪造事件）：

- 转发判定：带前缀转发、无前缀不转发、空前缀全转发、带 `wake_prefix` 也能转发。
- 事件文本：bridge 消息提交**去前缀**文本；非 bridge 消息提交**原文**。
- 降级：无 `context` 配置时 `_strip_wake_prefix` 不抛异常并返回原文。

`tests/test_permission.py`：

- 三个桥接命令对 `FAKE_EVENT_SELF_ID` 事件：`results == []`、`rcon.calls == []`、`event.call_llm is True`。

断言要点：分别断言 `plugin.sent`（转发）与 `plugin.fake`（管线文本），**不要只断言其中一个**。

## 7. Wrong vs Correct

#### Wrong

```python
# 用原始聊天文本直接匹配前缀，并把原文提交进管线
forward_text = message
if self.mc_bridge_prefix:
    if not message.startswith(self.mc_bridge_prefix):
        forward_text = ""
    else:
        forward_text = message[len(self.mc_bridge_prefix):].strip()
if forward_text:
    await self._forward_to_bound_group(f"<{player}> {forward_text}")
await self._send_fake_event(player, message)

# 命令里回怼
if self._is_mc_fake_event(event):
    yield event.plain_result("❌ 该命令只能在QQ群内使用")
    return
```

#### Correct

```python
# 先对齐框架剥唤醒前缀，再判定转发；bridge 消息提交去前缀文本
bridge_text = self._strip_wake_prefix(message)
if self.mc_bridge_prefix and bridge_text.startswith(self.mc_bridge_prefix):
    forward_text = bridge_text[len(self.mc_bridge_prefix):].strip()
    event_text = bridge_text          # 不带 # 才不会被当成同名命令
else:
    forward_text = bridge_text if not self.mc_bridge_prefix else ""
    event_text = message              # 普通聊天保留 #，LLM 唤醒不变
if forward_text:
    await self._forward_to_bound_group(f"<{player}> {forward_text}")
await self._send_fake_event(player, event_text)

# 命令里静默跳过，并禁止回落 LLM
if self._ignore_mc_fake_command(event, "mc喊话"):
    return
```
