"""游戏内喊话到 QQ 群（mc_bridge_prefix 前缀转发）的离线回归：普通玩家即可用，无需权限。"""

import os
import sys
import unittest

_PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(_PLUGIN_DIR))

from astrbot_plugin_mc_manager import main as plugin_main  # noqa: E402


def _make_plugin(prefix="mc喊话"):
    plugin = plugin_main.MCManagerPlugin.__new__(plugin_main.MCManagerPlugin)
    plugin.mc_bridge_prefix = prefix
    plugin.sent = []

    async def _forward(text):
        plugin.sent.append(text)

    async def _no_fake_event(player, message):
        pass

    plugin._forward_to_bound_group = _forward
    plugin._send_fake_event = _no_fake_event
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


if __name__ == "__main__":
    unittest.main()
