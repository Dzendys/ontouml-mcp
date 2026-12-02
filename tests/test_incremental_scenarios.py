"""Progressive offline and live OpenPonk incremental modeling scenarios via MCP JSON-RPC."""

from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import ontouml_bridge.live_client as live_client
from ontouml_bridge.converter import find_openponk_runtime, load_opp
from ontouml_bridge.live_client import is_live_available
from ontouml_bridge.mcp_server import OntoUMLMCPServer

TESTS_DIR = Path(__file__).resolve().parent
WORKSPACE_ROOT = TESTS_DIR.parent.parent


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


class TestIncrementalScenarios(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.mcp = OntoUMLMCPServer()
        self._req_id = 0

    def tearDown(self):
        self.tmp.cleanup()

    def _call(self, tool_name: str, arguments: dict) -> str:
        self._req_id += 1
        resp = self.mcp.handle_message({
            "jsonrpc": "2.0",
            "id": self._req_id,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        })
        self.assertIsNotNone(resp)
        self.assertNotIn("error", resp, f"{tool_name} JSON-RPC error: {resp}")
        res = resp["result"]
        self.assertFalse(res.get("isError", False), f"{tool_name} tool error: {res}")
        return res["content"][0]["text"]

    def _run_progressive_scenario(self, target_ref: str, live_mode: bool) -> None:
        base = {"model_code_or_path": target_ref, "live": live_mode}
        ver_engine = "combined" if live_mode else "python"

        def verify_text() -> str:
            return self._call(
                "verify_model",
                {"model_code_or_path": target_ref, "engine": ver_engine},
            )

        def ap_text() -> str:
            return self._call(
                "detect_antipatterns",
                {"model_code_or_path": target_ref, "engine": ver_engine},
            )

        # 1. Start with clean Kind classes -> 0 issues
        for k, attrs in [
            ("Person", ["name: String"]),
            ("Org", ["orgName: String"]),
            ("Car", ["vin: String"]),
            ("Wheel", []),
            ("Engine", ["hp: Integer"]),
            ("Tree", []),
            ("Rock", []),
            ("Office", ["room: String"]),
            ("Machine", []),
        ]:
            self._call("add_class", {"name": k, "stereotype": "Kind", "attributes": attrs, **base})

        self.assertIn("Total issues detected: 0", verify_text())

        # 2. Introduce UndefPhase + MissingPhasePartition
        self._call("add_class", {"name": "Active", "stereotype": "Phase", "extends": "Machine", **base})
        self._call("add_class", {"name": "Idle", "stereotype": "Phase", "extends": "Machine", **base})
        v2 = verify_text()
        self.assertIn("MissingPhasePartition", v2)
        self.assertIn("UndefPhase", v2)

        # Fix MissingPhasePartition + UndefPhase
        self._call("add_generalization_set", {
            "name": "MachineStateGS",
            "general_classifier": "Machine",
            "specific_classifiers": ["Active", "Idle"],
            "is_disjoint": True,
            "is_complete": True,
            **base,
        })
        self._call("update_class", {"name": "Machine", "attributes": ["state: String"], **base})
        v2_fix = verify_text()
        self.assertNotIn("MissingPhasePartition", v2_fix)
        self.assertNotIn("UndefPhase", v2_fix)

        # 3. Introduce DepPhase
        self._call("add_class", {"name": "MonitorRel", "stereotype": "Relator", **base})
        self._call("add_association", {
            "name": "monitors",
            "stereotype": "Mediation",
            "from_class": "MonitorRel",
            "to_class": "Active",
            "from_multiplicity": "0..1",
            "to_multiplicity": "2..2",
            **base,
        })
        self.assertIn("DepPhase", ap_text())
        # Fix DepPhase
        self._call("remove_element", {"name": "monitors", "kind": "association", **base})
        self._call("remove_element", {"name": "MonitorRel", "kind": "class", **base})
        self.assertNotIn("DepPhase", ap_text())

        # 4. Introduce FreeRole, RelRig, RepRel
        self._call("add_class", {"name": "Employee", "stereotype": "Role", "extends": "Person", **base})
        self.assertIn("FreeRole", ap_text())

        self._call("add_class", {"name": "Employment", "stereotype": "Relator", **base})
        self._call("add_association", {
            "name": "empRig",
            "stereotype": "Mediation",
            "from_class": "Employment",
            "to_class": "Person",
            "from_multiplicity": "0..*",
            "to_multiplicity": "1..1",
            **base,
        })
        self.assertIn("RelRig", ap_text())

        self._call("add_association", {
            "name": "empRole",
            "stereotype": "Mediation",
            "from_class": "Employment",
            "to_class": "Employee",
            "from_multiplicity": "0..*",
            "to_multiplicity": "1..1",
            **base,
        })
        ap4 = ap_text()
        self.assertIn("RepRel", ap4)
        self.assertIn("RelRig", ap4)

        # Fix RelRig, FreeRole, RepRel
        self._call("remove_element", {"name": "empRig", "kind": "association", **base})
        self._call("remove_element", {"name": "empRole", "kind": "association", **base})
        self._call("add_association", {
            "name": "empRole",
            "stereotype": "Mediation",
            "from_class": "Employment",
            "to_class": "Employee",
            "from_multiplicity": "1..*",
            "to_multiplicity": "1..1",
            **base,
        })
        self._call("add_class", {"name": "Employer", "stereotype": "Role", "extends": "Org", **base})
        self._call("add_association", {
            "name": "empOrg",
            "stereotype": "Mediation",
            "from_class": "Employment",
            "to_class": "Employer",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            **base,
        })
        ap4_fix = ap_text()
        self.assertNotIn("RelRig", ap4_fix)
        self.assertNotIn("FreeRole", ap4_fix)
        self.assertNotIn("RepRel", ap4_fix)

        # 5. Introduce MixRig + MixIden
        self._call("add_class", {"name": "Trackable", "stereotype": "Mixin", "is_abstract": True, **base})
        self._call("add_class", {"name": "Sedan", "stereotype": "SubKind", "extends": "Car", **base})
        self._call("add_class", {"name": "Coupe", "stereotype": "SubKind", "extends": "Car", **base})
        self._call("add_generalization", {"specific": "Sedan", "general": "Trackable", **base})
        self._call("add_generalization", {"specific": "Coupe", "general": "Trackable", **base})
        ap5 = ap_text()
        self.assertIn("MixRig", ap5)
        self.assertIn("MixIden", ap5)

        # Fix MixRig + MixIden
        self._call("remove_element", {"kind": "generalization", "specific": "Sedan", "general": "Trackable", **base})
        self._call("remove_element", {"kind": "generalization", "specific": "Coupe", "general": "Trackable", **base})
        self._call("remove_element", {"name": "Trackable", "kind": "class", **base})
        ap5_fix = ap_text()
        self.assertNotIn("MixRig", ap5_fix)
        self.assertNotIn("MixIden", ap5_fix)

        # 6. Introduce GSRig
        self._call("add_class", {"name": "RentalCar", "stereotype": "Role", "extends": "Car", **base})
        self._call("add_class", {"name": "Renter", "stereotype": "Role", "extends": "Person", **base})
        self._call("add_class", {"name": "Rental", "stereotype": "Relator", **base})
        self._call("add_association", {
            "name": "rentCarMed",
            "stereotype": "Mediation",
            "from_class": "Rental",
            "to_class": "RentalCar",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            **base,
        })
        self._call("add_association", {
            "name": "renterMed",
            "stereotype": "Mediation",
            "from_class": "Rental",
            "to_class": "Renter",
            "from_multiplicity": "1..*",
            "to_multiplicity": "1..1",
            **base,
        })
        self._call("add_generalization_set", {
            "name": "MixedCarGS",
            "general_classifier": "Car",
            "specific_classifiers": ["Sedan", "RentalCar"],
            "is_disjoint": True,
            "is_complete": False,
            **base,
        })
        self.assertIn("GSRig", ap_text())
        self._call("remove_element", {"name": "MixedCarGS", "kind": "generalization_set", **base})
        self.assertNotIn("GSRig", ap_text())

        # 7. Introduce HetColl
        self._call("add_class", {"name": "MixedColl", "stereotype": "Collective", **base})
        self._call("add_association", {
            "name": "memTree",
            "stereotype": "MemberOf",
            "from_class": "MixedColl",
            "to_class": "Tree",
            "from_multiplicity": "1..1",
            "to_multiplicity": "2..*",
            **base,
        })
        self._call("add_association", {
            "name": "memRock",
            "stereotype": "MemberOf",
            "from_class": "MixedColl",
            "to_class": "Rock",
            "from_multiplicity": "1..1",
            "to_multiplicity": "2..*",
            **base,
        })
        self.assertIn("HetColl", ap_text())
        self._call("remove_element", {"name": "memRock", "kind": "association", **base})
        self.assertNotIn("HetColl", ap_text())

        # 8. Introduce HomoFunc
        self._call("add_association", {
            "name": "hasWheels",
            "stereotype": "ComponentOf",
            "from_class": "Car",
            "to_class": "Wheel",
            "from_multiplicity": "1..1",
            "to_multiplicity": "4..4",
            **base,
        })
        self.assertIn("HomoFunc", ap_text())
        self._call("add_association", {
            "name": "hasEngine",
            "stereotype": "ComponentOf",
            "from_class": "Car",
            "to_class": "Engine",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            **base,
        })
        self.assertNotIn("HomoFunc", ap_text())

        # 9. Introduce UndefFormal + BinOver
        self._call("add_class", {"name": "PureA", "stereotype": "Kind", **base})
        self._call("add_class", {"name": "PureB", "stereotype": "Kind", **base})
        self._call("add_association", {
            "name": "plainLink",
            "stereotype": "DomainFormal",
            "from_class": "PureA",
            "to_class": "PureB",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            **base,
        })
        self._call("add_association", {
            "name": "selfLink",
            "stereotype": "DomainFormal",
            "from_class": "Person",
            "to_class": "Person",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            **base,
        })
        ap9 = ap_text()
        self.assertIn("UndefFormal", ap9)
        self.assertIn("BinOver", ap9)
        self._call("remove_element", {"name": "plainLink", "kind": "association", **base})
        self._call("remove_element", {"name": "selfLink", "kind": "association", **base})
        self._call("remove_element", {"name": "PureA", "kind": "class", **base})
        self._call("remove_element", {"name": "PureB", "kind": "class", **base})
        ap9_fix = ap_text()
        self.assertNotIn("UndefFormal", ap9_fix)
        self.assertNotIn("BinOver", ap9_fix)

        # 10. Introduce MultDep
        self._call("add_class", {"name": "SideContract", "stereotype": "Relator", **base})
        self._call("add_association", {
            "name": "sideMed1",
            "stereotype": "Mediation",
            "from_class": "SideContract",
            "to_class": "Employee",
            "from_multiplicity": "0..1",
            "to_multiplicity": "1..1",
            **base,
        })
        self._call("add_association", {
            "name": "sideMed2",
            "stereotype": "Mediation",
            "from_class": "SideContract",
            "to_class": "Employer",
            "from_multiplicity": "1..*",
            "to_multiplicity": "1..1",
            **base,
        })
        self.assertIn("MultDep", ap_text())
        self._call("remove_element", {"name": "sideMed1", "kind": "association", **base})
        self._call("remove_element", {"name": "sideMed2", "kind": "association", **base})
        self._call("remove_element", {"name": "SideContract", "kind": "class", **base})
        self.assertNotIn("MultDep", ap_text())

        # 11. Introduce DecInt
        self._call("add_class", {"name": "BioMech", "stereotype": "SubKind", "extends": "Person", **base})
        self._call("add_generalization", {"specific": "BioMech", "general": "Engine", **base})
        self.assertIn("DecInt", ap_text())
        self._call("remove_element", {"kind": "generalization", "specific": "BioMech", "general": "Engine", **base})
        self._call("remove_element", {"name": "BioMech", "kind": "class", **base})
        self.assertNotIn("DecInt", ap_text())

        # 12. Introduce ImpAbs
        self._call("add_association", {
            "name": "fleetCheck",
            "stereotype": "DomainFormal",
            "from_class": "Org",
            "to_class": "Car",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..*",
            **base,
        })
        self.assertIn("ImpAbs", ap_text())
        self._call("remove_element", {"name": "fleetCheck", "kind": "association", **base})
        self.assertNotIn("ImpAbs", ap_text())

        # 13. Introduce RelOver
        self._call("add_class", {"name": "Buyer", "stereotype": "Role", "extends": "Person", **base})
        self._call("add_class", {"name": "Seller", "stereotype": "Role", "extends": "Person", **base})
        self._call("add_class", {"name": "Sale", "stereotype": "Relator", **base})
        self._call("add_association", {
            "name": "saleBuyer",
            "stereotype": "Mediation",
            "from_class": "Sale",
            "to_class": "Buyer",
            "from_multiplicity": "1..*",
            "to_multiplicity": "1..*",
            **base,
        })
        self._call("add_association", {
            "name": "saleSeller",
            "stereotype": "Mediation",
            "from_class": "Sale",
            "to_class": "Seller",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            **base,
        })
        self.assertIn("RelOver", ap_text())
        self._call("add_generalization_set", {
            "name": "TradeRoleGS",
            "general_classifier": "Person",
            "specific_classifiers": ["Buyer", "Seller"],
            "is_disjoint": True,
            "is_complete": False,
            **base,
        })
        # Also tighten saleBuyer upper bound to 1..1 so OpenPonk's ancestor-based RelOver clears too
        self._call("remove_element", {"name": "saleBuyer", "kind": "association", **base})
        self._call("add_association", {
            "name": "saleBuyer",
            "stereotype": "Mediation",
            "from_class": "Sale",
            "to_class": "Buyer",
            "from_multiplicity": "1..*",
            "to_multiplicity": "1..1",
            **base,
        })
        self.assertNotIn("RelOver", ap_text())

        # 14. Introduce WholeOver + PartOver
        self._call("add_class", {"name": "Device", "stereotype": "Kind", **base})
        self._call("add_class", {"name": "Scanner", "stereotype": "SubKind", "extends": "Device", **base})
        self._call("add_class", {"name": "Printer", "stereotype": "SubKind", "extends": "Device", **base})
        self._call("add_class", {"name": "Workstation", "stereotype": "Kind", **base})
        self._call("add_association", {
            "name": "wsScan",
            "stereotype": "ComponentOf",
            "from_class": "Workstation",
            "to_class": "Scanner",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            **base,
        })
        self._call("add_association", {
            "name": "wsPrint",
            "stereotype": "ComponentOf",
            "from_class": "Workstation",
            "to_class": "Printer",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            **base,
        })
        self._call("add_association", {
            "name": "scanOffice",
            "stereotype": "ComponentOf",
            "from_class": "Scanner",
            "to_class": "Office",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            **base,
        })
        self._call("add_association", {
            "name": "printOffice",
            "stereotype": "ComponentOf",
            "from_class": "Printer",
            "to_class": "Office",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            **base,
        })
        ap14 = ap_text()
        self.assertIn("WholeOver", ap14)
        self.assertIn("PartOver", ap14)
        self._call("add_generalization_set", {
            "name": "DeviceGS",
            "general_classifier": "Device",
            "specific_classifiers": ["Scanner", "Printer"],
            "is_disjoint": True,
            "is_complete": False,
            **base,
        })
        # Also remove the redundant second Scanner/Printer links so OpenPonk's ancestor-based WholeOver/PartOver clear too
        self._call("remove_element", {"name": "wsPrint", "kind": "association", **base})
        self._call("remove_element", {"name": "printOffice", "kind": "association", **base})
        ap14_fix = ap_text()
        self.assertNotIn("WholeOver", ap14_fix)
        self.assertNotIn("PartOver", ap14_fix)

        # 15. Introduce RelComp + RelSpec
        self._call("add_class", {"name": "Task", "stereotype": "Kind", "attributes": ["code: String"], **base})
        self._call("add_association", {
            "name": "assignedTask",
            "stereotype": "DomainFormal",
            "from_class": "Person",
            "to_class": "Task",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..*",
            **base,
        })
        self._call("add_association", {
            "name": "subTask",
            "stereotype": "DomainFormal",
            "from_class": "Task",
            "to_class": "Task",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            **base,
        })
        self._call("add_association", {
            "name": "buyerTask",
            "stereotype": "DomainFormal",
            "from_class": "Buyer",
            "to_class": "Task",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            **base,
        })
        ap15 = ap_text()
        self.assertIn("RelComp", ap15)
        self.assertIn("RelSpec", ap15)
        self._call("remove_element", {"name": "assignedTask", "kind": "association", **base})
        self._call("remove_element", {"name": "subTask", "kind": "association", **base})
        self._call("remove_element", {"name": "buyerTask", "kind": "association", **base})

        # 16. Final verification: strictly 0 errors and 0 warnings
        final_ver = verify_text()
        final_ap = ap_text()
        self.assertIn("Total issues detected: 0", final_ver, f"Unexpected remaining issues:\n{final_ver}")
        self.assertIn("No anti-patterns detected!", final_ap, f"Unexpected remaining APs:\n{final_ap}")

    def test_offline_progressive_scenario_and_roundtrip(self):
        ouml_path = self.tmp_path / "progressive_offline.ouml"
        self._run_progressive_scenario(str(ouml_path), live_mode=False)

        final_dsl = ouml_path.read_text(encoding="utf-8")
        out_opp = self.tmp_path / "progressive_final.opp"
        self._call("deserialize_project", {"code": final_dsl, "output_opp_path": str(out_opp)})
        self.assertTrue(out_opp.is_file())

        ser_dsl = self._call("serialize_project", {
            "opp_path": str(out_opp),
            "include_layout": True,
            "include_issues": True,
        })
        self.assertIn('package "progressive_offline"', ser_dsl)
        reloaded_ver = self._call("verify_model", {
            "model_code_or_path": str(out_opp),
            "engine": "python",
        })
        self.assertIn("Total issues detected: 0", reloaded_ver)
        loaded = load_opp(str(out_opp))
        self.assertGreaterEqual(len(loaded.classes), 20)

    def test_live_headless_openponk_progressive_scenario(self):
        rt = _find_runtime()
        self.assertIsNotNone(rt, "OpenPonk Pharo runtime must be available")
        pharo_bin, image_path = rt
        port = _alloc_free_port()

        st_script = f"""
| model proj wb |
model := OPUMLPackage new name: 'ProgressiveLive'.
proj := OPProject named: 'ProgressiveLiveProj'.
proj addModel: model.
wb := OPWorkbench new.
wb openProject: proj.
OPLiveSyncServer startOn: {port}.
[ true ] whileTrue: [ 1 second wait ].
"""
        env = os.environ.copy()
        env["OPENPONK_LIVESYNC_AUTOSTART"] = "0"
        kwargs = {}
        if sys.platform != "win32":
            kwargs["preexec_fn"] = os.setsid

        proc = subprocess.Popen(
            [pharo_bin, "--headless", image_path, "eval", "--no-quit", st_script],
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

            self._run_progressive_scenario("live", live_mode=True)

            live_dsl = self._call("get_live_model", {"format": "dsl"})
            out_opp = self.tmp_path / "progressive_live_final.opp"
            self._call("deserialize_project", {"code": live_dsl, "output_opp_path": str(out_opp)})
            self.assertTrue(out_opp.is_file())

            # Reload .opp into live and serialize back
            load_res = self._call("load_into_live", {"code_or_path": str(out_opp), "layout": True})
            self.assertIn("Loaded model", load_res)

            ser_dsl = self._call("serialize_project", {
                "opp_path": str(out_opp),
                "include_layout": True,
                "include_issues": True,
            })
            self.assertIn('package "ProgressiveLive"', ser_dsl)
        finally:
            live_client.DEFAULT_PORT = orig_port
            live_client.clear_live_status_cache()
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
                proc.terminate()
                proc.wait(timeout=3)
            for stream in (proc.stdout, proc.stderr):
                if stream:
                    stream.close()


if __name__ == "__main__":
    unittest.main()
