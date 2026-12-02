"""OntoUML Domain Knowledge, System Prompts, and Reference Documentation.

Comprehensive ontological reference for OntoUML class and relationship
stereotypes, mereological relations, modal dependencies, and all 20 official
OntoUML anti-patterns plus mereological structural axioms.
Synthesizes foundational concepts from the Unified Foundational Ontology (UFO),
the official OntoUML specification (ontouml.readthedocs.io), and FIT CTU
BI-KOM course materials.
"""

from __future__ import annotations

from typing import Any, Dict, List


STEREOTYPES_CATALOG: Dict[str, Dict[str, Any]] = {
    # Sortal Identity Providers
    "Kind": {
        "name": "Kind",
        "category": "Sortal",
        "rigidity": "+R (Rigid)",
        "provides_identity": True,
        "is_abstract": False,
        "relational_dep": False,
        "existential_dep": False,
        "description": (
            "Rigid sortal that provides a uniform principle of identity for its instances. "
            "Forms the ultimate root of a sortal identity backbone. Every physical or social "
            "individual is an instance of exactly one Kind throughout its entire existence."
        ),
        "rules": [
            "Cannot specialize another sortal (Kind, SubKind, Phase, Role, Collective, Quantity, Relator, Quality, Mode).",
            "Cannot specialize anti-rigid types (Phase, Role, PhaseMixin, RoleMixin).",
            "Can only specialize Categories or Mixins.",
            "Must be the single identity provider for all its descendant SubKinds, Phases, and Roles.",
        ],
        "examples": ["Person", "Car", "Organization", "Animal", "Building"],
    },
    "SubKind": {
        "name": "SubKind",
        "category": "Sortal",
        "rigidity": "+R (Rigid)",
        "provides_identity": False,
        "is_abstract": False,
        "relational_dep": False,
        "existential_dep": False,
        "description": (
            "Rigid sortal that carries the principle of identity from an ancestor Kind. "
            "Represents a permanent, essential specialization of a Kind across all possible worlds."
        ),
        "rules": [
            "Must have exactly one identity provider ancestor (e.g., Kind, Collective, Quantity, Relator).",
            "Cannot specialize anti-rigid types (Phase, Role, RoleMixin, PhaseMixin).",
            "Cannot specialize a non-sortal without also inheriting from an identity provider.",
            "Instances cannot transition in or out of a SubKind during their lifetime.",
        ],
        "examples": ["Man", "Woman", "Truck", "Sedan", "ElectricCar"],
    },
    "Collective": {
        "name": "Collective",
        "category": "Sortal",
        "rigidity": "+R (Rigid)",
        "provides_identity": True,
        "is_abstract": False,
        "relational_dep": False,
        "existential_dep": False,
        "description": (
            "Rigid sortal that provides its own principle of identity and is composed of "
            "homogeneous members playing uniform roles, bound by a unifying relation."
        ),
        "rules": [
            "Must have at least 2 members (weak supplementation).",
            "Connected to members via 'MemberOf' and to sub-collectives via 'SubCollectionOf'.",
            "Must be homogeneous (members share the same role/kind); heterogeneous memberOf links trigger HetColl.",
            "Cannot specialize other identity providers or anti-rigid types.",
        ],
        "examples": ["CarFleet", "Forest", "Orchestra", "Committee", "DeckOfCards"],
    },
    "Quantity": {
        "name": "Quantity",
        "category": "Sortal",
        "rigidity": "+R (Rigid)",
        "provides_identity": True,
        "is_abstract": False,
        "relational_dep": False,
        "existential_dep": False,
        "description": (
            "Rigid sortal representing a continuous, uncountable, homogeneous substance, fluid, "
            "or matter. Portions of a Quantity are of the same type as the whole."
        ),
        "rules": [
            "Decomposed using 'SubQuantityOf' (portion of substance to larger volume).",
            "SubQuantityOf relations are transitive, non-shareable, and strictly {essential} 1:1 on the part end.",
            "Associated with containers or substance bearers via 'Containment' (1:1).",
        ],
        "examples": ["Wine", "Water", "Clay", "Gasoline", "Blood", "Sand"],
    },
    "Relator": {
        "name": "Relator",
        "category": "Sortal",
        "rigidity": "+R (Rigid)",
        "provides_identity": True,
        "is_abstract": False,
        "relational_dep": False,
        "existential_dep": True,
        "description": (
            "Rigid sortal acting as the truthmaker and relational foundation for material relations. "
            "Reifies bilateral or multilateral social, legal, or physical commitments, obligations, "
            "and claims."
        ),
        "rules": [
            "Must have 'Mediation' associations to at least two distinct individuals (sum of opposite-end min cardinalities >= 2).",
            "Connecting directly to a rigid type via Mediation triggers RelRig (introduce a Role or RoleMixin).",
            "Material relations (/employedAt, /marriedTo) are derived views of the Relator via Derivation.",
        ],
        "examples": ["EmploymentContract", "Marriage", "RentalAgreement", "CourseEnrollment"],
    },
    "Phase": {
        "name": "Phase",
        "category": "Sortal",
        "rigidity": "-R (Anti-Rigid)",
        "provides_identity": False,
        "is_abstract": False,
        "relational_dep": False,
        "existential_dep": False,
        "description": (
            "Anti-rigid sortal carrying identity from a Kind, whose instantiation is contingent "
            "upon intrinsic, state-based conditions of the entity."
        ),
        "rules": [
            "Must form a {disjoint, complete} Phase Partition Generalization Set with at least 2 sibling Phases.",
            "Must be backed by an intrinsic discriminator attribute or characterized Quality/Mode (otherwise UndefPhase).",
            "Cannot have Mediation to a Relator (otherwise DepPhase; must be a Role instead).",
            "Cannot be a direct subtype of Role or RoleMixin, nor supertype of rigid/non-sortal types.",
        ],
        "examples": ["Child", "Adult", "Senior", "OperationalCar", "DamagedCar"],
    },
    "Role": {
        "name": "Role",
        "category": "Sortal",
        "rigidity": "-R (Anti-Rigid)",
        "provides_identity": False,
        "is_abstract": False,
        "relational_dep": True,
        "existential_dep": False,
        "description": (
            "Anti-rigid sortal carrying identity from a Kind, whose instantiation depends "
            "on an external relational context (participation in a relation mediated by a Relator)."
        ),
        "rules": [
            "Must have a relational dependency (Mediation, Material, ComponentOf, MemberOf, or SubCollectionOf with min multiplicity >= 1, or inherit from a Role/RoleMixin with one).",
            "A sub-role adding no new relational dependency or derivation triggers FreeRole.",
            "Mediating multiple unrelated relators triggers MultDep (split into orthogonal roles).",
        ],
        "examples": ["Student", "Professor", "Employee", "Customer", "Patient", "Driver"],
    },
    "Quality": {
        "name": "Quality",
        "category": "Aspect",
        "rigidity": "+R (Rigid)",
        "provides_identity": True,
        "is_abstract": False,
        "relational_dep": False,
        "existential_dep": True,
        "description": (
            "Intrinsic aspect of an entity whose values map into a structured value space "
            "(perceivable, non-perceivable, or nominal Quality Space/Dimension)."
        ),
        "rules": [
            "Inherently exists in a single bearer via 'Characterization' (multiplicity strictly 1..1 on bearer end).",
            "Can be structured via 'Structuration' to a value space / Datatype.",
            "Cannot migrate between bearers or specialize anti-rigid/other sortal types.",
        ],
        "examples": ["Color", "Weight", "Height", "Temperature", "MarketPrice"],
    },
    "Mode": {
        "name": "Mode",
        "category": "Aspect",
        "rigidity": "+R (Rigid)",
        "provides_identity": True,
        "is_abstract": False,
        "relational_dep": False,
        "existential_dep": True,
        "description": (
            "Intrinsic aspect of an entity that does NOT have a structured value space. "
            "Represents particular dispositions, skills, cognitive states, symptoms, or liabilities."
        ),
        "rules": [
            "Connected to its single bearer via 'Characterization' (multiplicity strictly 1..1 on bearer end).",
            "Cannot migrate between bearers or specialize anti-rigid/other sortal types.",
        ],
        "examples": ["EnglishFluency", "BackPain", "DebtLiability", "DrivingSkill"],
    },

    # Non-Sortals (Dispersive Types)
    "Category": {
        "name": "Category",
        "category": "Non-Sortal",
        "rigidity": "+R (Rigid)",
        "provides_identity": False,
        "is_abstract": True,
        "relational_dep": False,
        "existential_dep": False,
        "description": (
            "Rigid, abstract non-sortal that groups entities of multiple distinct Kinds based on "
            "common essential characteristics. Does not provide an identity principle."
        ),
        "rules": [
            "Must be abstract (isAbstract = true; no direct instances).",
            "Cannot specialize any sortal or anti-rigid type.",
            "Specialized by multiple Kinds or SubKinds; subtypes must form a {disjoint} generalization set.",
        ],
        "examples": ["Agent", "PhysicalObject", "LivingBeing", "Asset"],
    },
    "RoleMixin": {
        "name": "RoleMixin",
        "category": "Non-Sortal",
        "rigidity": "-R (Anti-Rigid)",
        "provides_identity": False,
        "is_abstract": True,
        "relational_dep": True,
        "existential_dep": False,
        "description": (
            "Anti-rigid, abstract non-sortal representing a common relational role played by "
            "entities belonging to different Kinds (e.g., both Persons and Companies can be Customers)."
        ),
        "rules": [
            "Must be abstract (isAbstract = true).",
            "Cannot specialize sortals; cannot have rigid or semi-rigid descendants.",
            "Connected via 'Mediation' to a Relator and specialized by kind-specific Roles (or Role of a Category).",
        ],
        "examples": ["Customer", "Borrower", "InsuredEntity", "ContractParty"],
    },
    "PhaseMixin": {
        "name": "PhaseMixin",
        "category": "Non-Sortal",
        "rigidity": "-R (Anti-Rigid)",
        "provides_identity": False,
        "is_abstract": True,
        "relational_dep": False,
        "existential_dep": False,
        "description": (
            "Anti-rigid, abstract non-sortal representing a common intrinsic state shared by "
            "entities belonging to different Kinds (e.g., living vs. deceased across humans and animals)."
        ),
        "rules": [
            "Must be abstract (isAbstract = true).",
            "Must form a {disjoint, complete} partition with complementary PhaseMixins.",
            "Cannot specialize sortals or RoleMixin; cannot have rigid or semi-rigid descendants.",
        ],
        "examples": ["LivingEntity", "DeceasedEntity", "Preschooler"],
    },
    "Mixin": {
        "name": "Mixin",
        "category": "Non-Sortal",
        "rigidity": "Semi-Rigid",
        "provides_identity": False,
        "is_abstract": True,
        "relational_dep": False,
        "existential_dep": False,
        "description": (
            "Semi-rigid, abstract non-sortal representing properties that are essential (rigid) for "
            "some of its subtypes, but accidental (anti-rigid) for others."
        ),
        "rules": [
            "Must be abstract (isAbstract = true).",
            "Can only specialize Category or another Mixin.",
            "Must have at least one rigid and at least one anti-rigid descendant (otherwise MixRig), spanning >1 identity principle (otherwise MixIden).",
        ],
        "examples": ["InsuredItem", "Seatable", "MusicalInstrument"],
    },
    "Datatype": {
        "name": "Datatype",
        "category": "ValueType",
        "rigidity": "+R (Rigid)",
        "provides_identity": False,
        "is_abstract": False,
        "relational_dep": False,
        "existential_dep": False,
        "description": (
            "A structured value type or data structure without an independent principle of identity. "
            "Instances are defined solely by their values and attributes."
        ),
        "rules": [
            "Does not participate as an identity provider.",
            "Used to type attributes and quality value spaces (e.g., Address, Dimensions, Coordinates, RGBColor).",
        ],
        "examples": ["Address", "Dimensions", "Coordinates", "RGBColor"],
    },

    # Associations
    "ComponentOf": {
        "name": "ComponentOf",
        "category": "Mereology",
        "description": (
            "Part-whole relation connecting heterogeneous functional components to a functional complex. "
            "Components play distinct functional roles within the whole. Not generally transitive."
        ),
        "rules": [
            "Connects functional complexes (e.g., Engine componentOf Car).",
            "A single ComponentOf with part min >= 2 and no other parts triggers HomoFunc.",
            "Supports modal tags: {essential}, {inseparable}, {immutablePart}, {immutableWhole} (require min multiplicity >= 1).",
        ],
        "examples": ["Engine componentOf Car", "Heart componentOf Person", "CPU componentOf Computer"],
    },
    "MemberOf": {
        "name": "MemberOf",
        "category": "Mereology",
        "description": (
            "Part-whole relation connecting an individual member (functional complex or Collective) to a "
            "homogeneous Collective. Intransitive."
        ),
        "rules": [
            "Whole must be a Collective.",
            "Members must be homogeneous; multiple distinct member kinds trigger HetColl.",
        ],
        "examples": ["Tree memberOf Forest", "Person memberOf Committee", "Player memberOf Team"],
    },
    "SubCollectionOf": {
        "name": "SubCollectionOf",
        "category": "Mereology",
        "description": (
            "Part-whole relation connecting a sub-collective to a super-collective. "
            "Transitive; preserves membership transitivity when composed with MemberOf."
        ),
        "rules": [
            "Both source and target must be Collectives.",
            "Maximum cardinality on the part end must be 1.",
        ],
        "examples": ["WorkingGroup subCollectionOf Committee", "Department subCollectionOf Faculty"],
    },
    "SubQuantityOf": {
        "name": "SubQuantityOf",
        "category": "Mereology",
        "description": (
            "Part-whole relation connecting a portion of continuous matter to a larger volume. "
            "Transitive, non-shareable, and strictly essential."
        ),
        "rules": [
            "Both source and target must be Quantities.",
            "Must be non-shareable, marked {essential}, and have multiplicity 1 on the part end.",
        ],
        "examples": ["Alcohol subQuantityOf Wine", "WaterInPuddle subQuantityOf Lake"],
    },
    "Containment": {
        "name": "Containment",
        "category": "Mereology",
        "description": (
            "Relation connecting a continuous substance ('Quantity') to a container or physical "
            "object ('Kind'), or physical matter forming an object. Intransitive."
        ),
        "rules": [
            "Connects Quantity to a Kind container/object.",
            "Standard multiplicity is 1:1 (model empty/filled container states via Phases).",
        ],
        "examples": ["Wine containment Bottle", "Clay containment Statue", "Fuel containment Tank"],
    },
    "Mediation": {
        "name": "Mediation",
        "category": "Relational",
        "description": (
            "Existential dependency relation (non-functional inherence) between a Relator and a "
            "participating entity (typically a Role or RoleMixin)."
        ),
        "rules": [
            "Connects Relator to participating sortals/role-mixins.",
            "Mediated end must have minimum multiplicity >= 1.",
            "Mediation directly to a rigid type triggers RelRig; to a Phase triggers DepPhase.",
        ],
        "examples": ["Marriage mediation Husband", "EmploymentContract mediation Employee"],
    },
    "Characterization": {
        "name": "Characterization",
        "category": "Aspectual",
        "description": (
            "Inherent existence relation connecting an intrinsic aspect (Quality or Mode) to its bearer. "
            "The aspect cannot exist without its bearer and cannot migrate."
        ),
        "rules": [
            "Connects Quality or Mode to its bearer.",
            "Multiplicity on the bearer end is strictly 1..1.",
        ],
        "examples": ["Car characterization Color", "Person characterization EnglishFluency"],
    },
    "Structuration": {
        "name": "Structuration",
        "category": "Aspectual",
        "description": (
            "Relation structuring a Quality (or Mode) by associating it with a Quality Space / Datatype."
        ),
        "rules": [
            "Connects Quality (0..*) to its value structure / Datatype (1..1).",
        ],
        "examples": ["Color structuration RGBSpace"],
    },
    "DomainFormal": {
        "name": "DomainFormal",
        "category": "Relational",
        "description": (
            "Formal relation between two entities derived directly from their intrinsic qualities "
            "without an external relator (e.g., /heavierThan, /olderThan)."
        ),
        "rules": [
            "Derived from qualities/attributes of both endpoints (denoted with '/').",
            "Missing qualities/attributes on both sides triggers UndefFormal.",
        ],
        "examples": ["/olderThan", "/heavierThan", "/isSiblingOf"],
    },
    "Formal": {
        "name": "Formal",
        "category": "Relational",
        "description": (
            "Domain Comparative Formal Relation between two entities reducible to comparing intrinsic "
            "quality values (alias for DomainFormal)."
        ),
        "rules": [
            "Derived from qualities/attributes of both endpoints (denoted with '/').",
            "Missing qualities/attributes on both sides triggers UndefFormal.",
        ],
        "examples": ["/olderThan", "/heavierThan", "/isSiblingOf"],
    },
    "Comparative": {
        "name": "Comparative",
        "category": "Relational",
        "description": "Comparative formal relation ordering or comparing qualities between entities.",
        "rules": ["Always derived from qualities of related types."],
        "examples": ["/heavierThan", "/tallerThan"],
    },
    "ExternalDependence": {
        "name": "ExternalDependence",
        "category": "Relational",
        "description": "External dependence relation between an intrinsic moment (Mode/Quality) and an external entity.",
        "rules": ["Connects dependent mode/quality to its external target."],
        "examples": ["Skill depends on Instrument"],
    },
    "Material": {
        "name": "Material",
        "category": "Relational",
        "description": (
            "Derived material relation between two entities whose truthmaker is a Relator "
            "(e.g., /employedAt, /marriedTo). Cardinalities collapse by derivation."
        ),
        "rules": [
            "Derived from a Relator via Derivation.",
            "Denoted with a slash '/'.",
        ],
        "examples": ["/employedAt", "/marriedTo", "/enrolledIn"],
    },
    "Derivation": {
        "name": "Derivation",
        "category": "Relational",
        "description": (
            "Dependency link connecting a derived Material relation to the Relator that serves as its truthmaker."
        ),
        "rules": [
            "Connects a Material relation to a Relator class.",
        ],
        "examples": ["Derivation connecting /marriedTo and Marriage relator"],
    },
}


ANTIPATTERNS_CATALOG: Dict[str, Dict[str, Any]] = {
    # ------------------------------------------------------------------
    # 8 Core BI-KOM Lecture 05 Anti-Patterns (scope="core-lecture")
    # ------------------------------------------------------------------
    "BinOver": {
        "code": "BinOver",
        "name": "Binary Relation Between Overlapping Types",
        "scope": "core-lecture",
        "symptom": (
            "A binary association connects types whose extensions can overlap (same class, "
            "ancestor/descendant, sibling sortals/relators/modes without {disjoint}, or mixins sharing a sortal)."
        ),
        "risk": (
            "Allows an entity to enter a relationship with itself (e.g., Person parentOf Person, "
            "Person marriedTo Person) without explicit reflexivity/anti-reflexivity semantics."
        ),
        "detection": (
            "Association where source and target are equal, in an inheritance chain, share a common "
            "identity provider/supertype without a {disjoint} generalization set, or are overlapping mixins."
        ),
        "solution": (
            "Introduce distinct {disjoint} roles (e.g., Parent vs. Child), fix the association stereotype, "
            "or enforce an OCL anti-reflexivity invariant (e.g., 'inv: self.target <> self')."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/BinOver/index.html",
    },
    "DepPhase": {
        "code": "DepPhase",
        "name": "Relationally Dependent Phase",
        "scope": "core-lecture",
        "symptom": "A class stereotyped as Phase is connected via one or more Mediation associations to a Relator.",
        "risk": (
            "Phases are defined solely by intrinsic state changes (age, health, damage). "
            "Connecting a Phase to a Mediation conflates intrinsic state with external relational dependency."
        ),
        "detection": "Class with stereotype 'Phase' has a 'Mediation' association to a 'Relator'.",
        "solution": (
            "Change the class stereotype from 'Phase' to 'Role' (or create a parent 'Role' carrying the "
            "Mediation if the Phase represents an intrinsic sub-state of that Role)."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/DepPhase/index.html",
    },
    "FreeRole": {
        "code": "FreeRole",
        "name": "Free Role Specialization",
        "scope": "core-lecture",
        "symptom": (
            "A Role (or Role specializing another mediated Role) has no direct Mediation to a Relator "
            "nor an independent relational dependency path via a RoleMixin."
        ),
        "risk": (
            "Every Role is justified by a specific external relational context. A free sub-role lacks a "
            "distinguishing relational condition for its instantiation."
        ),
        "detection": (
            "Role has no own Mediation (and no non-bypassed RoleMixin Mediation or tightened inherited "
            "relational dependency)."
        ),
        "solution": (
            "Add an independent Relator + Mediation, add a redefining material relation, define an OCL "
            "derivation rule on the sub-role, or change the stereotype to 'Phase' / 'SubKind' if non-relational."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/FreeRole/index.html",
    },
    "HetColl": {
        "code": "HetColl",
        "name": "Heterogeneous Collective",
        "scope": "core-lecture",
        "symptom": "A Collective is connected to two or more distinct member types via MemberOf associations.",
        "risk": (
            "A Collective is a homogeneous whole whose members are perceived uniformly. Combining "
            "different member types indicates confusion between a Collective and a functional complex."
        ),
        "detection": "Collective receives MemberOf relations from >= 2 distinct member types.",
        "solution": (
            "Refactor the whole into a functional complex ('Kind') with 'ComponentOf' associations, or "
            "decompose into homogeneous sub-collectives linked via 'SubCollectionOf'."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/HetColl/index.html",
    },
    "MixRig": {
        "code": "MixRig",
        "name": "Mixin With Same Rigidity",
        "scope": "core-lecture",
        "symptom": "A Mixin is specialized exclusively by rigid types OR exclusively by anti-rigid types.",
        "risk": (
            "A Mixin is semi-rigid by definition: it must be rigid for some subtypes and anti-rigid for "
            "others. Uniform rigidity means the stereotype misrepresents the hierarchy."
        ),
        "detection": "Mixin whose known descendants are either all rigid or all anti-rigid.",
        "solution": (
            "Change Mixin to 'Category' (if all rigid) or 'RoleMixin'/'PhaseMixin' (if all anti-rigid), "
            "or fix/add subtypes so both rigid and anti-rigid descendants exist."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/MixRig/index.html",
    },
    "MultDep": {
        "code": "MultDep",
        "name": "Multiple Relational Dependency",
        "scope": "core-lecture",
        "symptom": (
            "An object class (typically a Role) is directly connected via Mediation to two or more "
            "distinct Relators that are not in an ancestor/descendant hierarchy."
        ),
        "risk": (
            "Forces every instance to participate simultaneously in multiple independent relationships, "
            "often indicating accidental coupling, redundancy, or improper granularity."
        ),
        "detection": "Class connected via Mediation to >= 2 unrelated Relators.",
        "solution": (
            "Split into separate orthogonal Roles (unordered or ordered dependency chain), or model an "
            "explicit dependency between the Relators if one genuinely depends on the other."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/MultDep/index.html",
    },
    "RelRig": {
        "code": "RelRig",
        "name": "Relator Mediating Rigid Types",
        "scope": "core-lecture",
        "symptom": (
            "A Relator is connected via Mediation directly to one or more rigid types (Kind, SubKind, "
            "Collective, Quantity, Category)."
        ),
        "risk": (
            "Conflates permanent identity with contingent participation in a relation and hides the "
            "specific contractual rights and obligations assumed by the participant."
        ),
        "detection": "Relator has a Mediation whose mediated end is a rigid type (often with min multiplicity 0 or readOnly).",
        "solution": (
            "Introduce an intermediate 'Role' (for sortals) or 'RoleMixin' (for non-sortals) specializing "
            "the rigid type and move Mediation there, or reclassify as 'Mode' if dependency is reversed."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/RelRig/index.html",
    },
    "UndefPhase": {
        "code": "UndefPhase",
        "name": "Undefined Phase Partition",
        "scope": "core-lecture",
        "symptom": (
            "A parent classifier is partitioned into Phases, but neither the parent nor its ancestors "
            "own attributes or Characterizations to Qualities/Modes/Datatypes."
        ),
        "risk": (
            "Phases are driven by intrinsic state changes; without a discriminator attribute or aspect, "
            "the model fails to specify what causes transitions between phases."
        ),
        "detection": "Supertype of a Phase partition has 0 attributes and 0 Quality/Mode/Datatype characterizations across ancestors.",
        "solution": (
            "Add a discriminator attribute or Quality to the parent/ancestor with OCL transition rules "
            "(derived partition), model Mode appearance on phases (intentional), or change to Roles if relational."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/UndefPhase/index.html",
    },

    # ------------------------------------------------------------------
    # 12 Extended OntoUML / OpenPonk Anti-Patterns (scope="extended")
    # ------------------------------------------------------------------
    "DecInt": {
        "code": "DecInt",
        "name": "Deceiving Intersection",
        "scope": "extended",
        "symptom": "A type specializes two or more concrete types (isAbstract = false, with covering GSs if any).",
        "risk": (
            "Multiple inheritance from concrete parents can create an unintended empty intersection, "
            "disjoint-GS conflict, or multiple conflicting identity principles."
        ),
        "detection": "Class has >= 2 concrete parent types (isAbstract=false and covering GSs) in valid generalizations.",
        "solution": (
            "Fix conflicting Generalization Set (remove disjointness or set isCovering=true), unify to a "
            "single identity provider, invert/delete erroneous generalizations, or add an OCL intersection derivation."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/DecInt/index.html",
    },
    "GSRig": {
        "code": "GSRig",
        "name": "Generalization Set with Mixed Rigidity",
        "scope": "extended",
        "symptom": (
            "A Generalization Set with a rigid common supertype contains at least one rigid subtype "
            "and at least one anti-rigid subtype."
        ),
        "risk": (
            "A Generalization Set represents a single specialization criterion; mixing rigid and "
            "anti-rigid subtypes under a non-mixin rigid parent conflates distinct criteria."
        ),
        "detection": "GeneralizationSet on a rigid parent mixes rigid and anti-rigid specific classifiers.",
        "solution": (
            "Fix misclassified subtype stereotypes to achieve uniform rigidity, or split into separate "
            "Generalization Sets (one per specialization criterion)."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/GSRig/index.html",
    },
    "HomoFunc": {
        "code": "HomoFunc",
        "name": "Homogeneous Functional Complex",
        "scope": "extended",
        "symptom": (
            "A functional complex is connected to a single part type via one ComponentOf relation with "
            "part-end lower multiplicity >= 2 (and no other direct or inherited ComponentOf parts)."
        ),
        "risk": (
            "A whole composed of multiple indistinguishable parts of one type is structurally a "
            "Collective of uniform members, not a functional complex."
        ),
        "detection": "Functional complex has a single ComponentOf association with part min cardinality >= 2 and no other components.",
        "solution": (
            "Change the whole to 'Collective' and 'ComponentOf' to 'MemberOf', add other distinct "
            "functional parts, or specialize into distinct functional part subtypes."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/HomoFunc/index.html",
    },
    "ImpAbs": {
        "code": "ImpAbs",
        "name": "Imprecise Abstraction",
        "scope": "extended",
        "symptom": (
            "An association end has upper-bound multiplicity >= 2 on a class that has >= 2 direct or "
            "indirect subtypes."
        ),
        "risk": (
            "Overly permissive abstraction loses control over how many instances of each specific "
            "subtype can participate and prevents subtype-specific essential/inseparable/readOnly tags."
        ),
        "detection": "Association end has upper multiplicity >= 2 (or *) and its attached type has >= 2 descendants.",
        "solution": (
            "Add OCL per-subtype multiplicity invariants, or add subsetting associations targeting the "
            "subtypes with exact cardinalities and meta-properties."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/ImpAbs/index.html",
    },
    "MixIden": {
        "code": "MixIden",
        "name": "Mixin With Same Identity",
        "scope": "extended",
        "symptom": (
            "A non-sortal (Category, Mixin, RoleMixin, PhaseMixin) is specialized only by sortals "
            "that follow the same single identity principle."
        ),
        "risk": (
            "Non-sortals exist to aggregate individuals across multiple distinct identity principles; "
            "if all subtypes share one Kind, the type should be a Sortal."
        ),
        "detection": "Non-sortal whose sortal subtypes all trace to the exact same single identity provider.",
        "solution": (
            "Change the non-sortal to a Sortal (SubKind, Role, or Phase) specializing the shared identity "
            "provider, or add sortal subtypes from other identity providers."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/MixIden/index.html",
    },
    "PartOver": {
        "code": "PartOver",
        "name": "Part Composing Overlapping Wholes",
        "scope": "extended",
        "symptom": (
            "A single part type participates in meronymic relations composing >= 2 overlapping whole "
            "types where the sum of whole-end upper cardinalities is >= 2 (or unlimited)."
        ),
        "risk": (
            "Permits a single whole individual to play multiple overlapping whole roles simultaneously "
            "with respect to the same part instance."
        ),
        "detection": "Part type has >= 2 meronymic links to overlapping whole types with total whole-end upper cardinality >= 2.",
        "solution": (
            "Enforce {disjoint} whole types via a Generalization Set, or add an OCL exclusiveness "
            "invariant ('excludesAll') on the part."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/PartOver/index.html",
    },
    "RelComp": {
        "code": "RelComp",
        "name": "Relation Composition",
        "scope": "extended",
        "symptom": (
            "Association A (ASource -> ATarget, ATarget min >= 1 and max >= 2) and association B "
            "(BSource -> BTarget) exist where BSource and BTarget both equal or specialize ATarget (or ASource)."
        ),
        "risk": (
            "Instantiation of A and B may implicitly constrain each other (e.g., whether B can only hold "
            "within or outside a shared A context) without explicit specification."
        ),
        "detection": "Pair of associations A and B satisfying the shared-endpoint subtype composition pattern.",
        "solution": (
            "Add an OCL composition invariant on BSource: existential, right/left universal, forbidden, "
            "or custom cardinality composition relative to A."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/RelComp/index.html",
    },
    "RelOver": {
        "code": "RelOver",
        "name": "Relator Mediating Overlapping Types",
        "scope": "extended",
        "symptom": (
            "A Relator mediates >= 2 overlapping types whose sum of mediated-end upper-bound "
            "cardinalities is > 2."
        ),
        "risk": (
            "Allows the same individual to play multiple overlapping roles simultaneously within the "
            "same relator instance (e.g., being both buyer and seller in one contract)."
        ),
        "detection": "Relator with >= 2 Mediations to overlapping types and sum of mediated upper bounds > 2.",
        "solution": (
            "Enforce {disjoint} mediated types via a Generalization Set, or add an OCL exclusiveness "
            "invariant ('excludesAll') on the Relator."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/RelOver/index.html",
    },
    "RelSpec": {
        "code": "RelSpec",
        "name": "Relation Specialization",
        "scope": "extended",
        "symptom": (
            "Two distinct associations A and B connect compatible type hierarchies in either direction "
            "(ASource >= BSource and ATarget >= BTarget, or crossed)."
        ),
        "risk": (
            "Leaves unspecified whether relation B subsets A, redefines A, specializes A, or is disjoint from A."
        ),
        "detection": "Distinct associations A and B whose endpoints lie in matching/crossed specialization hierarchies.",
        "solution": (
            "Explicitly set association-end {subsets} or {redefines}, specialize association B from A, "
            "or add an OCL disjointness invariant ('excludesAll')."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/RelSpec/index.html",
    },
    "RepRel": {
        "code": "RepRel",
        "name": "Repeatable Relator Instances",
        "scope": "extended",
        "symptom": (
            "A Relator has >= 2 Mediation associations whose upper-bound cardinalities on the "
            "relator end are > 1."
        ),
        "risk": (
            "Leaves unbounded how many distinct concurrent or historical relator instances can mediate "
            "the exact same tuple of participating individuals."
        ),
        "detection": "Relator with >= 2 Mediations having relator-end upper cardinality > 1 (e.g., *).",
        "solution": (
            "Tighten relator-end upper cardinality, or add an OCL uniqueness invariant limiting "
            "coexistent or overlapping historical relator instances."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/RepRel/index.html",
    },
    "UndefFormal": {
        "code": "UndefFormal",
        "name": "Undefined Formal Association",
        "scope": "extended",
        "symptom": (
            "A Formal (DomainFormal) association connects two types neither of which owns or inherits "
            "any quality properties (attributes, datatypes, or characterized Qualities)."
        ),
        "risk": (
            "Domain Comparative Formal Relations must reduce to comparing intrinsic qualities of the "
            "related entities; without qualities, the formal relation is ungrounded."
        ),
        "detection": "Formal association where both Source and Target (and their ancestors) have 0 quality properties.",
        "solution": (
            "Add the underlying qualities/datatypes, mark the formal relation derived ('/') with an OCL "
            "derivation rule (DCFR), or change the stereotype (e.g., to Material + Relator) if external."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/UndefFormal/index.html",
    },
    "WholeOver": {
        "code": "WholeOver",
        "name": "Whole Composed of Overlapping Parts",
        "scope": "extended",
        "symptom": (
            "A single whole type is composed via meronymic relations of >= 2 overlapping part types "
            "where the sum of part-end upper-bound cardinalities is >= 2 (or unlimited)."
        ),
        "risk": (
            "Allows the same part individual to fulfill multiple overlapping part roles simultaneously "
            "inside the same whole instance."
        ),
        "detection": "Whole type with >= 2 meronymic links to overlapping part types and total part-end upper cardinality >= 2.",
        "solution": (
            "Enforce {disjoint} part types via a Generalization Set, or add an OCL exclusiveness "
            "invariant ('excludesAll') on the whole."
        ),
        "doc_url": "https://ontouml.readthedocs.io/en/latest/anti-patterns/WholeOver/index.html",
    },

    # ------------------------------------------------------------------
    # 2 Mereological Structural Axioms (scope="mereology")
    # ------------------------------------------------------------------
    "MereologicalCycle": {
        "code": "MereologicalCycle",
        "name": "Mereological Part-Whole Cycle",
        "scope": "mereology",
        "symptom": "A directed cycle of part-whole relations exists: A -> B -> ... -> A.",
        "risk": (
            "In OntoUML mereology, proper part-whole relations are strictly asymmetric and irreflexive. "
            "An entity cannot directly or indirectly be a part of itself."
        ),
        "detection": "Directed cycle detected among ComponentOf, MemberOf, SubCollectionOf, SubQuantityOf, or Containment relations.",
        "solution": "Break the part-whole cycle by removing or reversing the erroneous relation.",
        "doc_url": "https://ontouml.readthedocs.io/en/latest/relationships/aggregations/intro.html",
    },
    "MereologicalReflexivity": {
        "code": "MereologicalReflexivity",
        "name": "Mereological Irreflexivity Violation",
        "scope": "mereology",
        "symptom": "An entity is defined as a part of itself via a mereological relation.",
        "risk": "Mereological proper-parthood relations are irreflexive (¬P(x, x)).",
        "detection": "Part and whole classes on a mereological relation are identical.",
        "solution": "Remove the self-referential part-whole relation.",
        "doc_url": "https://ontouml.readthedocs.io/en/latest/relationships/aggregations/intro.html",
    },
}


def get_ontouml_system_prompt() -> str:
    """Returns a concise, unambiguous system prompt equipping an LLM with expert OntoUML & MCP knowledge."""
    return """You are an expert OntoUML and Unified Foundational Ontology (UFO) architect using the `ontouml` MCP server and OpenPonk.

### 1. Systematic 7-Step OntoUML Modeling Workflow
1. **Identity Providers (`Kind`, `Collective`, `Quantity`):** Establish the sortal identity backbone. Every physical/social object belongs to exactly one identity provider; a `Kind` never specializes another sortal.
2. **Rigid Specializations (`SubKind`):** Add permanent, essential subtypes of identity providers (never specializing anti-rigid types).
3. **Anti-Rigid Sortals (`Phase`, `Role`):**
   - `Phase`: Intrinsic, state-based partition. **MUST** belong to an explicit `{disjoint, complete}` `GeneralizationSet` with >= 2 sibling phases (created via `add_generalization_set`) and have a discriminator attribute or characterized `Quality`/`Mode` on the parent/phases.
   - `Role`: Contingent, relationally dependent subtype mediated by a `Relator` (or specialized from a mediated `Role`/`RoleMixin`) with min multiplicity >= 1.
4. **Non-Sortals (`Category`, `RoleMixin`, `PhaseMixin`, `Mixin`):** Cross-kind abstractions. **MUST** have `is_abstract = true`. `Category` children must be `{disjoint}`; `Mixin` must have both rigid and anti-rigid descendants; `RoleMixin` carries `Mediation` and is specialized by kind-specific `Role`s.
5. **Mereology (Part-Whole):**
   - `ComponentOf`: Functional complex parts (heterogeneous).
   - `MemberOf`: Homogeneous members of a `Collective` (weak supplementation >= 2).
   - `SubCollectionOf`: Sub-collective to super-collective (transitive, part max 1).
   - `SubQuantityOf`: Portion to `Quantity` (transitive, non-shareable, strictly `{essential}`, part `1:1`).
   - `Containment`: `Quantity` contained in a `Kind` (`1:1`).
   - Modal tags (`{essential}`, `{inseparable}`, `{immutablePart}`, `{immutableWhole}`) require lower multiplicity >= 1 on the constrained end; composite aggregation requires whole-end upper multiplicity `1`.
6. **Relators & Relations (`Relator`, `Mediation`, `Material`, `Derivation`, `Formal`):**
   - `Relator` mediates >= 2 distinct participants via `Mediation` (never directly mediating rigid types -> `RelRig`; use `Role`/`RoleMixin`).
   - Derived `Material` relations connect via `Derivation` to their `Relator`; `Formal`/`DomainFormal` relations require intrinsic qualities/attributes on the related types (`UndefFormal`).
7. **Aspects & Integrity (`Quality`, `Mode`, `Characterization`, `Structuration`, OCL):**
   - `Quality` (structured value space) and `Mode` (unstructured disposition/skill/state) inhere in a single bearer via `Characterization` with bearer-end multiplicity strictly `1..1`.

### 2. OntoUML Anti-Patterns Cheat-Sheet (20 Official + 2 Mereology)
**Core 8 (BI-KOM):**
- `BinOver`: Binary relation between overlapping types -> Add `{disjoint}` roles or OCL `self.target <> self`.
- `DepPhase`: `Phase` connected via `Mediation` -> Change to `Role` (or extract parent `Role`).
- `FreeRole`: `Role` with no distinguishing `Mediation`/relation -> Add `Relator`+`Mediation`, OCL derivation, or change to `Phase`/`SubKind`.
- `HetColl`: `Collective` with heterogeneous `MemberOf` links -> Change to `Kind`+`ComponentOf` or homogeneous `SubCollectionOf` sub-collectives.
- `MixRig`: `Mixin` with only rigid or only anti-rigid descendants -> Change to `Category` or `RoleMixin`/`PhaseMixin`, or add mixed subtypes.
- `MultDep`: Role directly mediated by >= 2 unrelated `Relator`s -> Split into orthogonal `Role`s or link relators.
- `RelRig`: `Relator` mediating rigid type directly -> Insert intermediate `Role`/`RoleMixin` (or reclassify as `Mode`).
- `UndefPhase`: `Phase` partition lacking discriminator attribute/Quality/Mode -> Add state attribute/aspect or convert to `Role`s.

**Extended 12 + Mereology:**
- `DecInt`: Multiple inheritance from >= 2 concrete parents -> Fix GS/identity provider, remove generalization, or add OCL intersection.
- `GSRig`: Rigid-parent `GeneralizationSet` mixing rigid & anti-rigid subtypes -> Fix stereotypes or split GS.
- `HomoFunc`: Functional complex with 1 `ComponentOf` part (`min >= 2`) -> Change to `Collective`+`MemberOf` or add distinct parts.
- `ImpAbs`: Association end `max >= 2` on supertype with >= 2 subtypes -> Add OCL subtype multiplicity or subsetting associations.
- `MixIden`: Non-sortal whose subtypes all share one identity provider -> Change to Sortal or add subtypes from other Kinds.
- `PartOver` / `WholeOver`: Meronymic overlap across wholes or parts (`upper sum >= 2`) -> Make types `{disjoint}` or add OCL `excludesAll`.
- `RelComp`: Potentially constrained composition of two associations A and B -> Add OCL composition invariant.
- `RelOver`: `Relator` mediating overlapping types (`upper sum > 2`) -> Make mediated types `{disjoint}` or add OCL `excludesAll`.
- `RelSpec`: Associations across compatible hierarchies -> Specify `{subsets}`, `{redefines}`, specialization, or OCL disjointness.
- `RepRel`: `Relator` with >= 2 Mediations having relator-end `max > 1` -> Tighten cardinality or add OCL uniqueness.
- `UndefFormal`: `Formal` relation with 0 qualities/attributes on both sides -> Add qualities + OCL derivation or change stereotype.
- `MereologicalCycle` / `MereologicalReflexivity`: Part-whole cycle or self-parthood -> Remove cyclic/self-referential link.

### 3. `ontouml` MCP Tooling Workflow
- **Inspect & Sync:** Use `get_live_status` and `get_live_model` to check/read an open OpenPonk diagram, `load_into_live` to push an `.opp`/`.ouml` model into live OpenPonk, `layout_live_diagram` / `save_live_project` / `export_live_preview` for canvas layout, persistence, and preview, or `serialize_project` / `deserialize_project` for offline `.opp` <-> `.ouml` conversion.
- **Edit:** Use `add_class`, `update_class`, `add_association`, `add_generalization`, `remove_element`.
  - **Explicit Phase Partitions:** Phases **MUST** be grouped explicitly into a `{disjoint, complete}` partition by calling `add_generalization_set` with all sibling Phases (at least 2). Never leave a Phase outside a `GeneralizationSet` or create a GS for a single Phase.
- **Verify & Reference:** Run `verify_model` and `detect_antipatterns` (supports `engine="combined"` to cross-check Python static rules with OpenPonk's native `VerificationController`). Use `get_stereotype_info`, `list_stereotypes`, `get_antipattern_info`, and `list_antipatterns` for exact definitions.
"""


def get_stereotype_docs(name: str) -> str:
    """Returns formatted Markdown reference documentation for a specific stereotype."""
    key = name.strip()
    match = None
    for k, v in STEREOTYPES_CATALOG.items():
        if k.lower() == key.lower():
            match = v
            break
    if not match:
        return f"Unknown stereotype '{name}'. Available: {', '.join(STEREOTYPES_CATALOG.keys())}"

    lines = [
        f"# Stereotype: «{match['name']}» ({match['category']})",
        "",
        f"- **Rigidity:** {match.get('rigidity', 'N/A')}",
        f"- **Provides Identity:** {'Yes' if match.get('provides_identity') else 'No'}",
        f"- **Must Be Abstract:** {'Yes' if match.get('is_abstract') else 'No'}",
        f"- **Relational Dependency:** {'Yes' if match.get('relational_dep') else 'No'}",
        f"- **Existential Dependency:** {'Yes' if match.get('existential_dep') else 'No'}",
        "",
        "## Description",
        match["description"],
        "",
        "## Rules & Constraints",
    ]
    for r in match.get("rules", []):
        lines.append(f"- {r}")
    if match.get("examples"):
        lines.append("")
        lines.append("## Examples")
        lines.append(", ".join(match["examples"]))
    return "\n".join(lines)


def get_antipattern_docs(code: str) -> str:
    """Returns formatted Markdown reference documentation for a specific anti-pattern."""
    key = code.strip()
    match = None
    for k, v in ANTIPATTERNS_CATALOG.items():
        if k.lower() == key.lower():
            match = v
            break
    if not match:
        return f"Unknown anti-pattern '{code}'. Available: {', '.join(ANTIPATTERNS_CATALOG.keys())}"

    doc_line = f"\n### Reference:\n{match['doc_url']}\n" if match.get("doc_url") else ""
    return f"""# Anti-Pattern: {match['code']} – {match['name']}

- **Scope:** `{match.get('scope', 'core-lecture')}`

### Symptom:
{match['symptom']}

### Ontological Risk / Code Smell:
{match['risk']}

### Detection Criteria:
{match['detection']}

### Refactoring & Solution:
{match['solution']}
{doc_line}"""


def list_all_stereotypes() -> List[Dict[str, Any]]:
    """Returns a list of all OntoUML stereotype definitions."""
    return list(STEREOTYPES_CATALOG.values())


def list_all_antipatterns() -> List[Dict[str, Any]]:
    """Returns a list of all OntoUML anti-pattern and mereological rule definitions."""
    return list(ANTIPATTERNS_CATALOG.values())
