# OntoUML Stereotypes & Relations Reference

Synthesized from the [OntoUML ReadTheDocs Specification](https://ontouml.readthedocs.io/en/latest/) and the **FIT CTU BI-KOM** course materials ([Sortály.md](file:///home/dzendys_/Documents/KOM/Koncepty/OntoUML/Sortály.md), [Non-sortály.md](file:///home/dzendys_/Documents/KOM/Koncepty/OntoUML/Non-sortály.md), [Relace a relátory.md](file:///home/dzendys_/Documents/KOM/Koncepty/OntoUML/Relace%20a%20relátory.md), [Mereologie a celky.md](file:///home/dzendys_/Documents/KOM/Koncepty/OntoUML/Mereologie%20a%20celky.md), [Kolektivy a kvantity.md](file:///home/dzendys_/Documents/KOM/Koncepty/OntoUML/Kolektivy%20a%20kvantity.md), [Aspekty.md](file:///home/dzendys_/Documents/KOM/Koncepty/OntoUML/Aspekty.md)).

---

## 1. Class Stereotypes

### 1.1 Sortal Identity Providers (Rigid `+R`, Provides Identity)

| Stereotype | Ontological Nature | Abstract? | Key Rules & Constraints | Docs |
| :--- | :--- | :--- | :--- | :--- |
| `«Kind»` | Functional/physical object providing uniform identity principle | Concrete (or abstract if partitioned) | Root of identity backbone. Cannot specialize any sortal (`Kind`, `SubKind`, `Phase`, `Role`, `Collective`, `Quantity`, `Relator`, `Quality`, `Mode`) or any anti-rigid type (`Phase`, `Role`, `PhaseMixin`, `RoleMixin`). Can specialize `Category` or `Mixin`. | [RTD](https://ontouml.readthedocs.io/en/latest/classes/sortals/kind/index.html) |
| `«Collective»` | Homogeneous collection of discrete members (`>= 2`) bound by a unifying relation | Concrete/Abstract | Cannot specialize an identity provider, sortal inheriting identity, or anti-rigid type. Cannot have non-sortal subtypes. Members connect via `«MemberOf»`; sub-collectives via `«SubCollectionOf»`. Must remain homogeneous (`HetColl`). | [RTD](https://ontouml.readthedocs.io/en/latest/classes/sortals/collective/index.html) |
| `«Quantity»` | Continuous, uncountable, homogeneous matter/substance (e.g., `Wine`, `Clay`) | Concrete/Abstract | Cannot specialize an identity provider, sortal inheriting identity, or anti-rigid type. Sub-quantities connect via `«SubQuantityOf»` (`{essential}`, `1:1`); containers via `«Containment»`. | [RTD](https://ontouml.readthedocs.io/en/latest/classes/sortals/quantity/index.html) |
| `«Relator»` | Truthmaker of material relations; reifies bilateral/multilateral commitments | Concrete/Abstract | Rigid & provides identity, existentially dependent on `>= 2` distinct individuals via `«Mediation»` (sum of opposite-end min cardinalities `>= 2`). Cannot specialize other identity providers or anti-rigid types. Direct mediation to rigid types triggers `RelRig`. | [RTD](https://ontouml.readthedocs.io/en/latest/classes/sortals/relator/index.html) |
| `«Quality»` | Intrinsic aspect mapped into a structured value space (perceivable, non-perceivable, nominal) | Concrete/Abstract | Rigid & existentially dependent on a single bearer via `«Characterization»` (bearer end strictly `1..1`). Structured by `«Structuration»`. Cannot specialize sortals or anti-rigid types. | [RTD](https://ontouml.readthedocs.io/en/latest/classes/aspects/quality/index.html) |
| `«Mode»` | Intrinsic aspect without a structured value space (dispositions, skills, symptoms, liabilities) | Concrete/Abstract | Rigid & existentially dependent on a single bearer via `«Characterization»` (bearer end strictly `1..1`). Cannot specialize sortals or anti-rigid types. | [RTD](https://ontouml.readthedocs.io/en/latest/classes/aspects/mode/index.html) |

### 1.2 Sortals Inheriting Identity

| Stereotype | Rigidity | Relational Dep. | Key Rules & Constraints | Docs |
| :--- | :--- | :--- | :--- | :--- |
| `«SubKind»` | Rigid (`+R`) | No | Must have exactly one identity provider ancestor. Cannot specialize anti-rigid types (`Phase`, `Role`, `PhaseMixin`, `RoleMixin`) or non-sortals directly without an identity provider ancestor. | [RTD](https://ontouml.readthedocs.io/en/latest/classes/sortals/subkind/index.html) |
| `«Phase»` | Anti-Rigid (`-R`) | No (intrinsic state) | Must inherit from exactly one identity provider. **Must belong to a `{disjoint, complete}` Phase Partition (`GeneralizationSet` with `>= 2` sibling phases).** Cannot be a direct subtype of `Role` or `RoleMixin`, nor supertype of rigid/non-sortal types. Must be backed by an intrinsic discriminator attribute/aspect (`UndefPhase`), and cannot carry `«Mediation»` (`DepPhase`). | [RTD](https://ontouml.readthedocs.io/en/latest/classes/sortals/phase/index.html) |
| `«Role»` | Anti-Rigid (`-R`) | **Yes** | Must inherit from exactly one identity provider. Must be connected directly or indirectly (via parent `Role` or `RoleMixin`) to a `«Mediation»`, `«Material»`, `«ComponentOf»`, `«MemberOf»`, or `«SubCollectionOf»` with min cardinality `>= 1` (`FreeRole`). Cannot be supertype of rigid or mixin types. | [RTD](https://ontouml.readthedocs.io/en/latest/classes/sortals/role/index.html) |

### 1.3 Non-Sortals (Mixins — Cross-Kind Dispersion, Always `isAbstract = true`)

| Stereotype | Rigidity | Relational Dep. | Key Rules & Constraints | Docs |
| :--- | :--- | :--- | :--- | :--- |
| `«Category»` | Rigid (`+R`) | No | Always abstract. Aggregates essential properties across distinct Kinds. Cannot specialize any sortal or anti-rigid type. Subtypes must form a `{disjoint}` Generalization Set (and `{disjoint, complete}` when subtypes exhaust the abstract category). | [RTD](https://ontouml.readthedocs.io/en/latest/classes/nonsortals/category/index.html) |
| `«PhaseMixin»` | Anti-Rigid (`-R`) | No | Always abstract. Cross-kind phase partition (`{disjoint, complete}`). Cannot specialize sortals or `RoleMixin`; cannot have rigid or semi-rigid descendants. | [RTD](https://ontouml.readthedocs.io/en/latest/classes/nonsortals/phasemixin/index.html) |
| `«RoleMixin»` | Anti-Rigid (`-R`) | **Yes** | Always abstract. Cross-kind relational role mediated by a `«Relator»` and specialized by kind-specific `«Role»`s (or roles of a `«Category»`). Cannot specialize sortals; cannot have rigid/semi-rigid descendants. | [RTD](https://ontouml.readthedocs.io/en/latest/classes/nonsortals/rolemixin/index.html) |
| `«Mixin»` | Semi-Rigid | Optional | Always abstract. Must generalize at least one rigid and at least one anti-rigid descendant (`MixRig`), spanning multiple identity principles (`MixIden`). Can only specialize `Category` or another `Mixin`. | [RTD](https://ontouml.readthedocs.io/en/latest/classes/nonsortals/mixin/index.html) |

### 1.4 Value Types

- **`«Datatype»`** (also `DataType` in UML/OpenPonk): Structured value type without an independent principle of identity (e.g., `Address`, `Dimensions`, `RGBColor`). Used for typed attributes and quality value spaces.

---

## 2. Association Stereotypes & Mereology

### 2.1 Relational & Aspectual Associations

| Stereotype | Connects | Cardinality & Semantics | Docs |
| :--- | :--- | :--- | :--- |
| `«Mediation»` | `«Relator»` $\to$ participating `«Role»` / `«RoleMixin»` | Existential dependence of relator on participants. Mediated end min cardinality `>= 1`; relator must mediate `>= 2` distinct individuals. | [RTD](https://ontouml.readthedocs.io/en/latest/relationships/mediation/index.html) |
| `«Characterization»` | Bearer $\to$ `«Quality»` / `«Mode»` | Inherence; bearer end strictly **`1..1`** (aspect cannot exist without or migrate from its bearer). | [RTD](https://ontouml.readthedocs.io/en/latest/relationships/characterization/index.html) |
| `«Material»` | Entity $\leftrightarrow$ Entity (via Relator) | Derived relation (`/employedAt`, `/marriedTo`) backed by a `«Relator»` via `«Derivation»`; subject to collapsed cardinalities. | [RTD](https://ontouml.readthedocs.io/en/latest/relationships/material/index.html) |
| `«Derivation»` | `«Material»` $\leftrightarrow$ `«Relator»` | Connects a derived `«Material»` association to its truthmaker `«Relator»` (note: attaches edge-to-node, triggering STON v3 when edge anchors are used). | [RTD](https://ontouml.readthedocs.io/en/latest/relationships/derivation/index.html) |
| `«Formal»` (`«DomainFormal»`, `«Comparative»`) | Entity $\leftrightarrow$ Entity | Derived formal relation (`/olderThan`, `/heavierThan`) reducible to comparing qualities/attributes of the relata (`UndefFormal` if neither side has qualities). | [RTD](https://ontouml.readthedocs.io/en/latest/relationships/formal/index.html) |
| `«Structuration»` | `«Quality»` $\to$ Quality space / `«Datatype»` | Associates a `«Quality»` with its structured value space. | [RTD](https://ontouml.readthedocs.io/en/latest/relationships/structuration/index.html) |
| `«ExternalDependence»` | `«Mode»`/`«Quality»` $\to$ external entity | Models external existential dependence of an intrinsic moment on an entity other than its bearer. | — |

### 2.2 Mereological (Part-Whole) Associations

| Stereotype | Whole $\leftrightarrow$ Part | Transitivity | Key Constraints | Docs |
| :--- | :--- | :--- | :--- | :--- |
| `«ComponentOf»` | Functional Complex $\leftrightarrow$ Functional Complex | Context-dependent (not generally transitive) | Heterogeneous functional components (`HomoFunc` if only 1 part type with `>= 2`). Supports `{essential}`, `{inseparable}`, `{immutablePart}`, `{immutableWhole}`. | [RTD](https://ontouml.readthedocs.io/en/latest/relationships/aggregations/componentOf/index.html) |
| `«MemberOf»` | `«Collective»` $\leftrightarrow$ Member (`Kind`/complex/`Collective`) | Intransitive | Whole must be `«Collective»`; members must be homogeneous (`HetColl` if mixed kinds). | [RTD](https://ontouml.readthedocs.io/en/latest/relationships/aggregations/memberOf/index.html) |
| `«SubCollectionOf»` | `«Collective»` $\leftrightarrow$ `«Collective»` | Transitive (preserves membership with `MemberOf`) | Both ends must be `«Collective»`; part-end max multiplicity `1`. | [RTD](https://ontouml.readthedocs.io/en/latest/relationships/aggregations/subCollectionOf/index.html) |
| `«SubQuantityOf»` | `«Quantity»` $\leftrightarrow$ `«Quantity»` | Transitive | Both ends must be `«Quantity»`; non-shareable; part-end multiplicity strictly `1`; always `{essential}`. | [RTD](https://ontouml.readthedocs.io/en/latest/relationships/aggregations/subQuantityOf/index.html) |
| `«Containment»` | Container (`«Kind»`) $\leftrightarrow$ `«Quantity»` | Intransitive | Standard multiplicity `1:1` (`EmptyBottle`/`FilledBottle` phases if container may be empty). | [RTD](https://ontouml.readthedocs.io/en/latest/relationships/aggregations/containment/index.html) |

### 2.3 Modal & Aggregation Tags

- **Modal tags** (all require lower multiplicity **`>= 1`** on the constrained end):
  - `{essential}`: Whole cannot exist without that specific part instance (rigid whole).
  - `{inseparable}`: Part cannot exist without that specific whole instance (rigid part).
  - `{immutablePart}`: Whenever the **anti-rigid** whole (`Phase`/`Role`) exists in that state, its part must remain the exact same instance.
  - `{immutableWhole}`: Whenever the **anti-rigid** part (`Phase`/`Role`) exists in that state, its whole must remain the exact same instance.
- **Aggregation kinds:** `shared` (hollow diamond, whole-end upper bound `*`) vs. `composite` (filled diamond, whole-end upper bound strictly **`1`**).

---

## 3. Core OntoUML Axioms & Generalization Sets

1. **Identity Backbone:** Every sortal instance belongs to exactly one identity provider (`Kind`, `Collective`, `Quantity`, `Relator`, `Quality`, `Mode`).
2. **Rigidity Rule:** $\neg(\text{Rigid} \to \text{AntiRigid})$ — a rigid type (`Kind`, `SubKind`, `Category`, etc.) can never specialize an anti-rigid type (`Phase`, `Role`, `PhaseMixin`, `RoleMixin`).
3. **Generalization Set Constraints:**
   - **Phase / PhaseMixin Partitions:** MUST be grouped in a `GeneralizationSet` with `{disjoint, complete}` and `>= 2` sibling phases.
   - **Category Subtypes:** Must be `{disjoint}` (different identity providers are disjoint), and `{disjoint, complete}` when exhaustive.
   - **Homogeneous Rigidity:** A `GeneralizationSet` under a rigid supertype must not mix rigid and anti-rigid subtypes (`GSRig`).
