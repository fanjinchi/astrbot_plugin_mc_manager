"""MC玩家权限开关的离线回归：开关只放开 AI 工具，手动指令仍只认 admin_ids。

不验证真机 RCON，只锁定 is_admin / _check_permission 的两条判定口径
（AI 工具 allow_mc_player=True；插件手动指令 allow_mc_player=False），
以及 7 个手动指令 handler 与 3 个桥接指令的来源拒绝契约。
"""

import json
import os
import sys
import unittest

_PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(_PLUGIN_DIR))

from astrbot_plugin_mc_manager import main as plugin_main  # noqa: E402

FAKE_EVENT_SELF_ID = plugin_main.FAKE_EVENT_SELF_ID

# 手动管理指令 -> handler 方法名（开关打开后也必须继续只认 admin_ids）
_MANUAL_COMMANDS = {
    "test_log": "cmd_test_log_connection",
    "mc绑定": "cmd_bind_group",
    "mc解绑": "cmd_unbind_group",
    "mc_kb_rebuild": "cmd_kb_rebuild",
    "mc_kb_dump": "cmd_kb_dump",
    "mc_kb_status": "cmd_kb_status",
    "mc_kb_rcon_scan": "cmd_kb_rcon_scan",
}


class _FakeEvent:
    def __init__(self, sender, self_id="qq_platform_self", group_id=""):
        self._sender = sender
        self._self_id = self_id
        self._group_id = group_id
        self.results = []
        self.call_llm = False

    def get_sender_id(self):
        return self._sender

    def get_self_id(self):
        return self._self_id

    def get_group_id(self):
        return self._group_id

    def should_call_llm(self, call_llm):
        self.call_llm = call_llm

    def plain_result(self, text):
        self.results.append(text)
        return text


class _RecordingRcon:
    def __init__(self):
        self.calls = []

    async def execute_async(self, command):
        self.calls.append(command)
        return "ok"


def _make_plugin(admin_ids=(), mc_player_admin=False):
    """构造只带权限相关属性的插件实例（不连 RCON、不起日志监听）。"""
    plugin = plugin_main.MCManagerPlugin.__new__(plugin_main.MCManagerPlugin)
    plugin.admin_ids = set(admin_ids)
    plugin.enable_mc_player_admin = mc_player_admin
    plugin.kb = None
    plugin.rcon = _RecordingRcon()
    plugin.log_watcher = None
    plugin.unified_group_umo = ""
    return plugin


async def _collect(gen):
    return [item async for item in gen]


class IsAdminScopeTest(unittest.TestCase):
    def test_empty_admin_ids_allows_everyone_in_both_scopes(self):
        plugin = _make_plugin()
        for allow in (True, False):
            self.assertTrue(plugin.is_admin("mc_player_Steve", allow_mc_player=allow))
            self.assertTrue(plugin.is_admin("123456789", allow_mc_player=allow))

    def test_ai_tool_scope_allows_in_game_player_when_switch_on(self):
        plugin = _make_plugin(admin_ids={"123456789"}, mc_player_admin=True)
        self.assertTrue(plugin.is_admin("mc_player_Steve"))

    def test_ai_tool_scope_rejects_in_game_player_when_switch_off(self):
        plugin = _make_plugin(admin_ids={"123456789"})
        self.assertFalse(plugin.is_admin("mc_player_Steve"))

    def test_command_scope_rejects_in_game_player_even_when_switch_on(self):
        plugin = _make_plugin(admin_ids={"123456789"}, mc_player_admin=True)
        self.assertFalse(plugin.is_admin("mc_player_Steve", allow_mc_player=False))

    def test_command_scope_allows_player_listed_in_admin_ids(self):
        plugin = _make_plugin(admin_ids={"Steve"}, mc_player_admin=True)
        self.assertTrue(plugin.is_admin("mc_player_Steve", allow_mc_player=False))

    def test_ai_tool_scope_does_not_allow_qq_user(self):
        plugin = _make_plugin(admin_ids={"123456789"}, mc_player_admin=True)
        self.assertFalse(plugin.is_admin("999999999"))

    def test_prefix_boundary(self):
        plugin = _make_plugin(admin_ids={"123456789"}, mc_player_admin=True)
        self.assertFalse(plugin.is_admin("xmc_player_Steve"))
        self.assertFalse(plugin.is_admin("mc_system"))


class CheckPermissionScopeTest(unittest.TestCase):
    def test_ai_tool_scope_passes_in_game_player(self):
        plugin = _make_plugin(admin_ids={"123456789"}, mc_player_admin=True)
        self.assertEqual(
            plugin._check_permission(_FakeEvent("mc_player_Steve")), (True, "")
        )

    def test_command_scope_rejects_in_game_player(self):
        plugin = _make_plugin(admin_ids={"123456789"}, mc_player_admin=True)
        ok, error = plugin._check_permission(
            _FakeEvent("mc_player_Steve"), allow_mc_player=False
        )
        self.assertFalse(ok)
        self.assertIn("权限不足", error)

    def test_qq_user_rejected_in_both_scopes(self):
        plugin = _make_plugin(admin_ids={"123456789"}, mc_player_admin=True)
        self.assertFalse(plugin._check_permission(_FakeEvent("999999999"))[0])
        self.assertFalse(
            plugin._check_permission(_FakeEvent("999999999"), allow_mc_player=False)[0]
        )


class ManualCommandPermissionTest(unittest.IsolatedAsyncioTestCase):
    async def test_every_manual_command_rejects_in_game_player(self):
        """开关打开、玩家不在 admin_ids：7 个手动指令都必须回权限不足且不触达 RCON。"""
        for name, method_name in _MANUAL_COMMANDS.items():
            with self.subTest(command=name):
                plugin = _make_plugin(admin_ids={"999999"}, mc_player_admin=True)
                event = _FakeEvent("mc_player_Steve")
                await _collect(getattr(plugin, method_name)(event))
                self.assertEqual(len(event.results), 1)
                self.assertIn("权限不足", event.results[0])
                self.assertEqual(plugin.rcon.calls, [])

    async def test_bridge_commands_silently_ignore_mc_fake_event(self):
        """绑定/解绑/喊话在任何权限判定前忽略 MC 伪造事件，且不回执。

        游戏内聊天由 mc_bridge_prefix 转发；带唤醒前缀时框架剥掉 "#" 后会命中同名
        命令，此时回"只能在QQ群内使用"会误导玩家，因此只静默跳过。
        """
        for method_name in ("cmd_bind_group", "cmd_unbind_group", "cmd_shout_to_mc"):
            with self.subTest(method=method_name):
                plugin = _make_plugin(admin_ids={"999999"}, mc_player_admin=True)
                event = _FakeEvent("mc_player_Steve", self_id=FAKE_EVENT_SELF_ID)
                await _collect(getattr(plugin, method_name)(event))
                self.assertEqual(event.results, [])
                self.assertEqual(plugin.rcon.calls, [])
                self.assertTrue(event.call_llm)

    async def test_kb_status_allows_admin_player(self):
        plugin = _make_plugin(admin_ids={"Steve"}, mc_player_admin=True)
        event = _FakeEvent("mc_player_Steve")
        await _collect(plugin.cmd_kb_status(event))
        self.assertIn("物品知识库不可用", event.results[0])


class PermissionSwitchSchemaTest(unittest.TestCase):
    def test_schema_declares_bool_default_false(self):
        schema_path = os.path.join(_PLUGIN_DIR, "_conf_schema.json")
        with open(schema_path, encoding="utf-8") as f:
            schema = json.load(f)
        item = schema["enable_mc_player_admin"]
        self.assertEqual(item["type"], "bool")
        self.assertIs(item["default"], False)


if __name__ == "__main__":
    unittest.main()
