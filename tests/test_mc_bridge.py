"""游戏内喊话到 QQ 群（mc_bridge_prefix 前缀转发）的离线回归：普通玩家即可用，无需权限。"""

import os
import sys
import unittest

_PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(_PLUGIN_DIR))

from astrbot_plugin_mc_manager import main as plugin_main  # noqa: E402


class _FakeConfig:
    def __init__(self, wake_prefix):
        self._data = {"wake_prefix": list(wake_prefix)}

    def get(self, key, default=None):
        return self._data.get(key, default)


class _FakeContext:
    def __init__(self, wake_prefix):
        self._config = _FakeConfig(wake_prefix)

    def get_config(self):
        return self._config


def _make_plugin(prefix="mc喊话", wake_prefix=()):
    plugin = plugin_main.MCManagerPlugin.__new__(plugin_main.MCManagerPlugin)
    plugin.mc_bridge_prefix = prefix
    plugin.context = _FakeContext(wake_prefix)
    plugin.sent = []
    plugin.fake = []

    async def _forward(text):
        plugin.sent.append(text)

    async def _record_fake_event(player, message):
        plugin.fake.append(message)

    plugin._forward_to_bound_group = _forward
    plugin._send_fake_event = _record_fake_event
    return plugin


class McBridgeForwardTest(unittest.IsolatedAsyncioTestCase):
    async def test_prefixed_player_chat_is_forwarded(self):
        plugin = _make_plugin()
        await plugin._on_mc_chat("Steve", "mc喊话 今晚八点集合")
        self.assertEqual(plugin.sent, ["<Steve> 今晚八点集合"])

    async def test_chat_without_prefix_is_not_forwarded(self):
        plugin = _make_plugin()
        await plugin._on_mc_chat("Steve", "今晚八点集合")
        self.assertEqual(plugin.sent, [])

    async def test_empty_prefix_forwards_everything(self):
        plugin = _make_plugin(prefix="")
        await plugin._on_mc_chat("Alex", "随便聊聊")
        self.assertEqual(plugin.sent, ["<Alex> 随便聊聊"])

    async def test_wake_prefixed_chat_is_forwarded(self):
        """玩家按 QQ 群习惯打 #mc喊话：剥掉 wake_prefix 后仍要转发到群。"""
        plugin = _make_plugin(wake_prefix=("#",))
        await plugin._on_mc_chat("Steve", "#mc喊话 今晚八点集合")
        self.assertEqual(plugin.sent, ["<Steve> 今晚八点集合"])

    async def test_wake_prefixed_bridge_chat_drops_prefix_for_llm_pipeline(self):
        """带转发前缀的消息提交剥掉 "#" 后的文本，避免被框架当成同名 QQ 命令。"""
        plugin = _make_plugin(wake_prefix=("#",))
        await plugin._on_mc_chat("Steve", "#mc喊话 今晚八点集合")
        self.assertEqual(plugin.fake, ["mc喊话 今晚八点集合"])

    async def test_wake_prefixed_non_bridge_chat_keeps_text_for_wakeup(self):
        """普通聊天保留原文，游戏内 "#唤醒词" 仍能触发 LLM。"""
        plugin = _make_plugin(wake_prefix=("#",))
        await plugin._on_mc_chat("Steve", "#今晚八点集合")
        self.assertEqual(plugin.sent, [])
        self.assertEqual(plugin.fake, ["#今晚八点集合"])

    def test_strip_wake_prefix_without_config_keeps_text(self):
        """拿不到框架配置（frame 早期 / 测试桩）时保持原文，不能抛异常。"""
        plugin = plugin_main.MCManagerPlugin.__new__(plugin_main.MCManagerPlugin)
        self.assertEqual(plugin._strip_wake_prefix("#mc喊话 你好"), "#mc喊话 你好")


if __name__ == "__main__":
    unittest.main()
