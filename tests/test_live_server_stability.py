"""Stability, port-hardening, CPU-spin regression, and live preview tests for OPLiveSyncServer."""

from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

import ontouml_bridge.live_client as live_client
from ontouml_bridge.converter import find_openponk_runtime
from ontouml_bridge.live_client import (
    LiveServerError,
    add_class as live_add_class,
    delete_element as live_delete_element,
    get_status as live_get_status,
    is_live_available,
)
from ontouml_bridge.mcp_server import OntoUMLMCPServer

TESTS_DIR = Path(__file__).resolve().parent
WORKSPACE_ROOT = TESTS_DIR.parent.parent
KOM_ZIP = WORKSPACE_ROOT / "Semestrální práce KOM.zip"


def _alloc_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _find_runtime():
    rt = find_openponk_runtime()
    if rt:
        return rt
    base = WORKSPACE_ROOT / "openponk-class-editor-linux"
    pbin = base / "pharo" / "bin" / "pharo"
    pimg = base / "image" / "openponk-class-editor.image"
    if pbin.is_file() and pimg.is_file():
        return (str(pbin), str(pimg))
    return None


def _terminate_process(proc: subprocess.Popen) -> None:
    if sys.platform != "win32":
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            proc.wait(timeout=3)
        except Exception:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except Exception:
                pass
    else:
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
    for stream in (proc.stdout, proc.stderr):
        if stream:
            stream.close()


def _read_linux_proc_ticks(pid: int) -> int:
    stat_text = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
    rparen = stat_text.rfind(")")
    fields = stat_text[rparen + 2:].split()
    # fields[0] is state (field 3 in proc(5)); utime=field 14 -> idx 11, stime=field 15 -> idx 12
    return int(fields[11]) + int(fields[12])


class TestLiveServerStability(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        rt = _find_runtime()
        self.assertIsNotNone(rt, "OpenPonk Pharo runtime must be available")
        self.pharo_bin, self.image_path = rt

    def tearDown(self):
        self.tmp.cleanup()

    def test_01_clean_image_has_no_running_livesync_or_znserver(self):
        env = os.environ.copy()
        env["OPENPONK_LIVESYNC_AUTOSTART"] = "0"
        res = subprocess.run(
            [
                self.pharo_bin,
                "--headless",
                self.image_path,
                "eval",
                "{ OPLiveSyncServer isRunning. ZnServer allSubInstances size }",
            ],
            capture_output=True,
            text=True,
            timeout=20,
            env=env,
        )
        self.assertEqual(res.returncode, 0, f"Pharo eval failed: {res.stderr}\n{res.stdout}")
        self.assertIn("#(false 0)", res.stdout)

    def test_02_port_lock_no_cpu_spin_regression(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as blocker:
            blocker.bind(("127.0.0.1", 0))
            blocker.listen(5)
            blocked_port = int(blocker.getsockname()[1])

            env = os.environ.copy()
            env["OPENPONK_LIVESYNC_AUTOSTART"] = "1"
            env["OPENPONK_LIVESYNC_PORT"] = str(blocked_port)

            kwargs = {"preexec_fn": os.setsid} if sys.platform != "win32" else {}
            proc = subprocess.Popen(
                [
                    self.pharo_bin,
                    "--headless",
                    self.image_path,
                    "eval",
                    "--no-quit",
                    "[ true ] whileTrue: [ 500 milliSeconds wait ].",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                **kwargs,
            )
            try:
                time.sleep(0.5)
                self.assertIsNone(proc.poll(), "Pharo process crashed on port conflict")

                if sys.platform.startswith("linux"):
                    clk_tck = os.sysconf(os.sysconf_names["SC_CLK_TCK"])
                    t0_wall = time.monotonic()
                    t0_ticks = _read_linux_proc_ticks(proc.pid)
                    time.sleep(2.0)
                    t1_wall = time.monotonic()
                    t1_ticks = _read_linux_proc_ticks(proc.pid)
                    cpu_pct = ((t1_ticks - t0_ticks) / clk_tck) / (t1_wall - t0_wall) * 100.0
                    print(f"[CPU_SPIN_CHECK] port={blocked_port} cpu={cpu_pct:.2f}%")
                    self.assertLess(cpu_pct, 10.0, f"CPU spin detected on port conflict: {cpu_pct:.2f}%")
                    self.assertIsNone(proc.poll(), "Pharo process died during monitoring window")
                else:
                    time.sleep(2.0)
                    self.assertIsNone(proc.poll())
            finally:
                _terminate_process(proc)

    def test_03_rapid_start_stop_five_times_same_port(self):
        port = _alloc_free_port()
        ctrl_dir = self.tmp_path / "rapid_ctrl"
        ctrl_dir.mkdir(parents=True, exist_ok=True)
        ctrl_dir_st = str(ctrl_dir).replace("'", "''")

        st_script = f"""
| model proj wb dir cycle |
model := OPUMLPackage new name: 'RapidTest'.
proj := OPProject named: 'RapidProj'.
proj addModel: model.
wb := OPWorkbench new.
wb openProject: proj.
dir := '{ctrl_dir_st}' asFileReference.
1 to: 5 do: [ :i |
    | stopFlag readyFlag |
    OPLiveSyncServer startOn: {port}.
    readyFlag := dir / ('ready_' , i asString , '.flag').
    readyFlag writeStreamDo: [ :s | s nextPutAll: 'ok' ].
    stopFlag := dir / ('stop_' , i asString , '.flag').
    [ stopFlag exists ] whileFalse: [ 20 milliSeconds wait ].
    OPLiveSyncServer stop ].
(dir / 'done.flag') writeStreamDo: [ :s | s nextPutAll: 'done' ].
[ true ] whileTrue: [ 500 milliSeconds wait ].
"""
        env = os.environ.copy()
        env["OPENPONK_LIVESYNC_AUTOSTART"] = "0"
        kwargs = {"preexec_fn": os.setsid} if sys.platform != "win32" else {}
        proc = subprocess.Popen(
            [self.pharo_bin, "--headless", self.image_path, "eval", "--no-quit", st_script],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            **kwargs,
        )
        try:
            for i in range(1, 6):
                ready_flag = ctrl_dir / f"ready_{i}.flag"
                deadline = time.time() + 15.0
                while time.time() < deadline and not ready_flag.exists():
                    time.sleep(0.05)
                self.assertTrue(ready_flag.exists(), f"Cycle {i} failed to start on port {port}")

                st = live_get_status(port=port, timeout=2.0)
                self.assertEqual(st.get("status"), "ok")
                self.assertEqual(st.get("port"), port)

                cls_res = live_add_class(f"RapidClass_{i}", "Kind", port=port, timeout=2.0)
                self.assertEqual(cls_res.get("status"), "ok")
                self.assertEqual(cls_res.get("name"), f"RapidClass_{i}")

                (ctrl_dir / f"stop_{i}.flag").write_text("stop", encoding="utf-8")

            done_flag = ctrl_dir / "done.flag"
            deadline = time.time() + 10.0
            while time.time() < deadline and not done_flag.exists():
                time.sleep(0.05)
            self.assertTrue(done_flag.exists(), "Rapid start/stop loop did not complete cleanly")
        finally:
            _terminate_process(proc)

    def test_04_live_preview_and_real_complex_opp_workflow(self):
        self.assertTrue(KOM_ZIP.is_file(), f"Missing KOM zip: {KOM_ZIP}")
        extracted_opp = self.tmp_path / "Obchod_s_otroky.opp"
        with zipfile.ZipFile(KOM_ZIP, "r") as zf:
            ontouml_entries = [
                n for n in zf.namelist() if n.endswith(".opp") and "UML" not in n
            ]
            self.assertGreaterEqual(len(ontouml_entries), 1)
            extracted_opp.write_bytes(zf.read(ontouml_entries[0]))

        port = _alloc_free_port()
        st_script = f"""
| model proj wb |
model := OPUMLPackage new name: 'LiveInit'.
proj := OPProject named: 'LiveInitProj'.
proj addModel: model.
wb := OPWorkbench new.
wb openProject: proj.
OPLiveSyncServer startOn: {port}.
[ true ] whileTrue: [ 1 second wait ].
"""
        env = os.environ.copy()
        env["OPENPONK_LIVESYNC_AUTOSTART"] = "0"
        kwargs = {"preexec_fn": os.setsid} if sys.platform != "win32" else {}
        proc = subprocess.Popen(
            [self.pharo_bin, "--headless", self.image_path, "eval", "--no-quit", st_script],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            **kwargs,
        )
        orig_port = live_client.DEFAULT_PORT
        live_client.DEFAULT_PORT = port
        live_client.clear_live_status_cache()

        try:
            deadline = time.time() + 25.0
            while time.time() < deadline:
                if is_live_available(port=port, timeout=0.5, max_age=0.0):
                    break
                time.sleep(0.3)
            self.assertTrue(is_live_available(port=port, timeout=0.5, max_age=0.0))

            mcp = OntoUMLMCPServer()

            def call(name: str, args: dict) -> dict:
                resp = mcp.handle_tool_call(1, name, args)
                self.assertIn("result", resp, f"Unexpected JSON-RPC error for {name}: {resp}")
                return resp["result"]

            # 1. load_into_live with real complex .opp from KOM zip
            res_load = call("load_into_live", {"code_or_path": str(extracted_opp), "layout": True})
            self.assertFalse(res_load.get("isError", False), res_load)
            self.assertIn("Loaded model", res_load["content"][0]["text"])

            # 2. get_live_model
            res_model = call("get_live_model", {"format": "dsl"})
            self.assertFalse(res_model.get("isError", False))
            self.assertIn("Obchod s otroky", res_model["content"][0]["text"])

            # 3. verify_model (combined) & detect_antipatterns (combined)
            res_ver = call("verify_model", {"model_code_or_path": "live", "engine": "combined"})
            self.assertFalse(res_ver.get("isError", False))
            self.assertIn("engine=combined", res_ver["content"][0]["text"])

            res_ap = call("detect_antipatterns", {"model_code_or_path": "live", "engine": "combined"})
            self.assertFalse(res_ap.get("isError", False))
            self.assertIn("engine=combined", res_ap["content"][0]["text"])

            # 4. layout_live_diagram & export_live_preview (valid PNG)
            res_layout = call("layout_live_diagram", {})
            self.assertFalse(res_layout.get("isError", False))

            png_path = self.tmp_path / "live_preview.png"
            res_png = call("export_live_preview", {"output_path": str(png_path), "zoom": 1.0})
            self.assertFalse(res_png.get("isError", False), res_png)
            self.assertTrue(png_path.is_file())
            png_bytes = png_path.read_bytes()
            self.assertTrue(png_bytes.startswith(b"\x89PNG"), "Exported file is not a valid PNG")

            # 5. Live authoring CRUD: add_class, update_class, add_association, add_generalization_set, remove_element
            self.assertFalse(call("add_class", {
                "name": "LiveTempKind",
                "stereotype": "Kind",
                "attributes": ["code: String"],
                "live": True,
            }).get("isError", False))

            self.assertFalse(call("add_class", {
                "name": "LiveTempPhaseA",
                "stereotype": "Phase",
                "extends": "LiveTempKind",
                "live": True,
            }).get("isError", False))

            self.assertFalse(call("add_class", {
                "name": "LiveTempPhaseB",
                "stereotype": "Phase",
                "extends": "LiveTempKind",
                "live": True,
            }).get("isError", False))

            self.assertFalse(call("update_class", {
                "name": "LiveTempKind",
                "attributes": ["status: String"],
                "replace_attributes": False,
                "live": True,
            }).get("isError", False))

            self.assertFalse(call("add_generalization_set", {
                "name": "LiveTempGS",
                "general_classifier": "LiveTempKind",
                "specific_classifiers": ["LiveTempPhaseA", "LiveTempPhaseB"],
                "is_disjoint": True,
                "is_complete": True,
                "live": True,
            }).get("isError", False))

            self.assertFalse(call("add_association", {
                "name": "liveTempAssoc",
                "stereotype": "DomainFormal",
                "from_class": "LiveTempPhaseA",
                "to_class": "LiveTempPhaseB",
                "from_multiplicity": "1..1",
                "to_multiplicity": "1..1",
                "live": True,
            }).get("isError", False))

            self.assertFalse(call("remove_element", {
                "name": "liveTempAssoc",
                "kind": "association",
                "live": True,
            }).get("isError", False))

            self.assertFalse(call("remove_element", {
                "name": "LiveTempGS",
                "kind": "generalization_set",
                "live": True,
            }).get("isError", False))

            # 6. Invalid live requests must raise LiveServerError & return isError=True
            with self.assertRaises(LiveServerError):
                live_delete_element(name="NonExistentClassXYZ", kind="class", port=port)

            err_res = call("remove_element", {
                "name": "NonExistentClassXYZ",
                "kind": "class",
                "live": True,
            })
            self.assertTrue(err_res.get("isError", False))
        finally:
            live_client.DEFAULT_PORT = orig_port
            live_client.clear_live_status_cache()
            _terminate_process(proc)


if __name__ == "__main__":
    unittest.main()
