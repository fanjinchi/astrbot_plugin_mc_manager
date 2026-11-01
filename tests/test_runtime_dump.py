"""runtime dump 回执与物品 dump 目录忽略命令快照的离线回归。"""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import runtime_dump  # noqa: E402
from kb import builder  # noqa: E402


class FormatCountsTest(unittest.TestCase):
    def test_commands_are_reported_separately_from_item_total(self):
        text = runtime_dump._format_counts(
            {
                "counts": {
                    "item": 16043,
                    "block": 987,
                    "entity": 132,
                    "fluid": 24,
                    "commands": 812,
                },
                "duration_ms": 1446,
            }
        )
        self.assertIn("共 17186 条", text)
        self.assertIn("命令 812 条", text)
        self.assertIn("1.4s", text)

    def test_missing_item_kinds_do_not_break_formatting(self):
        text = runtime_dump._format_counts(
            {"counts": {"commands": 12}, "duration_ms": 230}
        )
        self.assertIn("无物品类别", text)
        self.assertIn("命令 12 条", text)
        self.assertIn("230ms", text)

    def test_parse_dump_summary_carries_commands_count(self):
        response = '[rd] DONE {"version":"3","duration_ms":900,"counts":{"item":5,"commands":2},"failed":[]}'
        summary = runtime_dump._parse_dump_summary(response)
        self.assertEqual(summary["counts"]["commands"], 2)


class _FakeRCON:
    def __init__(self, responses=()):
        self.responses = list(responses)
        self.calls = []

    async def execute_async(self, command, timeout=None):
        self.calls.append(command)
        if not self.responses:
            raise AssertionError(f"unexpected RCON command: {command}")
        return self.responses.pop(0)


class RuntimeDumpRunnerTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.server = self.tmp / "server"
        self.target = self.server / "kubejs" / "server_scripts" / "runtime_dump.js"
        self.target.parent.mkdir(parents=True)
        self.script = Path(runtime_dump._ASSET_SCRIPT).read_text(encoding="utf-8")

    async def test_first_deploy_waits_for_restart_without_running_dump(self):
        rcon = _FakeRCON()
        rebuild_calls = []

        result = await runtime_dump.RuntimeDumpRunner(str(self.server), rcon).run(
            lambda: rebuild_calls.append("rebuild")
        )

        self.assertEqual(rcon.calls, [])
        self.assertEqual(rebuild_calls, [])
        self.assertEqual(self.target.read_text(encoding="utf-8"), self.script)
        self.assertIn("重启服务器", result)
        self.assertIn("/mc_kb_dump", result)
        self.assertIn("副作用", result)

    async def test_script_update_waits_for_restart_without_running_dump(self):
        self.target.write_text("// old script\n", encoding="utf-8")
        rcon = _FakeRCON()
        rebuild_calls = []

        result = await runtime_dump.RuntimeDumpRunner(str(self.server), rcon).run(
            lambda: rebuild_calls.append("rebuild")
        )

        self.assertEqual(rcon.calls, [])
        self.assertEqual(rebuild_calls, [])
        self.assertEqual(self.target.read_text(encoding="utf-8"), self.script)
        self.assertIn("重启服务器", result)

    async def test_old_loaded_script_done_does_not_rebuild(self):
        self.target.write_text(self.script, encoding="utf-8")
        rcon = _FakeRCON(['[rd] DONE {"version":"2","counts":{"item":5},"failed":[]}'])
        rebuild_calls = []

        result = await runtime_dump.RuntimeDumpRunner(str(self.server), rcon).run(
            lambda: rebuild_calls.append("rebuild") or "重建完成"
        )

        self.assertEqual(rcon.calls, ["researchdump"])
        self.assertEqual(rebuild_calls, [])
        self.assertIn("版本", result)
        self.assertIn("重启服务器", result)

    async def test_done_without_version_does_not_rebuild(self):
        self.target.write_text(self.script, encoding="utf-8")
        rcon = _FakeRCON(['[rd] DONE {"counts":{"item":5},"failed":[]}'])
        rebuild_calls = []

        result = await runtime_dump.RuntimeDumpRunner(str(self.server), rcon).run(
            lambda: rebuild_calls.append("rebuild") or "重建完成"
        )

        self.assertEqual(rcon.calls, ["researchdump"])
        self.assertEqual(rebuild_calls, [])
        self.assertIn("未知", result)
        self.assertIn("重启服务器", result)

    async def test_matching_loaded_version_runs_dump_and_rebuilds_once(self):
        self.target.write_text(self.script, encoding="utf-8")
        rcon = _FakeRCON(['[rd] DONE {"version":"4","counts":{"item":5},"failed":[]}'])
        rebuild_calls = []

        result = await runtime_dump.RuntimeDumpRunner(str(self.server), rcon).run(
            lambda: rebuild_calls.append("rebuild") or "重建完成"
        )

        self.assertEqual(rcon.calls, ["researchdump"])
        self.assertEqual(rebuild_calls, ["rebuild"])
        self.assertIn("运行时 dump 完成", result)
        self.assertIn("重建完成", result)

    async def test_unknown_command_retry_exhaustion_returns_restart_guide(self):
        self.target.write_text(self.script, encoding="utf-8")
        attempts = runtime_dump.UNKNOWN_RETRY_TIMES + 1
        rcon = _FakeRCON(["Unknown command"] * attempts)
        rebuild_calls = []

        with mock.patch.object(
            runtime_dump.asyncio, "sleep", new=mock.AsyncMock()
        ) as sleep:
            result = await runtime_dump.RuntimeDumpRunner(str(self.server), rcon).run(
                lambda: rebuild_calls.append("rebuild") or "重建完成"
            )

        self.assertEqual(rcon.calls, ["researchdump"] * attempts)
        self.assertEqual(rebuild_calls, [])
        self.assertEqual(sleep.await_count, runtime_dump.UNKNOWN_RETRY_TIMES)
        self.assertIn("重启服务器后重新执行 /mc_kb_dump", result)
        self.assertIn("副作用", result)
        self.assertNotIn("/reload 后等待", result)


class LoadRuntimeDumpsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.server = self.tmp / "server"
        self.data = self.tmp / "data"
        self.dump_dir = self.server / "runtime_dump"
        self.dump_dir.mkdir(parents=True)

    def _write(self, name, payload):
        with (self.dump_dir / name).open("w", encoding="utf-8") as fh:
            json.dump(payload, fh)

    def test_commands_snapshot_is_not_counted_as_item_dump(self):
        self._write(
            "commands.json",
            {
                "kind": "commands",
                "schema_version": 1,
                "producer": "kubejs",
                "count": 1,
                "entries": [{"name": "wine", "syntax": "wine info"}],
            },
        )
        rows, warnings = {}, []
        info = builder._load_runtime_dumps(self.server, self.data, rows, warnings)
        self.assertEqual(info["files"], 0)
        self.assertEqual(rows, {})
        self.assertEqual(warnings, [])

    def test_zero_byte_commands_file_does_not_warn(self):
        (self.dump_dir / "commands.json").touch()
        rows, warnings = {}, []
        info = builder._load_runtime_dumps(self.server, self.data, rows, warnings)
        self.assertEqual(info["files"], 0)
        self.assertEqual(warnings, [])

    def test_item_dump_still_loads_next_to_commands(self):
        self._write(
            "commands.json",
            {
                "kind": "commands",
                "schema_version": 1,
                "producer": "kubejs",
                "count": 1,
                "entries": [{"name": "wine", "syntax": "wine info"}],
            },
        )
        self._write(
            "item.json",
            {
                "kind": "item",
                "count": 1,
                "entries": [
                    {
                        "kind": "item",
                        "id": "ResourceKey[minecraft:item / minecraft:stone]",
                        "tkey": "",
                        "resolved": "石头",
                    }
                ],
            },
        )
        rows, warnings = {}, []
        info = builder._load_runtime_dumps(self.server, self.data, rows, warnings)
        self.assertEqual(info["files"], 1)
        self.assertIn("minecraft:stone", rows)
        self.assertNotIn("wine", rows)
        self.assertEqual(warnings, [])


if __name__ == "__main__":
    unittest.main()
