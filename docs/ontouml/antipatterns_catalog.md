# OntoUML Anti-Patterns Catalog (20 Official + 2 Mereological Rules)

This catalog synthesizes all **20 official OntoUML anti-patterns** from the [OntoUML ReadTheDocs Anti-Pattern Catalogue](https://ontouml.readthedocs.io/en/latest/anti-patterns/index.html) (originally defined by Tiago Prince Sales, *Ontology Validation for Managers*, 2014), cross-referenced with the **FIT CTU BI-KOM** course materials ([Lecture 05](file:///home/dzendys_/Documents/KOM/Přednášky/05%20OntoUML%20–%20Anti-patterny%20a%20shrnutí.md) and [Koncepty/OntoUML/Anti-patterny.md](file:///home/dzendys_/Documents/KOM/Koncepty/OntoUML/Anti-patterny.md)), plus 2 foundational mereological structural rules (`MereologicalCycle`, `MereologicalReflexivity`).

## Scope Overview

- **8 Core BI-KOM Lecture Patterns (`core-lecture`):** Standard set required at FIT CTU BI-KOM: `BinOver`, `DepPhase`, `FreeRole`, `HetColl`, `MixRig`, `MultDep`, `RelRig`, `UndefPhase`.
- **12 Extended OntoUML / OpenPonk Patterns (`extended`):** Additional structural and logical anti-patterns from the OntoUML / `ontouml-verifications` catalog: `DecInt`, `GSRig`, `HomoFunc`, `ImpAbs`, `MixIden`, `PartOver`, `RelComp`, `RelOver`, `RelSpec`, `RepRel`, `UndefFormal`, `WholeOver`.
- **2 Mereological Axioms (`mereology`):** `MereologicalCycle`, `MereologicalReflexivity`.

---

## Summary Matrix

| Code | Full Name | Scope | Category / Feature | Primary Fix |
| :--- | :--- | :--- | :--- | :--- |
| **BinOver** | Binary Relation Between Overlapping Types | `core-lecture` | Logical · Association | Disjoint roles/GS or OCL anti-reflexivity (`self.target <> self`) |
| **DepPhase** | Relationally Dependent Phase | `core-lecture` | Classification · Phase; Relator | Change `«Phase»` to `«Role»` or extract parent `«Role»` |
| **FreeRole** | Free Role Specialization | `core-lecture` | Logical; Scope · Role; Relator | Add new `«Relator»`+`«Mediation»`, OCL derivation, or change to `«Phase»` |
| **HetColl** | Heterogeneous Collective | `core-lecture` | Classification · Part-Whole | Refactor to functional complex (`«ComponentOf»`) or homogeneous sub-collectives (`«SubCollectionOf»`) |
| **MixRig** | Mixin With Same Rigidity | `core-lecture` | Classification; Scope · Hierarchy; Mixin | Change `«Mixin»` to `«Category»` (all rigid) or `«RoleMixin»`/`«PhaseMixin»` (all anti-rigid) |
| **MultDep** | Multiple Relational Dependency | `core-lecture` | Logical; Scope · Relator | Split into orthogonal `«Role»` subtypes (one per relator) or link dependent relators |
| **RelRig** | Relator Mediating Rigid Types | `core-lecture` | Logical; Scope · Relator | Introduce intermediate `«Role»`/`«RoleMixin»` (or reclassify as `«Mode»`) |
| **UndefPhase** | Undefined Phase Partition | `core-lecture` | Classification; Scope · Phase | Add discriminator attribute/`«Quality»`/`«Mode»` on parent (or reclassify as `«Role»`) |
| **DecInt** | Deceiving Intersection | `extended` | Logical · Hierarchy | Fix GS (`isCovering`), fix single identity provider, invert/delete generalization, or OCL intersection |
| **GSRig** | Generalization Set with Mixed Rigidity | `extended` | Classification; Scope · Hierarchy; Gen. Set | Fix subtype stereotypes or split GS by specialization criterion |
| **HomoFunc** | Homogeneous Functional Complex | `extended` | Classification; Scope · Part-Whole | Change to `«Collective»` + `«MemberOf»`, add distinct functional parts, or subset part subtypes |
| **ImpAbs** | Imprecise Abstraction | `extended` | Logical; Scope · Association | Add OCL subtype multiplicity constraint or subsetting associations |
| **MixIden** | Mixin With Same Identity | `extended` | Classification; Scope · Hierarchy; Mixin | Change non-sortal to sortal (`«SubKind»`/`«Role»`/`«Phase»`) or add subtypes from other Kinds |
| **PartOver** | Part Composing Overlapping Wholes | `extended` | Logical · Part-Whole | Enforce disjoint wholes (GS) or OCL exclusiveness |
| **RelComp** | Relation Composition | `extended` | Logical · Association | Add OCL composition constraint (existential, universal, or forbidden) |
| **RelOver** | Relator Mediating Overlapping Types | `extended` | Logical · Relator | Enforce disjoint mediated types (GS) or OCL exclusiveness |
| **RelSpec** | Relation Specialization | `extended` | Logical · Association | Mark association ends `{subsets}` / `{redefines}`, specialize, or add OCL disjointness |
| **RepRel** | Repeatable Relator Instances | `extended` | Logical · Relator | Restrict upper cardinality on relator end or add OCL uniqueness constraint |
| **UndefFormal** | Undefined Formal Association | `extended` | Classification · Formal | Specify qualities/datatypes + OCL derivation (`DCFR`) or change association stereotype |
| **WholeOver** | Whole Composed of Overlapping Parts | `extended` | Logical · Part-Whole | Enforce disjoint part types (GS) or OCL exclusiveness |
| **MereologicalCycle** | Mereological Part-Whole Cycle | `mereology` | Mereology · Antisymmetry | Break part-whole cycle ($A \to B \to \dots \to A$) |
| **MereologicalReflexivity** | Mereological Irreflexivity Violation | `mereology` | Mereology · Irreflexivity | Remove self-referential part-whole association |

---

## Part I — Core BI-KOM Lecture Anti-Patterns (8)

### 1. `BinOver` — Binary Relation Between Overlapping Types
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/BinOver/index.html
- **Type:** Logical · **Feature:** Association
- **Description / Symptom:** A binary association (of any stereotype) connects two types whose extensions can overlap—meaning the same individual may instantiate both ends simultaneously.
- **Detection Criteria (8 cases in RTD):**
  1. `Source == Target` (self-association).
  2. `Source` is a direct/indirect subtype of `Target`, or vice versa.
  3. `Source` and `Target` are sortals (`SubKind`, `Role`, `Phase`) sharing an identity provider (`Kind`, `Quantity`, `Collective`) with no `{disjoint}` generalization set separating them.
  4. `Source` and `Target` are `Relator`s or `Mode`s sharing a common supertype without a `{disjoint}` GS.
  5. `Source` and `Target` are non-sortals (`Category`, `Mixin`, `RoleMixin`) generalizing at least one common sortal, or sharing a mixin supertype with no sortal subtypes.
- **Ontological Risk:** Allows unintended reflexivity (e.g., a `Person` being their own parent, spouse, or approver).
- **Refactoring Plans:**
  1. `[Mod]` Fix association stereotype to match the intended binary property.
  2. `[OCL]` Enforce binary property (e.g., anti-reflexivity `inv noSelf: self.target <> self` or `self.parents->excludes(self)`).
  3. `[New]` Enforce disjointness via `{disjoint}` Generalization Set or disjoint roles (`Parent` vs. `Child`).

### 2. `DepPhase` — Relationally Dependent Phase
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/DepPhase/index.html
- **Type:** Classification; Scope · **Feature:** Phase; Relator
- **Description / Symptom:** A class stereotyped as `«Phase»` is connected to one or more `«Mediation»` associations (or mandatory external relational dependencies).
- **Ontological Risk:** Phases are instantiated strictly by intrinsic state changes (age, health, operational status), whereas Roles are instantiated by external relational properties. Mixing `«Phase»` with `«Mediation»` conflates the two meta-categories.
- **Refactoring Plans:**
  1. *(BI-KOM)* Change the stereotype from `«Phase»` to `«Role»`.
  2. *(RTD / Fine-grained)* If the phase genuinely represents an intrinsic sub-state of a role (e.g., `ActiveStudent` / `SuspendedStudent`), create a `«Role»` parent (e.g., `EnrolledStudent`) and move the `«Mediation»` to that `«Role»`.

### 3. `FreeRole` — Free Role Specialization
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/FreeRole/index.html
- **Type:** Logical; Scope · **Feature:** Role; Relator
- **Description / Symptom:** A `«Role»` specializes another `«Role»` (or is defined under a sortal) without owning an additional `«Mediation»` association (nor inheriting mediation from a `«RoleMixin»` along a path bypassing the parent role, nor tightening inherited multiplicity).
- **Ontological Risk:** Every `«Role»` must be justified by a specific external relational context. A sub-role with no new relational dependency (e.g., `PhDStudent` under `Student` with no supervisor/doctoral contract) is "free" and ontologically ungrounded.
- **Refactoring Plans:**
  1. `[New]` Add an independent `«Relator»` + `«Mediation»` (e.g., `DoctoralContract` mediating `PhDStudent`).
  2. `[New]` Add a redefining material relation.
  3. `[OCL]` Set the sub-role as derived via OCL from the parent role (`derive: DefinedRole.allInstances()->select(x | <CONDITION>)`).
  4. *(BI-KOM)* If the specialization depends on an intrinsic state rather than an external relation, change its stereotype to `«Phase»` (in a `{disjoint, complete}` partition) or `«SubKind»` if rigid.

### 4. `HetColl` — Heterogeneous Collective
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/HetColl/index.html
- **Type:** Classification · **Feature:** Part-Whole
- **Description / Symptom:** A `«Collective»` is connected to two or more distinct member types through `«MemberOf»` relations (e.g., `Hospital` with `memberOf` to `Doctor`, `Nurse`, and `Bed`).
- **Ontological Risk:** In OntoUML, a `«Collective»` is a homogeneous whole whose members are perceived uniformly and play the same role. Multiple heterogeneous part types indicate the whole is actually a functional complex or a hierarchy of sub-collectives.
- **Refactoring Plans** *(from BI-KOM Lecture 05 & OntoUML mereology; note: the upstream RTD page has a copy-paste error showing GSRig's refactoring text)*:
  1. Change the whole from `«Collective»` to a functional complex (`«Kind»`) and change `«MemberOf»` associations to `«ComponentOf»`.
  2. Decompose into homogeneous sub-collectives (e.g., `MedicalStaff`, `BedInventory`), each having homogeneous `«MemberOf»` members, connected to the top collective via `«SubCollectionOf»`.

### 5. `MixRig` — Mixin With Same Rigidity
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/MixRig/index.html
- **Type:** Classification; Scope · **Feature:** Hierarchy; Mixin
- **Description / Symptom:** A class stereotyped as `«Mixin»` is specialized exclusively by rigid types (`Kind`, `SubKind`, `Collective`, `Quantity`, `Relator`, `Category`) OR exclusively by anti-rigid types (`Role`, `Phase`, `RoleMixin`, `PhaseMixin`).
- **Ontological Risk:** A `«Mixin»` is semi-rigid by definition: it must be rigid for some subtypes and anti-rigid for others. Uniform rigidity means the semi-rigid stereotype is misplaced or incomplete.
- **Refactoring Plans:**
  1. `[Mod]` If all subtypes are rigid, change `«Mixin»` to `«Category»`.
  2. `[Mod]` If all subtypes are anti-rigid, change `«Mixin»` to `«RoleMixin»` (relational) or `«PhaseMixin»` (intrinsic state).
  3. `[Mod]` Fix stereotype(s) of one or more subtypes if the semi-rigidity was intended.
  4. `[New/Mod]` Add missing rigid or anti-rigid subtypes to justify `«Mixin»`.

### 6. `MultDep` — Multiple Relational Dependency
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/MultDep/index.html
- **Type:** Logical; Scope · **Feature:** Relator
- **Description / Symptom:** An object class (typically a `«Role»`) is directly connected via `«Mediation»` to two or more distinct `«Relator»` types that are not in an ancestor/descendant hierarchy.
- **Ontological Risk:** Forces every instance of the role to simultaneously participate in all independent relators at once (e.g., `RentedCar` requiring both `RentalContract` and `TechnicalInspection` simultaneously), often indicating accidental coupling, redundancy, or improper granularity.
- **Refactoring Plans:**
  1. `[New/Mod]` Unordered optional dependencies: Split into separate orthogonal subtypes (`Role` / `Phase`), one per dependency.
  2. `[New/Mod]` Ordered optional dependencies: Create a specialization chain where one role/phase is a prerequisite for the next.
  3. `[New]` Create dependency between relators via formal relations if one relator genuinely depends on the other.

### 7. `RelRig` — Relator Mediating Rigid Types
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/RelRig/index.html
- **Type:** Logical; Scope · **Feature:** Relator
- **Description / Symptom:** A `«Relator»` is connected via `«Mediation»` directly to one or more rigid types (`«Kind»`, `«SubKind»`, `«Collective»`, `«Quantity»`, `«Category»`), typically with lower multiplicity `0` on the relator end (or with `isReadOnly = true` on the mediated end).
- **Ontological Risk:** Conflates the permanent identity of a rigid type with contingent participation in a relationship, hiding the participant's specific contractual rights and obligations.
- **Refactoring Plans:**
  1. `[New/Mod]` Add `«Role»` (for sortals) or `«RoleMixin»` (for non-sortals) specializing the rigid type and move the `«Mediation»` to it (with lower multiplicity `>= 1` on the relator end if mandatory for the role).
  2. `[Mod]` Change the rigid type to `«Role»` / `«RoleMixin»` if it was mistakenly marked rigid (creating a new identity provider if needed).
  3. `[Mod]` Change to `«Mode»` if the mediated class is actually an intrinsic unstructured aspect of the relator with reversed existential dependency.
  4. `[Mod]` Set bidirectional existential dependency (inseparable creation) only when both individuals are co-created and immutable.

### 8. `UndefPhase` — Undefined Phase Partition
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/UndefPhase/index.html
- **Type:** Classification; Scope · **Feature:** Phase
- **Description / Symptom:** A parent classifier is partitioned into `«Phase»` subtypes, but the parent (and all its ancestors) owns no attributes and no `«Characterization»` associations to `«Quality»`, `«Mode»`, or `«Datatype»` defining the transition criterion.
- **Ontological Risk:** Phases are instantiated due to changes in intrinsic properties; without a discriminator attribute or aspect, the transition rule is unspecified.
- **Refactoring Plans:**
  1. `[New/OCL]` Derived partition: Add a discriminator attribute or `«Quality»` (e.g., `age: Integer`) to the parent/ancestor and define OCL phase invariants.
  2. `[New]` Intentional partition: Define the appearance of a `«Mode»` or `«Quality»` on specific phases (e.g., `Person` -> `Healthy` / `Sick` with `Disease` mode).
  3. `[Mod/New]` Set phases as `«Role»`s if the classification actually depends on an external relation.

---

## Part II — Extended OntoUML / OpenPonk Anti-Patterns (12)

### 9. `DecInt` — Deceiving Intersection
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/DecInt/index.html
- **Type:** Logical · **Feature:** Hierarchy
- **Description / Symptom:** A class specializes two or more concrete types (`isAbstract = false`, or not covered by a complete GS).
- **Constraints:** Specializing parents must be syntactically valid (e.g., relator parents for a relator), and at least two parents are concrete (`isAbstract = false` and any covering GS has `isCovering = true`).
- **Refactoring Plans:**
  1. `[Mod]` Fix Generalization Set (remove conflicting disjoint GS or set `isCovering = true`).
  2. `[Mod]` Fix Identity Principle (if sortals have conflicting identity providers, unify to a single identity provider).
  3. `[Mod/Del]` Invert or delete erroneous generalization(s).
  4. `[OCL]` Derived by Intersection: constrain the subtype extension as the intersection of the concrete parents.

### 10. `GSRig` — Generalization Set with Mixed Rigidity
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/GSRig/index.html
- **Type:** Classification; Scope · **Feature:** Hierarchy; Gen. Set
- **Description / Symptom:** A Generalization Set whose common supertype is **rigid** groups generalizations from **both** rigid and anti-rigid subtypes.
- **Ontological Risk:** A Generalization Set represents a single specialization criterion. Mixing rigid and anti-rigid subtypes under a rigid supertype (not a `«Mixin»`) conflates distinct criteria.
- **Refactoring Plans:**
  1. `[Mod]` Fix subtype stereotypes if one or more were misclassified.
  2. `[New/Mod]` Split the Generalization Set into separate sets, one per specialization criterion.

### 11. `HomoFunc` — Homogeneous Functional Complex
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/HomoFunc/index.html
- **Type:** Classification; Scope · **Feature:** Part-Whole
- **Description / Symptom:** A functional complex whole is connected to only a **single** part type via `«ComponentOf»` with part-end lower multiplicity `>= 2` (and no other direct/indirect `«ComponentOf»` parts).
- **Ontological Risk:** A whole made of uniform parts playing the same role behaves like a `«Collective»`, not a functional complex (functional complexes require heterogeneous functional parts).
- **Refactoring Plans:**
  1. `[Mod]` Change the whole to `«Collective»` and `«ComponentOf»` to `«MemberOf»`.
  2. `[New]` Add additional distinct functional parts via `«ComponentOf»`.
  3. `[New]` Add specialized part subtypes connected via exclusive `«ComponentOf»` relations subsetting/redefining the original.

### 12. `ImpAbs` — Imprecise Abstraction
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/ImpAbs/index.html
- **Type:** Logical; Scope · **Feature:** Association
- **Description / Symptom:** An association connects a type that has `>= 2` direct/indirect subtypes with an upper-bound multiplicity `>= 2` on that end.
- **Ontological Risk:** Allows arbitrary counts across subtypes, losing precision on per-subtype multiplicity bounds or subtype-specific meta-properties (`isDerived`, `isReadOnly`, `essential`, `inseparable`).
- **Refactoring Plans:**
  1. `[OCL]` Add OCL multiplicity constraint per subtype (`select(x | x.oclIsTypeOf(Subtype))->size()`).
  2. `[New]` Add subsetting associations with subtype-specific cardinalities.
  3. `[New]` Add subsetting associations with custom meta-properties.

### 13. `MixIden` — Mixin With Same Identity
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/MixIden/index.html
- **Type:** Classification; Scope · **Feature:** Hierarchy; Mixin
- **Description / Symptom:** A non-sortal (`Category`, `Mixin`, `RoleMixin`, `PhaseMixin`) is specialized only by sortals that all follow the **same** identity principle (same single identity provider).
- **Ontological Risk:** Non-sortals exist to aggregate individuals across multiple distinct identity principles. If every subtype shares one Kind, the type should be a Sortal under that identity provider.
- **Refactoring Plans:**
  1. `[Mod/New]` Change the non-sortal to a Sortal (`SubKind`, `Role`, or `Phase`) and specialize the shared identity provider.
  2. `[New]` Add sortal subtypes from other identity providers if cross-kind abstraction is genuinely intended.

### 14. `PartOver` — Part Composing Overlapping Wholes
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/PartOver/index.html
- **Type:** Logical · **Feature:** Part-Whole
- **Description / Symptom:** A single part type participates in meronymic relations composing two or more whole types whose extensions can overlap, where the sum of whole-end upper-bound cardinalities is `>= 2` (or unlimited).
- **Ontological Risk:** Too permissive—allows the same whole individual to play multiple overlapping whole roles simultaneously for a single part instance.
- **Refactoring Plans:**
  1. `[OCL]` Exclusiveness (`excludesAll` across whole roles on the part).
  2. `[OCL]` Partial exclusiveness for a subset of whole types.
  3. `[Mod/New]` Enforce disjoint whole types via a `{disjoint}` Generalization Set.

### 15. `RelComp` — Relation Composition
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/RelComp/index.html
- **Type:** Logical · **Feature:** Association
- **Description / Symptom:** Two distinct associations `A` (`ASource -> ATarget`, with `ATarget` multiplicity `min >= 1` and `max >= 2`) and `B` (`BSource -> BTarget`) exist such that both `BSource` and `BTarget` equal or specialize `ATarget` (or both equal or specialize `ASource`).
- **Ontological Risk:** Relation `B` may implicitly depend on or be forbidden by participation in relation `A` (e.g., players on the same team vs. competing against each other).
- **Refactoring Plans:**
  1. `[OCL]` Existential composition (`exists` common `ASource`/`ATarget`).
  2. `[OCL]` Right/Left universal composition (`forAll ... implies`).
  3. `[OCL]` Forbidden composition (`not (... and ...)`).
  4. `[OCL]` Custom existential cardinality composition.

### 16. `RelOver` — Relator Mediating Overlapping Types
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/RelOver/index.html
- **Type:** Logical · **Feature:** Relator
- **Description / Symptom:** A `«Relator»` is connected via `«Mediation»` to two or more types whose extensions can overlap, and the sum of mediated-end upper-bound cardinalities is `> 2`.
- **Ontological Risk:** Permits the same individual to play multiple mediated roles simultaneously within the very same relator instance (e.g., being both buyer and seller in the same contract).
- **Refactoring Plans:**
  1. `[OCL]` Exclusiveness (`excludesAll` invariant on the Relator forbidding the same individual from playing both mediated roles).
  2. `[OCL]` Partial exclusiveness for a subset of mediated roles.
  3. `[Mod/New]` Enforce disjointness of the mediated types via a `{disjoint}` Generalization Set.

### 17. `RelSpec` — Relation Specialization
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/RelSpec/index.html
- **Type:** Logical · **Feature:** Association
- **Description / Symptom:** Two distinct associations `A` and `B` connect compatible type hierarchies: `(ASource >= BSource and ATarget >= BTarget)` or `(ASource >= BTarget and ATarget >= BSource)`.
- **Ontological Risk:** Leaves the logical relationship between `A` and `B` ambiguous (whether `B` subsets `A`, redefines `A`, or is disjoint from `A`).
- **Refactoring Plans:**
  1. `[Mod]` Subset (`B` end subsets `A` end, or OCL `includesAll`).
  2. `[Mod]` Redefine (`B` end redefines `A` end, or OCL equality).
  3. `[Mod/New]` Disjoint (OCL `excludesAll`).
  4. `[New]` Specialize association `B` from `A`.

### 18. `RepRel` — Repeatable Relator Instances
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/RepRel/index.html
- **Type:** Logical · **Feature:** Relator
- **Description / Symptom:** A `«Relator»` has two or more `«Mediation»` associations whose upper-bound cardinalities at the **relator end** are `> 1` (e.g., `*`).
- **Ontological Risk:** Leaves unbounded how many distinct relator instances (concurrent or historical) may mediate the exact same tuple of participating individuals (e.g., multiple active enrollments for the same student and course).
- **Refactoring Plans:**
  1. `[Mod]` Tighten upper cardinality on the relator end of the mediation(s).
  2. `[OCL]` Define uniqueness constraint for current relators (limit simultaneous "cloned" relators mediating the same entities).
  3. `[OCL]` Define uniqueness constraint for historical relators using temporal overlap (`concurrent(self, r)`).

### 19. `UndefFormal` — Undefined Formal Association
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/UndefFormal/index.html
- **Type:** Classification · **Feature:** Formal
- **Description / Symptom:** A `«Formal»` (`«DomainFormal»`) association connects two types neither of which owns or inherits any quality properties (attributes, datatypes, or characterized `«Quality»` classes).
- **Ontological Risk:** Domain Comparative Formal Relations (DCFRs) must reduce to a comparison of intrinsic qualities of the related entities. Without qualities on either side, the formal relation cannot be derived.
- **Refactoring Plans:**
  1. `[New/Mod/OCL]` Set as DCFR: add the underlying qualities/datatypes, mark the formal association as derived (`/`), and add an OCL derivation rule.
  2. `[Mod]` Change stereotype (e.g., to a `«Material»` relation backed by a `«Relator»`) if the relation is actually external/social rather than intrinsic comparison.

### 20. `WholeOver` — Whole Composed of Overlapping Parts
- **URL:** https://ontouml.readthedocs.io/en/latest/anti-patterns/WholeOver/index.html
- **Type:** Logical · **Feature:** Part-Whole
- **Description / Symptom:** A single whole type is composed via meronymic relations of two or more part types whose extensions can overlap, with the sum of part-end upper-bound cardinalities `>= 2` (or unlimited).
- **Ontological Risk:** Allows the same part individual to fulfill multiple overlapping part roles inside the same whole instance simultaneously.
- **Refactoring Plans:**
  1. `[OCL]` Exclusiveness (`excludesAll` across overlapping part roles on the whole).
  2. `[OCL]` Partial exclusiveness for a subset of part types.
  3. `[New/Mod]` Enforce disjoint part types via a `{disjoint}` Generalization Set.

---

## Part III — Mereological Structural Rules (2)

### 21. `MereologicalCycle` — Mereological Part-Whole Cycle
- **Scope:** `mereology`
- **Symptom:** A directed cycle exists along part-whole associations (`ComponentOf`, `MemberOf`, `SubCollectionOf`, `SubQuantityOf`, `Containment`): $A \to B \to \dots \to A$.
- **Ontological Risk:** Mereological parthood is strictly asymmetric and irreflexive; an entity cannot directly or transitively be a proper part of itself.
- **Solution:** Break the cycle by removing or reversing the erroneous part-whole relation.

### 22. `MereologicalReflexivity` — Mereological Irreflexivity Violation
- **Scope:** `mereology`
- **Symptom:** A class is connected to itself via a mereological association (`ComponentOf`, `MemberOf`, `SubCollectionOf`, `SubQuantityOf`, `Containment`).
- **Ontological Risk:** Violates proper-part irreflexivity ($\neg P(x, x)$).
- **Solution:** Remove the self-referential part-whole association (or model recursion across distinct hierarchical levels/subtypes such as `SubCollectionOf` between distinct sub-collectives where instances are non-identical).
