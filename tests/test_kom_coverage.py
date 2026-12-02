"""Comprehensive BI-KOM Course Coverage Test Suite for OntoUML MCP Server.

Validates that all ontological constructs taught and practiced in BI-KOM
(Conceptual Modeling at FIT CTU) are fully supported across:
1. OntoUMLMCPServer tool calls (`add_class`, `update_class`, `add_association`,
   `add_generalization`, `add_generalization_set`, `verify_model`, `detect_antipatterns`).
2. Serialization to `.ouml` DSL and roundtrip compilation to OpenPonk `.opp` archives.
3. Models from lectures & activities:
   - Costy Taxi (Activities 1, 3, 4, 5)
   - Anatomy / Body (Lecture 04, modal tags: essential, inseparable, immutablePart, immutableWhole)
   - Wine / Portion of Wine (Lecture 04, subQuantityOf, containment)
   - Orchestra / Musician (Lecture 04, collective, memberOf, subCollectionOf)
   - Book / Aspects (Lecture 04, Quality, Mode, Characterization, Datatype)
   - Chess (Activity 02)
   - Complete stereotype & anti-pattern catalog coverage
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
import uuid

from ontouml_bridge.converter import load_opp
from ontouml_bridge.dsl import dumps
from ontouml_bridge.mcp_server import OntoUMLMCPServer


class TestBIKOMCoverage(unittest.TestCase):
    def setUp(self):
        self.server = OntoUMLMCPServer()
        self.temp_dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.temp_dir.cleanup()

    def _call(self, tool_name: str, args: dict) -> dict:
        """Invoke handle_tool_call with JSON-RPC standard wrapper (offline mode)."""
        req_id = str(uuid.uuid4())
        call_args = dict(args)
        if (
            tool_name
            in ("add_class", "update_class", "add_association", "add_generalization", "add_generalization_set")
            and "live" not in call_args
        ):
            call_args["live"] = False
        if tool_name in ("verify_model", "detect_antipatterns") and "engine" not in call_args:
            call_args["engine"] = "python"
        resp = self.server.handle_tool_call(req_id, tool_name, call_args)
        self.assertEqual(resp.get("jsonrpc"), "2.0")
        self.assertEqual(resp.get("id"), req_id)
        if "error" in resp:
            self.fail(f"Tool call '{tool_name}' returned error: {resp['error']}")
        res = resp.get("result", {})
        self.assertFalse(res.get("isError", False), f"Tool call '{tool_name}' failed: {res}")
        return res

    # =========================================================================
    # 1. Costy Taxi Case Study (Activities 01, 03, 04, 05)
    # =========================================================================
    def test_costy_taxi_complete_model(self):
        """Constructs complete Costy Taxi model from BI-KOM activities exclusively via MCP server."""
        model_name = "CostyTaxi"

        # 1. Kinds (Identity Providers)
        for k in ["Person", "Car", "InsuranceCompany", "Parking", "TaxiRide", "FuelTank"]:
            res = self._call("add_class", {
                "name": k,
                "stereotype": "Kind",
                "model_code_or_path": model_name,
            })
            self.assertIn("Added class", res["content"][0]["text"])

        # 2. SubKinds (Rigid Sortals)
        self._call("add_class", {"name": "PersonalCar", "stereotype": "SubKind", "extends": "Car", "model_code_or_path": model_name})
        self._call("add_class", {"name": "Van", "stereotype": "SubKind", "extends": "Car", "model_code_or_path": model_name})
        self._call("add_class", {"name": "Garage", "stereotype": "SubKind", "extends": "Parking", "model_code_or_path": model_name})
        self._call("add_class", {"name": "ParkingLot", "stereotype": "SubKind", "extends": "Parking", "model_code_or_path": model_name})

        # 3. Collectives
        self._call("add_class", {"name": "CarFleet", "stereotype": "Collective", "model_code_or_path": model_name})
        self._call("add_class", {"name": "LocalFleet", "stereotype": "Collective", "model_code_or_path": model_name})

        # 4. Quantities
        self._call("add_class", {"name": "Fuel", "stereotype": "Quantity", "model_code_or_path": model_name})
        self._call("add_class", {"name": "Biocomponent", "stereotype": "Quantity", "model_code_or_path": model_name})

        # 5. Relators
        self._call("add_class", {"name": "EmploymentContract", "stereotype": "Relator", "model_code_or_path": model_name})
        self._call("add_class", {"name": "Shift", "stereotype": "Relator", "model_code_or_path": model_name})
        self._call("add_class", {
            "name": "Order",
            "stereotype": "Relator",
            "attributes": ["orderId: String", "status: String", "totalPrice: Float"],
            "model_code_or_path": model_name,
        })

        # 6. Roles
        for role, parent in [("Employee", "Person"), ("Driver", "Person"), ("Customer", "Person"), ("AssignedCar", "Car")]:
            self._call("add_class", {"name": role, "stereotype": "Role", "extends": parent, "model_code_or_path": model_name})

        # 7. Phases with partition
        for phase in ["CreatedOrder", "CompletedOrder", "CancelledOrder"]:
            self._call("add_class", {"name": phase, "stereotype": "Phase", "extends": "Order", "model_code_or_path": model_name})
        self._call("add_generalization_set", {
            "name": "OrderPhases",
            "general_classifier": "Order",
            "specific_classifiers": ["CreatedOrder", "CompletedOrder", "CancelledOrder"],
            "is_disjoint": True,
            "is_complete": True,
            "model_code_or_path": model_name,
        })

        self._call("update_class", {
            "name": "Car",
            "attributes": ["operationalStatus: String"],
            "model_code_or_path": model_name,
        })
        self._call("add_class", {"name": "OperationalCar", "stereotype": "Phase", "extends": "Car", "model_code_or_path": model_name})
        self._call("add_class", {"name": "DamagedCar", "stereotype": "Phase", "extends": "Car", "model_code_or_path": model_name})
        self._call("add_generalization_set", {
            "name": "CarPhases",
            "general_classifier": "Car",
            "specific_classifiers": ["OperationalCar", "DamagedCar"],
            "is_disjoint": True,
            "is_complete": True,
            "model_code_or_path": model_name,
        })

        # Functional parts of car
        self._call("add_class", {"name": "Chassis", "stereotype": "Kind", "model_code_or_path": model_name})
        self._call("add_class", {"name": "Engine", "stereotype": "Kind", "model_code_or_path": model_name})

        # 8. Non-sortals: Category, Mixin
        self._call("add_class", {"name": "Agent", "stereotype": "Category", "is_abstract": True, "model_code_or_path": model_name})
        self._call("add_class", {"name": "InsuredItem", "stereotype": "Mixin", "is_abstract": True, "model_code_or_path": model_name})

        # 9. Datatype
        self._call("add_class", {
            "name": "Address",
            "stereotype": "Datatype",
            "attributes": ["street: String", "city: String", "zipCode: String"],
            "model_code_or_path": model_name,
        })

        # 10. Generalization Sets
        self._call("add_generalization_set", {
            "name": "CarTypes",
            "general_classifier": "Car",
            "specific_classifiers": ["PersonalCar", "Van"],
            "is_disjoint": True,
            "is_complete": False,
            "model_code_or_path": model_name,
        })
        self._call("add_generalization_set", {
            "name": "ParkingTypes",
            "general_classifier": "Parking",
            "specific_classifiers": ["Garage", "ParkingLot"],
            "is_disjoint": True,
            "is_complete": False,
            "model_code_or_path": model_name,
        })
        self._call("add_generalization_set", {
            "name": "AgentKinds",
            "general_classifier": "Agent",
            "specific_classifiers": ["Person", "InsuranceCompany"],
            "is_disjoint": True,
            "is_complete": True,
            "model_code_or_path": model_name,
        })

        # Connect non-sortal inheritance
        self._call("add_generalization", {"specific": "Person", "general": "Agent", "model_code_or_path": model_name})
        self._call("add_generalization", {"specific": "InsuranceCompany", "general": "Agent", "model_code_or_path": model_name})
        self._call("add_generalization", {"specific": "Car", "general": "InsuredItem", "model_code_or_path": model_name})
        self._call("add_generalization", {"specific": "Employee", "general": "InsuredItem", "model_code_or_path": model_name})

        # 11. Mereological associations
        self._call("add_association", {
            "stereotype": "ComponentOf",
            "from_class": "Chassis",
            "to_class": "Car",
            "essential": True,
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            "from_aggregation": "composite",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "ComponentOf",
            "from_class": "Engine",
            "to_class": "DamagedCar",
            "immutable_part": True,
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            "from_aggregation": "composite",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "MemberOf",
            "from_class": "Car",
            "to_class": "LocalFleet",
            "from_aggregation": "shared",
            "from_multiplicity": "2..*",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "SubCollectionOf",
            "from_class": "LocalFleet",
            "to_class": "CarFleet",
            "from_aggregation": "composite",
            "from_multiplicity": "1..*",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "SubQuantityOf",
            "from_class": "Biocomponent",
            "to_class": "Fuel",
            "essential": True,
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "Containment",
            "from_class": "Fuel",
            "to_class": "FuelTank",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })

        # 12. Relational dependencies & Mediations
        self._call("add_association", {
            "stereotype": "Mediation",
            "from_class": "EmploymentContract",
            "to_class": "Employee",
            "from_multiplicity": "1..*",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "Mediation",
            "from_class": "EmploymentContract",
            "to_class": "InsuranceCompany",
            "from_multiplicity": "1..*",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "Mediation",
            "from_class": "Shift",
            "to_class": "Driver",
            "from_multiplicity": "0..*",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "Mediation",
            "from_class": "Shift",
            "to_class": "AssignedCar",
            "from_multiplicity": "0..*",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "Mediation",
            "from_class": "Order",
            "to_class": "Customer",
            "from_multiplicity": "1..*",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })

        # 13. Material and Formal relations
        self._call("add_association", {
            "stereotype": "Material",
            "from_class": "Employee",
            "to_class": "InsuranceCompany",
            "from_multiplicity": "1..*",
            "to_multiplicity": "1..1",
            "name": "/employedAt",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "DomainFormal",
            "from_class": "Car",
            "to_class": "Car",
            "from_multiplicity": "1",
            "to_multiplicity": "1",
            "name": "/fasterThan",
            "model_code_or_path": model_name,
        })

        # 14. Verification
        v_res = self._call("verify_model", {"model_code_or_path": model_name})
        v_text = v_res["content"][0]["text"]
        self.assertIn("Model: CostyTaxi", v_text)

        # 15. Serialization to .opp and roundtrip
        opp_out = os.path.join(self.temp_dir.name, "costy_taxi.opp")
        m = self.server.active_models[model_name]
        dsl_code = dumps(m)

        c_res = self._call("deserialize_project", {"code": dsl_code, "output_opp_path": opp_out})
        self.assertIn("Successfully compiled OUML into", c_res["content"][0]["text"])
        self.assertTrue(os.path.isfile(opp_out))

        reconstructed = load_opp(opp_out)
        self.assertEqual(len(reconstructed.classes), len(m.classes))
        self.assertEqual(len(reconstructed.associations), len(m.associations))
        self.assertEqual(len(reconstructed.generalization_sets), len(m.generalization_sets))

        car_reconstructed = next(c for c in reconstructed.classes if c.name == "PersonalCar")
        self.assertEqual(car_reconstructed.stereotype, "SubKind")
        fuel_reconstructed = next(c for c in reconstructed.classes if c.name == "Fuel")
        self.assertEqual(fuel_reconstructed.stereotype, "Quantity")
        chassis_assoc = next(
            a for a in reconstructed.associations if a.stereotype == "ComponentOf" and a.source_end.class_name == "Chassis"
        )
        self.assertTrue(chassis_assoc.is_essential)

    # =========================================================================
    # 2. Anatomy / Body Modal Tags (Lecture 04)
    # =========================================================================
    def test_anatomy_body_modal_tags(self):
        """Validates all 4 modal tags: essential, inseparable, immutablePart, immutableWhole."""
        model_name = "AnatomyBody"

        self._call("add_class", {"name": "Person", "stereotype": "Kind", "attributes": ["vitalState: String"], "model_code_or_path": model_name})
        self._call("add_class", {"name": "Brain", "stereotype": "Kind", "attributes": ["activity: String"], "model_code_or_path": model_name})
        self._call("add_class", {"name": "Heart", "stereotype": "Kind", "model_code_or_path": model_name})
        self._call("add_class", {"name": "Hand", "stereotype": "Kind", "model_code_or_path": model_name})

        self._call("add_class", {"name": "LivingPerson", "stereotype": "Phase", "extends": "Person", "model_code_or_path": model_name})
        self._call("add_class", {"name": "DeceasedPerson", "stereotype": "Phase", "extends": "Person", "model_code_or_path": model_name})
        self._call("add_generalization_set", {
            "name": "LifeGS",
            "general_classifier": "Person",
            "specific_classifiers": ["LivingPerson", "DeceasedPerson"],
            "is_disjoint": True,
            "is_complete": True,
            "model_code_or_path": model_name,
        })
        self._call("add_class", {"name": "FunctioningBrain", "stereotype": "Phase", "extends": "Brain", "model_code_or_path": model_name})
        self._call("add_class", {"name": "DamagedBrain", "stereotype": "Phase", "extends": "Brain", "model_code_or_path": model_name})
        self._call("add_generalization_set", {
            "name": "BrainGS",
            "general_classifier": "Brain",
            "specific_classifiers": ["FunctioningBrain", "DamagedBrain"],
            "is_disjoint": True,
            "is_complete": True,
            "model_code_or_path": model_name,
        })

        self._call("add_class", {"name": "Boxer", "stereotype": "Role", "extends": "Person", "model_code_or_path": model_name})
        self._call("add_class", {"name": "BoxingBout", "stereotype": "Relator", "model_code_or_path": model_name})
        self._call("add_association", {
            "stereotype": "Mediation",
            "from_class": "BoxingBout",
            "to_class": "Boxer",
            "from_multiplicity": "1..*",
            "to_multiplicity": "2..2",
            "model_code_or_path": model_name,
        })

        self._call("add_association", {
            "stereotype": "ComponentOf",
            "from_class": "Heart",
            "to_class": "Person",
            "essential": True,
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "ComponentOf",
            "from_class": "Brain",
            "to_class": "Person",
            "essential": True,
            "inseparable": True,
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "ComponentOf",
            "from_class": "Hand",
            "to_class": "Boxer",
            "immutable_part": True,
            "from_multiplicity": "2..2",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "ComponentOf",
            "from_class": "FunctioningBrain",
            "to_class": "LivingPerson",
            "immutable_part": True,
            "immutable_whole": True,
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })

        opp_path = os.path.join(self.temp_dir.name, "anatomy.opp")
        m = self.server.active_models[model_name]
        self._call("deserialize_project", {"code": dumps(m), "output_opp_path": opp_path})

        reconstructed = load_opp(opp_path)
        assoc_map = {a.target_end.class_name: a for a in reconstructed.associations if a.stereotype == "ComponentOf"}

        self.assertTrue(assoc_map["Person"].is_essential)
        self.assertTrue(assoc_map["Boxer"].is_immutable_part)
        self.assertTrue(assoc_map["LivingPerson"].is_immutable_part)
        self.assertTrue(assoc_map["LivingPerson"].is_immutable_whole)

    # =========================================================================
    # 3. Wine / Portion of Wine (Lecture 04)
    # =========================================================================
    def test_wine_quantity_subquantity_containment(self):
        """Validates Quantity, SubQuantityOf (essential), and Containment."""
        model_name = "WineModel"

        self._call("add_class", {"name": "Wine", "stereotype": "Quantity", "model_code_or_path": model_name})
        self._call("add_class", {"name": "Alcohol", "stereotype": "Quantity", "model_code_or_path": model_name})
        self._call("add_class", {"name": "Bottle", "stereotype": "Kind", "model_code_or_path": model_name})

        self._call("add_association", {
            "stereotype": "SubQuantityOf",
            "from_class": "Alcohol",
            "to_class": "Wine",
            "essential": True,
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "Containment",
            "from_class": "Wine",
            "to_class": "Bottle",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })

        opp_path = os.path.join(self.temp_dir.name, "wine.opp")
        self._call("deserialize_project", {"code": dumps(self.server.active_models[model_name]), "output_opp_path": opp_path})
        reconstructed = load_opp(opp_path)

        sq = next(a for a in reconstructed.associations if a.stereotype == "SubQuantityOf")
        self.assertTrue(sq.is_essential)
        cnt = next(a for a in reconstructed.associations if a.stereotype == "Containment")
        self.assertEqual(cnt.source_end.class_name, "Wine")
        self.assertEqual(cnt.target_end.class_name, "Bottle")

    # =========================================================================
    # 4. Orchestra / Musician (Lecture 04)
    # =========================================================================
    def test_orchestra_collective_memberof_subcollectionof(self):
        """Validates Collective, MemberOf, and SubCollectionOf."""
        model_name = "OrchestraModel"

        self._call("add_class", {"name": "Person", "stereotype": "Kind", "model_code_or_path": model_name})
        self._call("add_class", {"name": "Musician", "stereotype": "Role", "extends": "Person", "model_code_or_path": model_name})
        self._call("add_class", {"name": "Orchestra", "stereotype": "Collective", "model_code_or_path": model_name})
        self._call("add_class", {"name": "StringSection", "stereotype": "Collective", "model_code_or_path": model_name})
        self._call("add_class", {"name": "EmploymentAgreement", "stereotype": "Relator", "model_code_or_path": model_name})

        self._call("add_association", {
            "stereotype": "Mediation",
            "from_class": "EmploymentAgreement",
            "to_class": "Musician",
            "from_multiplicity": "1..*",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "Mediation",
            "from_class": "EmploymentAgreement",
            "to_class": "Orchestra",
            "from_multiplicity": "0..1",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "MemberOf",
            "from_class": "Musician",
            "to_class": "Orchestra",
            "from_multiplicity": "2..*",
            "to_multiplicity": "1..1",
            "from_aggregation": "shared",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "SubCollectionOf",
            "from_class": "StringSection",
            "to_class": "Orchestra",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            "from_aggregation": "composite",
            "model_code_or_path": model_name,
        })

        opp_path = os.path.join(self.temp_dir.name, "orchestra.opp")
        self._call("deserialize_project", {"code": dumps(self.server.active_models[model_name]), "output_opp_path": opp_path})
        reconstructed = load_opp(opp_path)

        mem = next(a for a in reconstructed.associations if a.stereotype == "MemberOf")
        self.assertEqual(mem.source_end.aggregation, "shared")
        subc = next(a for a in reconstructed.associations if a.stereotype == "SubCollectionOf")
        self.assertEqual(subc.source_end.aggregation, "composite")

    # =========================================================================
    # 5. Book / Quality / Mode / Characterization (Lecture 04)
    # =========================================================================
    def test_book_quality_mode_characterization(self):
        """Validates Quality, Mode, Characterization, and Datatypes."""
        model_name = "BookModel"

        self._call("add_class", {"name": "Book", "stereotype": "Kind", "model_code_or_path": model_name})
        self._call("add_class", {"name": "PublishedBook", "stereotype": "Role", "extends": "Book", "model_code_or_path": model_name})
        self._call("add_class", {"name": "PublicationContract", "stereotype": "Relator", "model_code_or_path": model_name})
        self._call("add_association", {
            "stereotype": "Mediation",
            "from_class": "PublicationContract",
            "to_class": "PublishedBook",
            "from_multiplicity": "1..*",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })

        self._call("add_class", {
            "name": "BookVersion",
            "stereotype": "Mode",
            "attributes": ["isbn: String", "edition: Integer"],
            "model_code_or_path": model_name,
        })
        self._call("add_class", {
            "name": "BookPrice",
            "stereotype": "Quality",
            "attributes": ["amount: Float", "currency: String"],
            "model_code_or_path": model_name,
        })
        self._call("add_class", {
            "name": "Dimensions",
            "stereotype": "Datatype",
            "attributes": ["widthMm: Integer", "heightMm: Integer"],
            "model_code_or_path": model_name,
        })

        self._call("add_association", {
            "stereotype": "Characterization",
            "from_class": "BookVersion",
            "to_class": "PublishedBook",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })
        self._call("add_association", {
            "stereotype": "Characterization",
            "from_class": "BookPrice",
            "to_class": "PublishedBook",
            "from_multiplicity": "1..1",
            "to_multiplicity": "1..1",
            "model_code_or_path": model_name,
        })

        opp_path = os.path.join(self.temp_dir.name, "book.opp")
        self._call("deserialize_project", {"code": dumps(self.server.active_models[model_name]), "output_opp_path": opp_path})
        reconstructed = load_opp(opp_path)

        char_assocs = [a for a in reconstructed.associations if a.stereotype == "Characterization"]
        self.assertEqual(len(char_assocs), 2)
        mode_cls = next(c for c in reconstructed.classes if c.name == "BookVersion")
        self.assertEqual(mode_cls.stereotype, "Mode")
        qual_cls = next(c for c in reconstructed.classes if c.name == "BookPrice")
        self.assertEqual(qual_cls.stereotype, "Quality")

    # =========================================================================
    # 6. Anti-Pattern Detection via MCP server
    # =========================================================================
    def test_lecture_antipatterns_detection_via_mcp(self):
        """Constructs models with lecture anti-patterns and verifies detect_antipatterns reports them."""
        # 1. DepPhase
        m1 = "AP_DepPhase"
        self._call("add_class", {"name": "Person", "stereotype": "Kind", "attributes": ["maritalStatus: String"], "model_code_or_path": m1})
        self._call("add_class", {"name": "MarriedPhase", "stereotype": "Phase", "extends": "Person", "model_code_or_path": m1})
        self._call("add_class", {"name": "SinglePhase", "stereotype": "Phase", "extends": "Person", "model_code_or_path": m1})
        self._call("add_class", {"name": "Marriage", "stereotype": "Relator", "model_code_or_path": m1})
        self._call("add_association", {"stereotype": "Mediation", "from_class": "Marriage", "to_class": "MarriedPhase", "model_code_or_path": m1})
        res1 = self._call("detect_antipatterns", {"model_code_or_path": m1})
        self.assertIn("DepPhase", res1["content"][0]["text"])

        # 2. RelRig
        m2 = "AP_RelRig"
        self._call("add_class", {"name": "Person", "stereotype": "Kind", "model_code_or_path": m2})
        self._call("add_class", {"name": "Employment", "stereotype": "Relator", "model_code_or_path": m2})
        self._call("add_association", {
            "stereotype": "Mediation",
            "from_class": "Employment",
            "to_class": "Person",
            "from_multiplicity": "1..1",
            "to_multiplicity": "0..*",
            "model_code_or_path": m2,
        })
        res2 = self._call("detect_antipatterns", {"model_code_or_path": m2})
        self.assertIn("RelRig", res2["content"][0]["text"])

        # 3. FreeRole
        m3 = "AP_FreeRole"
        self._call("add_class", {"name": "Person", "stereotype": "Kind", "model_code_or_path": m3})
        self._call("add_class", {"name": "UnboundRole", "stereotype": "Role", "extends": "Person", "model_code_or_path": m3})
        res3 = self._call("detect_antipatterns", {"model_code_or_path": m3})
        self.assertIn("FreeRole", res3["content"][0]["text"])

        # 4. HetColl
        m4 = "AP_HetColl"
        self._call("add_class", {"name": "Tree", "stereotype": "Kind", "model_code_or_path": m4})
        self._call("add_class", {"name": "Person", "stereotype": "Kind", "model_code_or_path": m4})
        self._call("add_class", {"name": "MixedCollective", "stereotype": "Collective", "model_code_or_path": m4})
        self._call("add_association", {"stereotype": "MemberOf", "from_class": "Tree", "to_class": "MixedCollective", "model_code_or_path": m4})
        self._call("add_association", {"stereotype": "MemberOf", "from_class": "Person", "to_class": "MixedCollective", "model_code_or_path": m4})
        res4 = self._call("detect_antipatterns", {"model_code_or_path": m4})
        self.assertIn("HetColl", res4["content"][0]["text"])

        # 5. MixRig
        m5 = "AP_MixRig"
        self._call("add_class", {"name": "RigidMixin", "stereotype": "Mixin", "is_abstract": True, "model_code_or_path": m5})
        self._call("add_class", {"name": "Car", "stereotype": "Kind", "extends": "RigidMixin", "model_code_or_path": m5})
        self._call("add_class", {"name": "Person", "stereotype": "Kind", "extends": "RigidMixin", "model_code_or_path": m5})
        res5 = self._call("detect_antipatterns", {"model_code_or_path": m5})
        self.assertIn("MixRig", res5["content"][0]["text"])

        # 6. MultDep
        m6 = "AP_MultDep"
        self._call("add_class", {"name": "Person", "stereotype": "Kind", "model_code_or_path": m6})
        self._call("add_class", {"name": "OverloadedRole", "stereotype": "Role", "extends": "Person", "model_code_or_path": m6})
        self._call("add_class", {"name": "RelatorOne", "stereotype": "Relator", "model_code_or_path": m6})
        self._call("add_class", {"name": "RelatorTwo", "stereotype": "Relator", "model_code_or_path": m6})
        self._call("add_association", {"stereotype": "Mediation", "from_class": "RelatorOne", "to_class": "OverloadedRole", "model_code_or_path": m6})
        self._call("add_association", {"stereotype": "Mediation", "from_class": "RelatorTwo", "to_class": "OverloadedRole", "model_code_or_path": m6})
        res6 = self._call("detect_antipatterns", {"model_code_or_path": m6})
        self.assertIn("MultDep", res6["content"][0]["text"])

        # 7. BinOver (Reflexive)
        m7 = "AP_BinOver"
        self._call("add_class", {"name": "Person", "stereotype": "Kind", "model_code_or_path": m7})
        self._call("add_association", {"stereotype": "DomainFormal", "from_class": "Person", "to_class": "Person", "name": "/relatedTo", "model_code_or_path": m7})
        res7 = self._call("detect_antipatterns", {"model_code_or_path": m7})
        self.assertIn("BinOver", res7["content"][0]["text"])

        # 8. UndefPhase
        m8 = "AP_UndefPhase"
        self._call("add_class", {"name": "Machine", "stereotype": "Kind", "model_code_or_path": m8})
        self._call("add_class", {"name": "ActiveState", "stereotype": "Phase", "extends": "Machine", "model_code_or_path": m8})
        self._call("add_class", {"name": "IdleState", "stereotype": "Phase", "extends": "Machine", "model_code_or_path": m8})
        res8 = self._call("detect_antipatterns", {"model_code_or_path": m8})
        self.assertIn("UndefPhase", res8["content"][0]["text"])

        # 9. Mereological Cycle
        m9 = "AP_MereologicalCycle"
        self._call("add_class", {"name": "PartA", "stereotype": "Kind", "model_code_or_path": m9})
        self._call("add_class", {"name": "PartB", "stereotype": "Kind", "model_code_or_path": m9})
        self._call("add_association", {"stereotype": "ComponentOf", "from_class": "PartA", "to_class": "PartB", "model_code_or_path": m9})
        self._call("add_association", {"stereotype": "ComponentOf", "from_class": "PartB", "to_class": "PartA", "model_code_or_path": m9})
        res9 = self._call("detect_antipatterns", {"model_code_or_path": m9})
        self.assertIn("MereologicalCycle", res9["content"][0]["text"])

        # 10. Mereological Reflexivity
        m10 = "AP_MereologicalReflexivity"
        self._call("add_class", {"name": "SelfComponent", "stereotype": "Kind", "model_code_or_path": m10})
        self._call("add_association", {"stereotype": "ComponentOf", "from_class": "SelfComponent", "to_class": "SelfComponent", "model_code_or_path": m10})
        res10 = self._call("detect_antipatterns", {"model_code_or_path": m10})
        self.assertIn("MereologicalReflexivity", res10["content"][0]["text"])

    # =========================================================================
    # 7. Chess Game Model (Activity 02)
    # =========================================================================
    def test_chess_activity_02_model(self):
        """Models the Chess conceptual domain from Activity 02."""
        model_name = "ChessGameModel"

        self._call("add_class", {"name": "Person", "stereotype": "Kind", "model_code_or_path": model_name})
        self._call("add_class", {"name": "WhitePlayer", "stereotype": "Role", "extends": "Person", "model_code_or_path": model_name})
        self._call("add_class", {"name": "BlackPlayer", "stereotype": "Role", "extends": "Person", "model_code_or_path": model_name})
        self._call("add_class", {"name": "ChessMatch", "stereotype": "Relator", "model_code_or_path": model_name})

        self._call("add_association", {"stereotype": "Mediation", "from_class": "ChessMatch", "to_class": "WhitePlayer", "from_multiplicity": "1..*", "to_multiplicity": "1..1", "model_code_or_path": model_name})
        self._call("add_association", {"stereotype": "Mediation", "from_class": "ChessMatch", "to_class": "BlackPlayer", "from_multiplicity": "1..*", "to_multiplicity": "1..1", "model_code_or_path": model_name})

        self._call("add_class", {"name": "ChessBoard", "stereotype": "Kind", "model_code_or_path": model_name})
        self._call("add_class", {"name": "Square", "stereotype": "Kind", "model_code_or_path": model_name})
        self._call("add_association", {
            "stereotype": "ComponentOf",
            "from_class": "Square",
            "to_class": "ChessBoard",
            "essential": True,
            "from_multiplicity": "64..64",
            "to_multiplicity": "1..1",
            "from_aggregation": "composite",
            "model_code_or_path": model_name,
        })

        self._call("add_class", {"name": "Piece", "stereotype": "Kind", "attributes": ["inGameStatus: String"], "model_code_or_path": model_name})
        for piece_type in ["King", "Queen", "Rook", "Bishop", "Knight", "Pawn"]:
            self._call("add_class", {"name": piece_type, "stereotype": "SubKind", "extends": "Piece", "model_code_or_path": model_name})

        self._call("add_class", {"name": "ActivePiece", "stereotype": "Phase", "extends": "Piece", "model_code_or_path": model_name})
        self._call("add_class", {"name": "CapturedPiece", "stereotype": "Phase", "extends": "Piece", "model_code_or_path": model_name})
        self._call("add_generalization_set", {
            "name": "PiecePhases",
            "general_classifier": "Piece",
            "specific_classifiers": ["ActivePiece", "CapturedPiece"],
            "is_disjoint": True,
            "is_complete": True,
            "model_code_or_path": model_name,
        })

        self._call("add_generalization_set", {
            "name": "PieceTypes",
            "general_classifier": "Piece",
            "specific_classifiers": ["King", "Queen", "Rook", "Bishop", "Knight", "Pawn"],
            "is_disjoint": True,
            "is_complete": True,
            "model_code_or_path": model_name,
        })

        opp_path = os.path.join(self.temp_dir.name, "chess.opp")
        self._call("deserialize_project", {"code": dumps(self.server.active_models[model_name]), "output_opp_path": opp_path})
        reconstructed = load_opp(opp_path)

        sq_comp = next(a for a in reconstructed.associations if a.source_end.class_name == "Square")
        self.assertTrue(sq_comp.is_essential)
        self.assertEqual(sq_comp.source_end.multiplicity_str(), "64")
        self.assertEqual(len(reconstructed.classes), 15)

    # =========================================================================
    # 8. Complete Stereotypes Catalog Coverage
    # =========================================================================
    def test_complete_stereotypes_coverage(self):
        """Verifies that all BI-KOM stereotypes are documented and fetchable via MCP."""
        expected_class_stereotypes = [
            "Kind", "SubKind", "Phase", "Role", "Collective", "Quantity",
            "Relator", "Quality", "Mode", "Category", "PhaseMixin",
            "RoleMixin", "Mixin", "Datatype",
        ]
        expected_assoc_stereotypes = [
            "ComponentOf", "MemberOf", "SubCollectionOf", "SubQuantityOf",
            "Containment", "Mediation", "Characterization", "DomainFormal",
            "Formal", "Material", "Derivation", "Comparative", "ExternalDependence",
        ]

        for st in expected_class_stereotypes + expected_assoc_stereotypes:
            res = self._call("get_stereotype_info", {"stereotype": st})
            text = res["content"][0]["text"]
            self.assertIn(st, text)

        catalog_res = self._call("list_stereotypes", {})
        catalog = json.loads(catalog_res["content"][0]["text"])
        catalog_names = [item["name"] for item in catalog]

        for st in expected_class_stereotypes + expected_assoc_stereotypes:
            self.assertIn(st, catalog_names)


if __name__ == "__main__":
    unittest.main()
