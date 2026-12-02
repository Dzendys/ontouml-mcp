"""Comprehensive positive/negative tests for all 20 OntoUML anti-patterns,
structural/mereological axioms, and live cross-verification with OpenPonk OPOntoUMLValidator.
"""

from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path

import ontouml_bridge.live_client as live_client
from ontouml_bridge.antipatterns import ALL_ANTIPATTERN_CODES, check_model
from ontouml_bridge.dsl import parse_dsl
from ontouml_bridge.live_client import (
    detect_antipatterns_live,
    is_live_available,
    load_xmi_into_live,
    verify_live,
)
from ontouml_bridge.mcp_server import _normalize_openponk_code, run_verification
from ontouml_bridge.xmi_builder import build_xmi
from ontouml_bridge.converter import find_openponk_runtime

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


def _codes(dsl: str) -> set[str]:
    return {iss.code for iss in check_model(parse_dsl(dsl))}


class TestAntipatternsAll20AndAxioms(unittest.TestCase):
    # =========================================================================
    # 1. All 20 Official OntoUML Anti-Patterns (Positive & Negative)
    # =========================================================================

    def test_01_bin_over_positive_and_negative(self):
        bad = """
        package BinOverBad
        kind Person { attribute name: String }
        domainFormal relatedTo {
            from: Person [1..*]
            to: Person [1..*]
        }
        """
        self.assertIn("BinOver", _codes(bad))

        good = """
        package BinOverGood
        kind Person { attribute name: String }
        kind Organization { attribute orgName: String }
        domainFormal registeredIn {
            from: Person [1..1]
            to: Organization [1..1]
        }
        """
        self.assertNotIn("BinOver", _codes(good))

    def test_02_dec_int_positive_and_negative(self):
        bad = """
        package DecIntBad
        kind Animal
        kind Machine
        subKind Cyborg extends Animal, Machine
        """
        self.assertIn("DecInt", _codes(bad))

        good = """
        package DecIntGood
        category Agent [abstract=true]
        kind Animal extends Agent
        kind Machine extends Agent
        subKind DomesticAnimal extends Animal
        """
        self.assertNotIn("DecInt", _codes(good))

    def test_03_dep_phase_positive_and_negative(self):
        bad = """
        package DepPhaseBad
        kind Person { attribute maritalStatus: String }
        phase Married extends Person
        phase Single extends Person
        generalizationSet MaritalGS on Person {
            disjoint: true, complete: true, generalizations: [Married, Single]
        }
        relator Marriage
        mediation {
            from: Marriage [1..1]
            to: Married [1..1]
        }
        mediation {
            from: Marriage [1..1]
            to: Single [1..1]
        }
        """
        self.assertIn("DepPhase", _codes(bad))

        good = """
        package DepPhaseGood
        kind Person
        role Husband extends Person
        role Wife extends Person
        relator Marriage
        mediation {
            from: Marriage [1..1]
            to: Husband [1..1]
        }
        mediation {
            from: Marriage [1..1]
            to: Wife [1..1]
        }
        """
        self.assertEqual(_codes(good), set())

    def test_04_free_role_positive_and_negative(self):
        bad_unbound = """
        package FreeRoleBad
        kind Person
        role Student extends Person
        """
        self.assertIn("FreeRole", _codes(bad_unbound))

        bad_subrole = """
        package SubRoleBad
        kind Person
        role Employee extends Person
        role Manager extends Employee
        relator Contract
        mediation {
            from: Contract [1..*]
            to: Employee [1..1]
        }
        mediation {
            from: Contract [1..*]
            to: Person [1..1]
        }
        """
        self.assertIn("FreeRole", _codes(bad_subrole))

        good = """
        package FreeRoleGood
        kind Person
        kind School
        role Student extends Person
        role HostSchool extends School
        relator Enrollment
        mediation {
            from: Enrollment [0..1]
            to: Student [1..1]
        }
        mediation {
            from: Enrollment [1..*]
            to: HostSchool [1..1]
        }
        """
        self.assertEqual(_codes(good), set())

    def test_05_gs_rig_positive_and_negative(self):
        bad = """
        package GSRigBad
        kind Person
        kind Org
        subKind Citizen extends Person
        role Worker extends Person
        relator Job
        mediation {
            from: Job [1..*]
            to: Worker [1..1]
        }
        mediation {
            from: Job [1..*]
            to: Org [1..1]
        }
        generalizationSet MixedGS on Person {
            disjoint: true, complete: false, generalizations: [Citizen, Worker]
        }
        """
        self.assertIn("GSRig", _codes(bad))

        good = """
        package GSRigGood
        kind Person
        subKind Man extends Person
        subKind Woman extends Person
        generalizationSet GenderGS on Person {
            disjoint: true, complete: true, generalizations: [Man, Woman]
        }
        """
        self.assertNotIn("GSRig", _codes(good))

    def test_06_het_coll_positive_and_negative(self):
        bad = """
        package HetCollBad
        kind Tree
        kind Rock
        collective Forest
        memberOf {
            from: Forest [1..1]
            to: Tree [1..*]
        }
        memberOf {
            from: Forest [1..1]
            to: Rock [1..*]
        }
        """
        self.assertIn("HetColl", _codes(bad))

        good = """
        package HetCollGood
        kind Tree
        collective Forest
        memberOf {
            from: Forest [1..1]
            to: Tree [2..*]
        }
        """
        self.assertEqual(_codes(good), set())

    def test_07_homo_func_positive_and_negative(self):
        bad = """
        package HomoFuncBad
        kind Car
        kind Wheel
        componentOf {
            from: Car [1..1]
            to: Wheel [4..4]
        }
        """
        self.assertIn("HomoFunc", _codes(bad))

        good = """
        package HomoFuncGood
        kind Car
        kind Wheel
        kind Engine
        componentOf {
            from: Car [1..1]
            to: Wheel [4..4]
        }
        componentOf {
            from: Car [1..1]
            to: Engine [1..1]
        }
        """
        self.assertEqual(_codes(good), set())

    def test_08_imp_abs_positive_and_negative(self):
        bad = """
        package ImpAbsBad
        kind Person { attribute kindAttr: String }
        kind Organization { attribute orgAttr: String }
        subKind Man extends Person
        subKind Woman extends Person
        domainFormal interacts {
            from: Organization [1..1]
            to: Person [1..*]
        }
        """
        self.assertIn("ImpAbs", _codes(bad))

        good = """
        package ImpAbsGood
        kind Person { attribute kindAttr: String }
        kind Organization { attribute orgAttr: String }
        subKind Man extends Person
        subKind Woman extends Person
        domainFormal interacts {
            from: Organization [1..1]
            to: Person [1..1]
        }
        """
        self.assertNotIn("ImpAbs", _codes(good))

    def test_09_mix_iden_positive_and_negative(self):
        bad = """
        package MixIdenBad
        kind Person
        mixin SpecialPerson [abstract=true]
        subKind Adult extends Person, SpecialPerson
        subKind Minor extends Person, SpecialPerson
        """
        self.assertIn("MixIden", _codes(bad))

        good = """
        package MixIdenGood
        kind Person
        kind Company
        category LegalEntity [abstract=true]
        subKind Adult extends Person
        kind PersonWrap
        """
        # Better positive/negative: two distinct identity providers under Category
        good2 = """
        package MixIdenGood2
        category LegalAgent [abstract=true]
        kind Person extends LegalAgent
        kind Company extends LegalAgent
        """
        self.assertNotIn("MixIden", _codes(good2))

    def test_10_mix_rig_positive_and_negative(self):
        bad = """
        package MixRigBad
        mixin Movable [abstract=true]
        kind Car extends Movable
        kind Bike extends Movable
        """
        self.assertIn("MixRig", _codes(bad))

        good = """
        package MixRigGood
        mixin Insured [abstract=true]
        kind Car extends Insured
        kind Person
        kind Insurer
        role Driver extends Person, Insured
        relator Policy
        mediation {
            from: Policy [1..1]
            to: Driver [1..1]
        }
        mediation {
            from: Policy [1..1]
            to: Insurer [1..1]
        }
        """
        self.assertNotIn("MixRig", _codes(good))

    def test_11_mult_dep_positive_and_negative(self):
        bad = """
        package MultDepBad
        kind Person
        role Worker extends Person
        relator JobA
        relator JobB
        mediation {
            from: JobA [1..*]
            to: Worker [1..1]
        }
        mediation {
            from: JobB [1..*]
            to: Worker [1..1]
        }
        """
        self.assertIn("MultDep", _codes(bad))

        good = """
        package MultDepGood
        kind Person
        kind Org
        role Worker extends Person
        role Employer extends Org
        relator Job
        mediation {
            from: Job [0..1]
            to: Worker [1..1]
        }
        mediation {
            from: Job [1..*]
            to: Employer [1..1]
        }
        """
        self.assertEqual(_codes(good), set())

    def test_12_part_over_positive_and_negative(self):
        bad = """
        package PartOverBad
        kind Organization
        subKind DeptA extends Organization
        subKind DeptB extends Organization
        kind Office
        componentOf {
            from: DeptA [1..1]
            to: Office [1..1]
        }
        componentOf {
            from: DeptB [1..1]
            to: Office [1..1]
        }
        """
        self.assertIn("PartOver", _codes(bad))

        good = """
        package PartOverGood
        kind Organization
        subKind DeptA extends Organization
        subKind DeptB extends Organization
        generalizationSet DeptGS on Organization {
            disjoint: true, complete: false, generalizations: [DeptA, DeptB]
        }
        kind Office
        componentOf {
            from: DeptA [1..1]
            to: Office [1..1]
        }
        componentOf {
            from: DeptB [1..1]
            to: Office [1..1]
        }
        """
        self.assertNotIn("PartOver", _codes(good))

    def test_13_rel_comp_positive_and_negative(self):
        bad = """
        package RelCompBad
        kind Person { attribute id: String }
        kind Task { attribute code: String }
        domainFormal worksOn {
            from: Person [1..1]
            to: Task [1..*]
        }
        domainFormal dependsOn {
            from: Task [1..1]
            to: Task [1..1]
        }
        """
        self.assertIn("RelComp", _codes(bad))

        good = """
        package RelCompGood
        kind Person { attribute id: String }
        kind Task { attribute code: String }
        domainFormal worksOn {
            from: Person [1..1]
            to: Task [1..1]
        }
        """
        self.assertNotIn("RelComp", _codes(good))

    def test_14_rel_over_positive_and_negative(self):
        bad = """
        package RelOverBad
        kind Person
        role Seller extends Person
        role Buyer extends Person
        relator Sale
        mediation {
            from: Sale [1..*]
            to: Seller [1..*]
        }
        mediation {
            from: Sale [1..*]
            to: Buyer [1..*]
        }
        """
        self.assertIn("RelOver", _codes(bad))

        good = """
        package RelOverGood
        kind Person
        role Seller extends Person
        role Buyer extends Person
        generalizationSet TradeRoleGS on Person {
            disjoint: true, complete: false, generalizations: [Seller, Buyer]
        }
        relator Sale
        mediation {
            from: Sale [1..*]
            to: Seller [1..1]
        }
        mediation {
            from: Sale [1..*]
            to: Buyer [1..1]
        }
        """
        self.assertNotIn("RelOver", _codes(good))

    def test_15_rel_rig_positive_and_negative(self):
        bad = """
        package RelRigBad
        kind Person
        kind Org
        relator Employment
        mediation {
            from: Employment [1..*]
            to: Person [1..1]
        }
        mediation {
            from: Employment [1..*]
            to: Org [1..1]
        }
        """
        self.assertIn("RelRig", _codes(bad))

        good = """
        package RelRigGood
        kind Person
        kind Org
        role Employee extends Person
        role Employer extends Org
        relator Employment
        mediation {
            from: Employment [0..1]
            to: Employee [1..1]
        }
        mediation {
            from: Employment [1..*]
            to: Employer [1..1]
        }
        """
        self.assertEqual(_codes(good), set())

    def test_16_rel_spec_positive_and_negative(self):
        bad = """
        package RelSpecBad
        kind Person { attribute p: String }
        kind Company { attribute c: String }
        subKind Manager extends Person
        domainFormal worksAt {
            from: Person [1..1]
            to: Company [1..1]
        }
        domainFormal leadsAt {
            from: Manager [1..1]
            to: Company [1..1]
        }
        """
        self.assertIn("RelSpec", _codes(bad))

        good = """
        package RelSpecGood
        kind Person { attribute p: String }
        kind Company { attribute c: String }
        domainFormal worksAt {
            from: Person [1..1]
            to: Company [1..1]
        }
        """
        self.assertNotIn("RelSpec", _codes(good))

    def test_17_rep_rel_positive_and_negative(self):
        bad = """
        package RepRelBad
        kind Person
        kind Hospital
        role Patient extends Person
        role Provider extends Hospital
        relator Consultation
        mediation {
            from: Consultation [0..*]
            to: Patient [1..1]
        }
        mediation {
            from: Consultation [0..*]
            to: Provider [1..1]
        }
        """
        self.assertIn("RepRel", _codes(bad))

        good = """
        package RepRelGood
        kind Person
        kind Hospital
        role Patient extends Person
        role Provider extends Hospital
        relator Consultation
        mediation {
            from: Consultation [0..1]
            to: Patient [1..1]
        }
        mediation {
            from: Consultation [0..*]
            to: Provider [1..1]
        }
        """
        self.assertEqual(_codes(good), set())

    def test_18_undef_formal_positive_and_negative(self):
        bad = """
        package UndefFormalBad
        kind Person
        kind Car
        domainFormal owns {
            from: Person [1..1]
            to: Car [1..1]
        }
        """
        self.assertIn("UndefFormal", _codes(bad))

        good = """
        package UndefFormalGood
        kind Person { attribute age: Integer }
        kind Car { attribute year: Integer }
        domainFormal olderThan {
            from: Person [1..1]
            to: Car [1..1]
        }
        """
        self.assertEqual(_codes(good), set())

    def test_19_undef_phase_positive_and_negative(self):
        bad = """
        package UndefPhaseBad
        kind Person
        phase Child extends Person
        phase Adult extends Person
        generalizationSet AgeGS on Person {
            disjoint: true, complete: true, generalizations: [Child, Adult]
        }
        """
        self.assertIn("UndefPhase", _codes(bad))

        good = """
        package UndefPhaseGood
        kind Person { attribute age: Integer }
        phase Child extends Person
        phase Adult extends Person
        generalizationSet AgeGS on Person {
            disjoint: true, complete: true, generalizations: [Child, Adult]
        }
        """
        self.assertEqual(_codes(good), set())

    def test_20_whole_over_positive_and_negative(self):
        bad = """
        package WholeOverBad
        kind Engine
        subKind DieselEngine extends Engine
        subKind TurboEngine extends Engine
        kind Car
        componentOf {
            from: Car [1..1]
            to: DieselEngine [1..1]
        }
        componentOf {
            from: Car [1..1]
            to: TurboEngine [1..1]
        }
        """
        self.assertIn("WholeOver", _codes(bad))

        good = """
        package WholeOverGood
        kind Engine
        subKind DieselEngine extends Engine
        subKind ElectricEngine extends Engine
        generalizationSet EngineGS on Engine {
            disjoint: true, complete: false, generalizations: [DieselEngine, ElectricEngine]
        }
        kind Car
        componentOf {
            from: Car [1..1]
            to: DieselEngine [1..1]
        }
        componentOf {
            from: Car [1..1]
            to: ElectricEngine [1..1]
        }
        """
        self.assertNotIn("WholeOver", _codes(good))

    # =========================================================================
    # 2. Structural & Mereological Axioms
    # =========================================================================

    def test_structural_and_mereological_axioms(self):
        self.assertIn("MereologicalCycle", _codes("""
        package Cycle
        kind A
        kind B
        componentOf {
            from: A [1..1]
            to: B [1..1]
        }
        componentOf {
            from: B [1..1]
            to: A [1..1]
        }
        """))

        self.assertIn("MereologicalReflexivity", _codes("""
        package Refl
        kind Node
        componentOf {
            from: Node [1..1]
            to: Node [1..1]
        }
        """))

        self.assertIn("MissingPhasePartition", _codes("""
        package MissGS
        kind Person { attribute age: Integer }
        phase Young extends Person
        phase Old extends Person
        """))

        self.assertIn("IncompletePhasePartition", _codes("""
        package IncGS
        kind Person { attribute age: Integer }
        phase Young extends Person
        phase Old extends Person
        generalizationSet GS on Person {
            disjoint: true, complete: false, generalizations: [Young, Old]
        }
        """))

        self.assertIn("SolitaryPhase", _codes("""
        package Solitary
        kind Person { attribute age: Integer }
        phase Young extends Person
        generalizationSet GS on Person {
            disjoint: true, complete: true, generalizations: [Young]
        }
        """))

        self.assertIn("OrphanPhase", _codes("""
        package Orphan
        phase OrphanState
        """))

        self.assertIn("NoIdentityProvider", _codes("""
        package NoId
        subKind LonelySubKind
        """))

        self.assertIn("MultipleIdentityProviders", _codes("""
        package MultiId
        kind A
        kind B
        subKind C extends A, B
        """))

        self.assertIn("IdentityProviderSpecializesIdentityProvider", _codes("""
        package IdSpecId
        kind Parent
        kind Child extends Parent
        """))

        self.assertIn("RigiditySpecializationViolation", _codes("""
        package RigViol
        kind Person
        role Student extends Person
        subKind RigidChild extends Student
        """))

        self.assertIn("NonSortalNotAbstract", _codes("""
        package NonAbstractCat
        category Entity
        """))

        self.assertIn("SubCollectionOfNonCollective", _codes("""
        package SubCollErr
        kind A
        collective B
        subCollectionOf {
            from: A [1..1]
            to: B [1..1]
        }
        """))

        self.assertIn("SubQuantityOfNonQuantity", _codes("""
        package SubQuantErr
        kind A
        quantity B
        subQuantityOf [essential=true] {
            from: A [1..1]
            to: B [1..1]
        }
        """))

        self.assertIn("SubQuantityNotEssential", _codes("""
        package SubQuantNoEss
        quantity Water
        quantity Wine
        subQuantityOf {
            from: Wine [1..1]
            to: Water [1..1]
        }
        """))

        self.assertIn("ContainmentWithoutQuantity", _codes("""
        package ContErr
        kind Box
        kind Toy
        containment {
            from: Box [1..1]
            to: Toy [1..1]
        }
        """))

        self.assertIn("CharacterizationNonAspect", _codes("""
        package CharNonAspect
        kind Person
        kind Car
        characterization {
            from: Person [1..1]
            to: Car [1..1]
        }
        """))

        self.assertIn("CharacterizationBearerMultiplicity", _codes("""
        package CharMult
        kind Person
        quality Weight
        characterization {
            from: Weight [1..1]
            to: Person [0..*]
        }
        """))

        self.assertIn("ModalMultiplicityViolation", _codes("""
        package ModalViol
        kind Car
        kind Engine
        componentOf [essential=true] {
            from: Car [1..1]
            to: Engine [0..1]
        }
        """))

        self.assertIn("RelatorInsufficientMediations", _codes("""
        package RelInsuff
        kind Person
        role Worker extends Person
        relator SoloContract
        mediation {
            from: SoloContract [1..1]
            to: Worker [1..1]
        }
        """))

    # =========================================================================
    # 3. Cross-Verification Against Headless Pharo OPOntoUMLValidator
    # =========================================================================

    def test_cross_verification_with_headless_openponk(self):
        rt = _find_runtime()
        self.assertIsNotNone(rt, "OpenPonk Pharo runtime must be available")
        pharo_bin, image_path = rt
        port = _alloc_free_port()

        st_script = f"""
| proj model wb |
model := OPUMLPackage new name: 'CrossVerifyInit'.
proj := OPProject named: 'CrossVerifyProj'.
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
            self.assertTrue(
                is_live_available(port=port, timeout=0.5, max_age=0.0),
                "Headless Pharo OPLiveSyncServer failed to start",
            )

            # Representative model exercising lecture + non-lecture anti-patterns:
            # DepPhase, RelRig, HetColl, MixRig, DecInt, GSRig, HomoFunc, RepRel, UndefFormal, MixIden
            dsl = """
            package CrossCheckModel

            kind Person
            kind Dog
            kind Org

            phase Married extends Person
            phase Single extends Person
            generalizationSet MaritalGS on Person {
                disjoint: true, complete: true, generalizations: [Married, Single]
            }

            relator Marriage
            mediation {
                from: Marriage [1..1]
                to: Married [1..1]
            }
            mediation {
                from: Marriage [1..1]
                to: Person [1..1]
            }

            collective MixedGroup
            memberOf {
                from: MixedGroup [1..1]
                to: Person [1..*]
            }
            memberOf {
                from: MixedGroup [1..1]
                to: Dog [1..*]
            }

            mixin SomeMixin [abstract=true]
            subKind RigidChildA extends Person, SomeMixin
            subKind RigidChildB extends Person, SomeMixin

            subKind MultiParentChild extends Org, Dog

            role Worker extends Person
            generalizationSet MixedGS on Person {
                disjoint: true, complete: false, generalizations: [RigidChildA, Worker]
            }

            kind Car
            kind Wheel
            componentOf {
                from: Car [1..1]
                to: Wheel [4..4]
            }

            role Customer extends Person
            role Vendor extends Org
            relator Deal
            mediation {
                from: Deal [0..*]
                to: Customer [1..1]
            }
            mediation {
                from: Deal [0..*]
                to: Vendor [1..1]
            }

            domainFormal olderThan {
                from: Person [1..1]
                to: Dog [1..1]
            }
            """
            model = parse_dsl(dsl)
            load_xmi_into_live(build_xmi(model), name="CrossCheckModel", layout=False, port=port)

            py_res = run_verification(dsl, engine="python", antipatterns_only=True)
            py_codes = {i["code"] for i in py_res["issues"]}

            op_ap_raw = detect_antipatterns_live(port=port)
            op_ap_codes = {_normalize_openponk_code(i.get("code")) for i in op_ap_raw.get("issues", [])}

            combined_ap = run_verification("live", engine="combined", antipatterns_only=True)
            combined_ver = run_verification("live", engine="combined", antipatterns_only=False)

            expected = {
                "DepPhase",
                "RelRig",
                "HetColl",
                "MixRig",
                "DecInt",
                "GSRig",
                "HomoFunc",
                "RepRel",
                "UndefFormal",
                "MixIden",
            }
            self.assertTrue(expected.issubset(py_codes), f"Python missing: {expected - py_codes}")
            self.assertTrue(expected.issubset(op_ap_codes), f"OpenPonk missing: {expected - op_ap_codes}")

            # Verify combined engine reports Python+OpenPonk agreement
            agreed_codes = {
                i["code"]
                for i in combined_ap["issues"]
                if i["source"] == "Python+OpenPonk"
            }
            self.assertTrue(expected.issubset(agreed_codes), f"Combined agreement missing: {expected - agreed_codes}")
            self.assertGreater(len(combined_ver["issues"]), 0)
            # Ensure verify endpoint also works cleanly
            op_ver_raw = verify_live(port=port)
            self.assertEqual(op_ver_raw.get("status"), "ok")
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

    def test_all_22_codes_constant_covered(self):
        self.assertEqual(len(ALL_ANTIPATTERN_CODES), 22)


if __name__ == "__main__":
    unittest.main()
