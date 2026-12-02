"""End-to-end stdio JSON-RPC 2.0 protocol tests for ontouml_bridge.mcp_server."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
SRC_DIR = TESTS_DIR.parent / "src"
FIXTURES_DIR = TESTS_DIR / "fixtures"


class _MCPStdioClient:
    def __init__(self, env: dict[str, str]):
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "ontouml_bridge.mcp_server"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env=env,
        )

    def send_raw(self, payload: dict) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()

    def request(self, req_id, method: str, params: dict | None = None) -> dict:
        msg: dict = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            msg["params"] = params
        self.send_raw(msg)
        assert self.proc.stdout is not None
        line = self.proc.stdout.readline()
        if not line:
            stderr_out = self.proc.stderr.read() if self.proc.stderr else ""
            raise RuntimeError(f"MCP server closed stdout unexpectedly. stderr={stderr_out}")
        return json.loads(line)

    def close(self) -> tuple[int, str]:
        if self.proc.stdin:
            self.proc.stdin.close()
        rc = self.proc.wait(timeout=5)
        stderr_out = self.proc.stderr.read() if self.proc.stderr else ""
        if self.proc.stdout:
            self.proc.stdout.close()
        if self.proc.stderr:
            self.proc.stderr.close()
        return rc, stderr_out


class TestMCPProtocol(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _make_env(self, debug_log: str | None = None) -> dict[str, str]:
        env = os.environ.copy()
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{SRC_DIR}{os.pathsep}{existing_pp}" if existing_pp else str(SRC_DIR)
        if debug_log is not None:
            env["ONTOUML_MCP_DEBUG_LOG"] = debug_log
        else:
            env.pop("ONTOUML_MCP_DEBUG_LOG", None)
        return env

    def test_full_jsonrpc_stdio_protocol_and_no_default_tmp_log(self):
        default_tmp_log = Path(tempfile.gettempdir()) / "ontouml_mcp_traffic.log"
        preexisting_mtime = default_tmp_log.stat().st_mtime if default_tmp_log.exists() else None

        client = _MCPStdioClient(self._make_env())
        try:
            # 1. initialize
            init_resp = client.request(
                1,
                "initialize",
                {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "test"}},
            )
            self.assertEqual(init_resp["id"], 1)
            self.assertEqual(init_resp["result"]["serverInfo"]["name"], "ontouml-mcp")
            self.assertEqual(init_resp["result"]["protocolVersion"], "2024-11-05")

            # 2. notifications/initialized MUST produce strictly NO response before ping
            client.send_raw({"jsonrpc": "2.0", "method": "notifications/initialized"})

            # 3. ping -> immediate response with id=2 (proves notifications/initialized emitted nothing)
            ping_resp = client.request(2, "ping", {})
            self.assertEqual(ping_resp, {"jsonrpc": "2.0", "id": 2, "result": {}})

            # 4. tools/list -> exactly 21 tools
            tools_resp = client.request(3, "tools/list", {})
            tools = tools_resp["result"]["tools"]
            self.assertEqual(len(tools), 21)
            tool_names = {t["name"] for t in tools}
            self.assertIn("serialize_project", tool_names)
            self.assertIn("deserialize_project", tool_names)
            self.assertIn("detect_antipatterns", tool_names)

            # 5. prompts/list & prompts/get (including extended anti-patterns)
            plist = client.request(4, "prompts/list", {})
            pnames = {p["name"] for p in plist["result"]["prompts"]}
            self.assertEqual(pnames, {"ontouml_rules", "stereotype_guide", "antipattern_advisor"})

            pget_rules = client.request(5, "prompts/get", {"name": "ontouml_rules", "arguments": {}})
            self.assertIn("OntoUML", pget_rules["result"]["messages"][0]["content"]["text"])

            pget_ap = client.request(
                6, "prompts/get", {"name": "antipattern_advisor", "arguments": {"code": "WholeOver"}}
            )
            self.assertIn("WholeOver", pget_ap["result"]["messages"][0]["content"]["text"])

            pget_all_ap = client.request(
                7, "prompts/get", {"name": "antipattern_advisor", "arguments": {}}
            )
            all_ap_text = pget_all_ap["result"]["messages"][0]["content"]["text"]
            for code in ("BinOver", "GSRig", "HomoFunc", "ImpAbs", "PartOver", "RelComp", "WholeOver", "MereologicalCycle"):
                self.assertIn(code, all_ap_text)

            # 6. list_antipatterns (22 entries) & get_antipattern_info
            ap_list_resp = client.request(
                8, "tools/call", {"name": "list_antipatterns", "arguments": {}}
            )
            ap_list = json.loads(ap_list_resp["result"]["content"][0]["text"])
            self.assertEqual(len(ap_list), 22)

            ap_info_resp = client.request(
                9, "tools/call", {"name": "get_antipattern_info", "arguments": {"code": "RelRig"}}
            )
            self.assertIn("RelRig", ap_info_resp["result"]["content"][0]["text"])

            # 7. list_stereotypes & get_stereotype_info
            st_list_resp = client.request(
                10, "tools/call", {"name": "list_stereotypes", "arguments": {}}
            )
            st_list = json.loads(st_list_resp["result"]["content"][0]["text"])
            self.assertGreaterEqual(len(st_list), 24)

            st_info_resp = client.request(
                11, "tools/call", {"name": "get_stereotype_info", "arguments": {"stereotype": "Relator"}}
            )
            self.assertIn("Relator", st_info_resp["result"]["content"][0]["text"])

            # 8. serialize_project & deserialize_project
            ser_resp = client.request(
                12,
                "tools/call",
                {
                    "name": "serialize_project",
                    "arguments": {
                        "opp_path": str(FIXTURES_DIR / "activity_05.opp"),
                        "include_layout": True,
                        "include_issues": True,
                    },
                },
            )
            self.assertFalse(ser_resp["result"].get("isError", False))
            dsl_code = ser_resp["result"]["content"][0]["text"]
            self.assertIn('package "activity 5"', dsl_code)

            out_opp = self.tmp_path / "mcp_compiled.opp"
            des_resp = client.request(
                13,
                "tools/call",
                {
                    "name": "deserialize_project",
                    "arguments": {"code": dsl_code, "output_opp_path": str(out_opp)},
                },
            )
            self.assertFalse(des_resp["result"].get("isError", False))
            self.assertTrue(out_opp.is_file())

            # 9. Error handling: isError=True on bad tool input, -32601 on unknown method/tool
            bad_tool_resp = client.request(
                14,
                "tools/call",
                {
                    "name": "serialize_project",
                    "arguments": {"opp_path": str(self.tmp_path / "does_not_exist.opp")},
                },
            )
            self.assertTrue(bad_tool_resp["result"]["isError"])

            unk_tool_resp = client.request(
                15, "tools/call", {"name": "nonexistent_tool", "arguments": {}}
            )
            self.assertEqual(unk_tool_resp["error"]["code"], -32601)

            unk_method_resp = client.request(16, "unknown/method", {})
            self.assertEqual(unk_method_resp["error"]["code"], -32601)
        finally:
            rc, stderr_out = client.close()

        self.assertEqual(rc, 0, f"Server exited with {rc}: {stderr_out}")
        if preexisting_mtime is None:
            self.assertFalse(
                default_tmp_log.exists(),
                "ontouml_mcp_traffic.log must NOT be created unless ONTOUML_MCP_DEBUG_LOG is set",
            )
        else:
            self.assertEqual(default_tmp_log.stat().st_mtime, preexisting_mtime)

    def test_explicit_debug_log_env_var(self):
        custom_log = self.tmp_path / "custom_traffic.log"
        client = _MCPStdioClient(self._make_env(debug_log=str(custom_log)))
        try:
            resp = client.request(1, "ping", {})
            self.assertEqual(resp["result"], {})
        finally:
            rc, _ = client.close()
        self.assertEqual(rc, 0)
        self.assertTrue(custom_log.is_file())
        content = custom_log.read_text(encoding="utf-8")
        self.assertIn("RECV:", content)
        self.assertIn("SEND:", content)


if __name__ == "__main__":
    unittest.main()
