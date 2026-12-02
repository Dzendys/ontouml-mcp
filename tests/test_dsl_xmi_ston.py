"""Tests for OUML DSL, OMG XMI, STON v1/v2/v3, .opp roundtrips, and native Pharo deserialization."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from ontouml_bridge.converter import (
    dsl_to_opp,
    find_openponk_runtime,
    load_opp,
    opp_to_dsl,
    save_opp,
)
from ontouml_bridge.dsl import format_dsl, parse_dsl, to_json
from ontouml_bridge.mcp_server import OntoUMLMCPServer
from ontouml_bridge.model import (
    OntoUMLAssociation,
    OntoUMLAttribute,
    OntoUMLClass,
    OntoUMLEnd,
    OntoUMLGeneralizationSet,
    OntoUMLModel,
    OntoUMLNote,
)
from ontouml_bridge.ston_builder import build_ston
from ontouml_bridge.ston_parser import apply_ston_to_model
from ontouml_bridge.xmi_builder import build_xmi
from ontouml_bridge.xmi_parser import parse_xmi

TESTS_DIR = Path(__file__).resolve().parent
FIXTURES_DIR = TESTS_DIR / "fixtures"
WORKSPACE_ROOT = TESTS_DIR.parent.parent
KOM_ZIP = WORKSPACE_ROOT / "Semestrální práce KOM.zip"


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


class TestDSLXMISton(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_dsl_quoted_unquoted_comments_attrs_modal_notes_bounds(self):
        dsl = """
        // Leading line comment
        # Hash comment
        /* Multi-line
           comment */
        package UnquotedPkg

        kind Person [bounds=(10,20,120,60)] {
            attribute name [1..1]: String // trailing comment
            attribute "nicknames" [0..*]: String
        }

        phase "Living Person" extends Person {
            attribute "noteText": String
        }
        phase DeceasedPerson extends Person

        generalizationSet LifeCycle on Person {
            disjoint: true,
            complete: true,
            generalizations: ["Living Person", DeceasedPerson]
        }

        kind Heart [bounds=(220,20,100,60)]
        role Boxer [bounds=(10,150,100,60)] extends Person
        relator Bout

        mediation {
            from: Bout [1..*] (bout)
            to: Boxer [2..2] (fighter, readOnly)
        }

        componentOf [essential=true, inseparable=true, immutablePart=true, immutableWhole=true] {
            from: Heart [1..1] (organ, composite)
            to: Person [1..1] (body)
        }

        note [bounds=(300,200,200,80)] "Comment markers // # /* */ inside string stay intact; quote: \\"ok\\""
        """
        model = parse_dsl(dsl)
        self.assertEqual(model.name, "UnquotedPkg")
        self.assertEqual(len(model.classes), 6)
        self.assertEqual(len(model.generalization_sets), 1)
        self.assertEqual(len(model.associations), 2)
        self.assertEqual(len(model.notes), 1)

        person = model.get_class("Person")
        self.assertIsNotNone(person)
        self.assertEqual(person.bounds, (10.0, 20.0, 120.0, 60.0))
        self.assertEqual(len(person.attributes), 2)
        self.assertEqual(person.attributes[0].name, "name")
        self.assertEqual(person.attributes[0].type_name, "String")
        self.assertEqual(person.attributes[1].lower, 0)
        self.assertEqual(person.attributes[1].upper, -1)

        gs = model.generalization_sets[0]
        self.assertTrue(gs.is_disjoint)
        self.assertTrue(gs.is_complete)
        self.assertEqual(gs.generalizations, ["Living Person", "DeceasedPerson"])

        med = next(a for a in model.associations if a.stereotype == "Mediation")
        self.assertTrue(med.target_end.is_read_only)
        self.assertEqual(med.target_end.name, "fighter")

        comp = next(a for a in model.associations if a.stereotype == "ComponentOf")
        self.assertTrue(comp.is_essential)
        self.assertTrue(comp.is_inseparable)
        self.assertTrue(comp.is_immutable_part)
        self.assertTrue(comp.is_immutable_whole)
        self.assertEqual(comp.source_end.aggregation, "composite")

        self.assertIn("// # /* */ inside string", model.notes[0].text)
        self.assertIn('quote: "ok"', model.notes[0].text)
        self.assertEqual(model.notes[0].bounds, (300.0, 200.0, 200.0, 80.0))

        # Format -> re-parse roundtrip
        formatted = format_dsl(model, include_bounds=True)
        self.assertIn("bounds=(10.0,20.0,120.0,60.0)", formatted)
        self.assertIn("readOnly", formatted)
        self.assertIn("essential=true", formatted)
        reparsed = parse_dsl(formatted)
        self.assertEqual(len(reparsed.classes), len(model.classes))
        self.assertEqual(len(reparsed.associations), len(model.associations))
        self.assertEqual(len(reparsed.notes), 1)
        self.assertEqual(reparsed.notes[0].text, model.notes[0].text)
        self.assertIn('"name": "UnquotedPkg"', to_json(reparsed))

    def test_xmi_roundtrip_datatype_readonly_memberend_order(self):
        model = OntoUMLModel(id="pkg-1", name="XmiTest")
        c_person = OntoUMLClass(
            id="cls-person",
            name="Person",
            stereotype="Kind",
            attributes=[OntoUMLAttribute(id="attr-1", name="age", type_name="Integer", lower=1, upper=1)],
        )
        c_money = OntoUMLClass(
            id="cls-money",
            name="Money",
            stereotype="Datatype",
            uml_type="DataType",
            attributes=[OntoUMLAttribute(id="attr-2", name="amount", type_name="Real", lower=1, upper=1)],
        )
        c_car = OntoUMLClass(id="cls-car", name="Car", stereotype="Kind")
        model.classes.extend([c_person, c_money, c_car])

        assoc = OntoUMLAssociation(
            id="assoc-owns",
            name="owns",
            stereotype="Material",
            source_end=OntoUMLEnd(
                id="end-src",
                name="owner",
                class_id="cls-person",
                class_name="Person",
                lower=1,
                upper=1,
                is_read_only=True,
            ),
            target_end=OntoUMLEnd(
                id="end-tgt",
                name="vehicle",
                class_id="cls-car",
                class_name="Car",
                lower=0,
                upper=-1,
                is_read_only=False,
            ),
        )
        model.associations.append(assoc)

        xml_str = build_xmi(model, pretty=True)
        # Verify uml:DataType emitted and NO <OntoUML:Datatype>
        self.assertNotIn("OntoUML:Datatype", xml_str)
        root = ET.fromstring(xml_str)
        xmi_ns = "http://www.omg.org/spec/XMI/20110701"
        pkg = root.find("{http://www.omg.org/spec/UML/20110701}Package")
        self.assertIsNotNone(pkg)

        dt_elems = [
            e for e in pkg.findall("packagedElement")
            if e.attrib.get(f"{{{xmi_ns}}}type") == "uml:DataType"
        ]
        self.assertEqual(len(dt_elems), 1)
        self.assertEqual(dt_elems[0].attrib.get("name"), "Money")

        assoc_elems = [
            e for e in pkg.findall("packagedElement")
            if e.attrib.get(f"{{{xmi_ns}}}type") == "uml:Association"
        ]
        self.assertEqual(len(assoc_elems), 1)
        self.assertEqual(assoc_elems[0].attrib.get("memberEnd"), "end-src end-tgt")

        # Parse back and verify exact order & isReadOnly
        parsed = parse_xmi(xml_str)
        parsed_money = parsed.get_class("Money")
        self.assertIsNotNone(parsed_money)
        self.assertTrue(parsed_money.is_datatype())
        self.assertEqual(parsed_money.uml_type, "DataType")

        parsed_assoc = parsed.associations[0]
        self.assertEqual(parsed_assoc.source_end.id, "end-src")
        self.assertEqual(parsed_assoc.target_end.id, "end-tgt")
        self.assertEqual(parsed_assoc.source_end.class_name, "Person")
        self.assertEqual(parsed_assoc.target_end.class_name, "Car")
        self.assertTrue(parsed_assoc.source_end.is_read_only)
        self.assertFalse(parsed_assoc.target_end.is_read_only)

    def test_ston_v1_v2_v3_parsing(self):
        # STON v1 (flat ownedElements, Point)
        m1 = OntoUMLModel(
            id="m1",
            name="StonV1",
            classes=[OntoUMLClass(id="c1", name="Person", stereotype="Kind")],
            associations=[
                OntoUMLAssociation(
                    id="a1",
                    stereotype="Mediation",
                    source_end=OntoUMLEnd(id="e1", class_id="c1", class_name="Person"),
                    target_end=OntoUMLEnd(id="e2", class_id="c1", class_name="Person"),
                )
            ],
        )
        ston_v1 = """
        OPOpenPonkDiagram {
            #modelElements : [ 'm1' ],
            #ownedElements : [
                OPUmlClassShape {
                    #modelElements : [ 'c1' ],
                    #bounds : OPNodeBounds { #x : 12, #y : 34, #width : 110, #height : 65 }
                },
                OPUmlAssociationShape {
                    #modelElements : [ 'a1' ],
                    #waypoints : [ Point [ 12, 34 ], Point [ 120, 134 ] ]
                }
            ]
        }
        """
        apply_ston_to_model(ston_v1, m1)
        self.assertEqual(m1.get_class("Person").bounds, (12.0, 34.0, 110.0, 65.0))
        self.assertEqual(m1.associations[0].points, [(12.0, 34.0), (120.0, 134.0)])

        # STON v2 roundtrip via build_ston on fixture activity_05.opp
        act_model = load_opp(str(FIXTURES_DIR / "activity_05.opp"))
        ston_v2 = build_ston(act_model, include_associations=True)
        fresh = parse_xmi(build_xmi(act_model))
        apply_ston_to_model(ston_v2, fresh)
        for orig, rec in zip(act_model.classes, fresh.classes):
            self.assertEqual(orig.bounds, rec.bounds)
        self.assertEqual(len(fresh.notes), len(act_model.notes))

        # Synthetic STON v3 with OPEdgeEndpointAnchor, sourceAnchor/targetAnchor,
        # sourceAnchorBalance/targetAnchorBalance, version: 3, and nested edge inside sourceEdges
        m3 = OntoUMLModel(
            id="m3",
            name="StonV3",
            classes=[
                OntoUMLClass(id="c-src", name="Rel", stereotype="Relator"),
                OntoUMLClass(id="c-tgt", name="RoleA", stereotype="Role"),
            ],
            associations=[
                OntoUMLAssociation(
                    id="a-med",
                    stereotype="Mediation",
                    source_end=OntoUMLEnd(id="es", class_id="c-src", class_name="Rel"),
                    target_end=OntoUMLEnd(id="et", class_id="c-tgt", class_name="RoleA"),
                )
            ],
        )
        ston_v3 = """
        OPOpenPonkDiagram {
            #version : 3,
            #modelElements : [ 'm3' ],
            #ownedElements : [
                OPUmlClassShape {
                    #modelElements : [ 'c-src' ],
                    #bounds : OPNodeBounds { #x : 10, #y : 20, #width : 120, #height : 60 },
                    #sourceEdges : [
                        OPUmlAssociationShape {
                            #modelElements : [ 'a-med' ],
                            #sourceAnchor : OPEdgeEndpointAnchor {
                                #sourceAnchorBalance : 0.5,
                                #side : #right
                            },
                            #targetAnchor : OPEdgeEndpointAnchor {
                                #targetAnchorBalance : 0.25,
                                #side : #left
                            },
                            #waypoints : [ Point [ 130, 50 ], Point [ 250, 50 ] ]
                        }
                    ]
                },
                OPUmlClassShape {
                    #modelElements : [ 'c-tgt' ],
                    #bounds : OPNodeBounds { #x : 250, #y : 20, #width : 110, #height : 60 }
                },
                OPNote {
                    #modelElements : [ ],
                    #bounds : OPNodeBounds { #x : 50, #y : 140, #width : 180, #height : 70 },
                    #uuid : UUID [ 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee' ],
                    #text : 'STON v3 note'
                }
            ]
        }
        """
        apply_ston_to_model(ston_v3, m3)
        self.assertEqual(m3.get_class("Rel").bounds, (10.0, 20.0, 120.0, 60.0))
        self.assertEqual(m3.get_class("RoleA").bounds, (250.0, 20.0, 110.0, 60.0))
        self.assertEqual(m3.associations[0].points, [(130.0, 50.0), (250.0, 50.0)])
        self.assertEqual(len(m3.notes), 1)
        self.assertEqual(m3.notes[0].text, "STON v3 note")

    def test_opp_save_reload_and_native_headless_pharo_open(self):
        rt = _find_runtime()
        self.assertIsNotNone(rt, "OpenPonk Pharo runtime must be available")
        pharo_bin, image_path = rt

        src_model = load_opp(str(FIXTURES_DIR / "activity_05.opp"))
        out_opp = self.tmp_path / "native_check.opp"
        save_opp(src_model, str(out_opp))
        self.assertTrue(out_opp.is_file())

        reloaded = load_opp(str(out_opp))
        self.assertEqual(len(reloaded.classes), len(src_model.classes))
        self.assertEqual(len(reloaded.associations), len(src_model.associations))
        self.assertEqual(len(reloaded.generalization_sets), len(src_model.generalization_sets))

        # Open in real headless Pharo via OPProjectController fromFile:
        abs_opp = str(out_opp.resolve()).replace("'", "''")
        st_eval = f"""
| proj model diag shapesCount |
proj := OPProjectController fromFile: '{abs_opp}' asFileReference.
model := proj models first.
diag := (proj diagramsOf: model) first.
shapesCount := diag ownedElements size.
{{ proj name. model name. model packagedElements size. shapesCount }}
"""
        env = os.environ.copy()
        env["OPENPONK_LIVESYNC_AUTOSTART"] = "0"
        proc = subprocess.run(
            [pharo_bin, "--headless", image_path, "eval", st_eval],
            capture_output=True,
            text=True,
            timeout=30,
            env=env,
        )
        self.assertEqual(proc.returncode, 0, f"Pharo failed: {proc.stderr}\n{proc.stdout}")
        self.assertIn("activity 5", proc.stdout)

    def test_kom_zip_real_complex_opp_roundtrip_and_mcp_context(self):
        self.assertTrue(KOM_ZIP.is_file(), f"Missing archive: {KOM_ZIP}")
        mcp = OntoUMLMCPServer()

        with zipfile.ZipFile(KOM_ZIP, "r") as zf:
            opp_entries = [n for n in zf.namelist() if n.endswith(".opp")]
            self.assertGreaterEqual(len(opp_entries), 1)

            for entry in opp_entries:
                extracted = self.tmp_path / os.path.basename(entry)
                extracted.write_bytes(zf.read(entry))

                orig = load_opp(str(extracted))
                self.assertGreater(len(orig.classes), 0)

                # Context loading via MCP serialize_project
                ser_res = mcp.handle_tool_call(
                    1,
                    "serialize_project",
                    {"opp_path": str(extracted), "include_layout": True, "include_issues": True},
                )
                self.assertFalse(ser_res["result"].get("isError", False))
                dsl_code = ser_res["result"]["content"][0]["text"]
                self.assertIn(f'package "{orig.name}"', dsl_code)

                # verify_model & detect_antipatterns
                ver_res = mcp.handle_tool_call(
                    2, "verify_model", {"model_code_or_path": str(extracted), "engine": "python"}
                )
                self.assertFalse(ver_res["result"].get("isError", False))
                ap_res = mcp.handle_tool_call(
                    3, "detect_antipatterns", {"model_code_or_path": str(extracted), "engine": "python"}
                )
                self.assertFalse(ap_res["result"].get("isError", False))

                # deserialize_project -> reload roundtrip
                rebuilt_opp = self.tmp_path / ("rebuilt_" + os.path.basename(entry))
                des_res = mcp.handle_tool_call(
                    4,
                    "deserialize_project",
                    {"code": dsl_code, "output_opp_path": str(rebuilt_opp)},
                )
                self.assertFalse(des_res["result"].get("isError", False))
                self.assertTrue(rebuilt_opp.is_file())

                reloaded = load_opp(str(rebuilt_opp))
                self.assertEqual(len(reloaded.classes), len(orig.classes), f"Class mismatch in {entry}")
                self.assertEqual(len(reloaded.associations), len(orig.associations), f"Assoc mismatch in {entry}")
                self.assertEqual(
                    len(reloaded.generalization_sets),
                    len(orig.generalization_sets),
                    f"GS mismatch in {entry}",
                )


if __name__ == "__main__":
    unittest.main()
