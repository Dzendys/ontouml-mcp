---
name: openponk
description: >-
  Actionable playbook and reference for working with OpenPonk, OntoUML conceptual models,
  .opp archives (XMI + STON v1/v2/v3), headless Pharo automation, and the standalone ontouml-mcp
  / ontouml_bridge MCP & CLI tooling. Use whenever inspecting or editing OntoUML models
  (live in OpenPonk GUI or offline in .opp/.ouml), checking the 20 official OntoUML
  anti-patterns + mereology, or running OpenPonk CLI/headless verifications.
---

# OpenPonk & OntoUML Agent Playbook

Operational runbook for creating, inspecting, debugging, and verifying **OntoUML** conceptual models with **OpenPonk** and **`ontouml-mcp`** (`ontouml_bridge`), both live against a running OpenPonk GUI and offline on `.opp` / `.ouml` files.

---

## 1. Live vs. Offline Modes (Check First)

Always check connectivity before deciding how to operate:

1. Call `get_live_status`:
   - **ONLINE** (`OPLiveSyncZnServer` listening on `127.0.0.1:9099` or `OPENPONK_LIVESYNC_PORT`):
     - Requires the `Dzendys/class-editor` OpenPonk build (`OPLiveSyncServer` + `OPLiveSyncZnServer`). Vanilla upstream OpenPonk releases do not include the HTTP Live Sync server.
     - `add_class`, `update_class`, `add_association`, `add_generalization`, `add_generalization_set`, `remove_element`, `load_into_live`, `layout_live_diagram`, `save_live_project`, `export_live_preview`, `verify_model`, and `detect_antipatterns` interact directly with the open diagram canvas in real time.
   - **OFFLINE** (OpenPonk GUI closed or vanilla build):
     - Every modeling, inspection, compilation, and verification tool still works cleanly on `.opp`, `.ouml`, or in-memory models passed via `model_code_or_path` (set `live: false` or pass a file path).
     - You only need the standalone `ontouml-mcp` binary / `.pyz` / Python package — Pharo does not need to run for offline `.opp` / `.ouml` authoring or validation.

---

## 2. Agent Playbooks

### Playbook A: Inspect, Audit & Fix an Existing `.opp` or Live Model
1. **Load into context**:
   - Live diagram: call `get_live_status` → `get_live_model(format="dsl")` (or `"json"` for bounds/UUIDs).
   - Offline file: call `serialize_project(opp_path="model.opp", include_layout=True, include_issues=True)` to inspect the entire model as concise OUML DSL plus inline validation warnings.
2. **Validate & scan anti-patterns**:
   - Call `verify_model(model_code_or_path="live", engine="combined", highlight=True)` (or pass the `.opp`/`.ouml` path for `engine="python"`).
   - Call `detect_antipatterns(model_code_or_path="live", engine="combined", highlight=True)` to scan all 20 official OntoUML anti-patterns + mereological axioms and highlight offenders on the canvas.
3. **Fix iteratively**:
   - Change wrong stereotype, abstractness, or attributes on an existing class: `update_class(name=..., stereotype=..., is_abstract=..., attributes=..., replace_attributes=...)`. *(Note: `update_class` updates stereotype/abstractness/attributes — it does not rename classes; use `remove_element` + `add_class` if a rename is needed.)*
   - Group `«Phase»` subclasses into a `{disjoint, complete}` partition: `add_generalization_set(name=..., general_classifier=..., specific_classifiers=[...], is_disjoint=True, is_complete=True)`.
   - Replace/remove broken links or classes: `remove_element(name=..., kind=...)` then `add_association` / `add_generalization` / `add_class`.
4. **Re-verify & save**:
   - Re-run `verify_model` and `detect_antipatterns` until 0 errors / 0 unintended warnings remain.
   - In live mode: run `layout_live_diagram`, `save_live_project`, and optionally `export_live_preview(output_path="preview.png")`.

### Playbook B: Build a Sound OntoUML Model Step by Step (7-Step Method)
Follow this order so every specialization has an identity provider and zero avoidable anti-patterns appear:
1. **Identity Backbone**: Create root sortals first (`Kind`, `Collective`, `Quantity`, `Relator`) using `add_class`.
2. **Rigid Specializations**: Add `SubKind`s with `extends="<Parent>"`; group mutually exclusive subkinds with `add_generalization_set(..., is_disjoint=True, is_complete=...)`.
3. **Intrinsic States (`Phase`)**:
   - Ensure the supertype defines a discriminator attribute (e.g., `age: Integer`, `status: String`) or characterized `Quality`/`Mode` (prevents `UndefPhase`).
   - Add **at least 2** sibling `Phase` classes with `extends="<Parent>"`.
   - **MUST call `add_generalization_set`** explicitly with `is_disjoint=True, is_complete=True` and all sibling phases in `specific_classifiers` (prevents `MissingPhasePartition` and `SolitaryPhase`).
4. **Relational Roles (`Role`)**:
   - Add `Role` classes with `extends="<IdentityProviderOrRole>"`.
   - Connect every `Role` to a `Relator` via `Mediation` with target multiplicity `1` or `1..*` (prevents `FreeRole` and `RelRig`; avoid connecting two unrelated relators to one role → `MultDep`).
   - Connect `Material` relations to a `Relator` via `Derivation`.
5. **Non-Sortal Abstractions (`Category`, `Mixin`, `RoleMixin`, `PhaseMixin`)**:
   - Always abstract (`is_abstract=True`, auto-enforced by `add_class`).
   - Add generalizations from the specialized concrete/role classes (`add_generalization`), ensuring members span `>= 2` identity providers (prevents `MixIden`) and `Mixin` has both rigid and anti-rigid descendants (prevents `MixRig`).
6. **Mereology & Aspects**:
   - `ComponentOf` (functional complex), `MemberOf` (homogeneous `Collective`, avoid `HetColl`), `SubCollectionOf` (collective→collective), `SubQuantityOf` (quantity→quantity, `essential=True`, `1:1`), `Containment` (`Quantity`→container), `Characterization` (`Quality`/`Mode`→bearer with `1..1` on bearer).
   - Modal tags (`essential`, `inseparable`, `immutable_part`, `immutable_whole`) ALWAYS require lower multiplicity `>= 1` on the constrained end.
7. **Layout, Verify, Persist**: Run `verify_model`, `detect_antipatterns`, `layout_live_diagram`, `save_live_project`.

### Playbook C: OUML DSL Authoring & Live Preview
1. Write or edit OUML DSL text (supports quoted `"Class Name"` or unquoted `ClassName` identifiers).
2. Call `deserialize_project(code=dsl, output_opp_path="out.opp")` to compile an `.opp` archive (OMG UML 2.5 XMI + STON v2 diagram).
3. If OpenPonk is running, push the model directly onto the open canvas with `load_into_live(code_or_path="out.opp", layout=True)`, then inspect or export with `export_live_preview(output_path="preview.png")`.

---

## 3. Complete MCP Tool Reference (21 Tools)

| Category | Tools | Notes |
|---|---|---|
| **Live Sync & Preview** | `get_live_status`, `get_live_model`, `load_into_live`, `layout_live_diagram`, `save_live_project`, `export_live_preview`, `openponk_eval` | `get_live_model` supports `format="dsl"` or `"json"`. `export_live_preview` writes PNG. |
| **Model Authoring (Live & Offline)** | `add_class`, `update_class`, `add_association`, `add_generalization`, `add_generalization_set`, `remove_element` | Auto-targets live OpenPonk when online unless `live=False` or offline path is passed. |
| **`.opp` ↔ `.ouml` Conversion** | `serialize_project`, `deserialize_project` | Supports `include_layout`, `include_issues`, `template_opp_path`, `use_pharo_native`. |
| **Verification & Anti-Patterns** | `verify_model`, `detect_antipatterns` | `engine`: `"auto"` (`"combined"` when live, `"python"` when offline), `"python"`, `"openponk"`, `"combined"`; `highlight=True` highlights canvas elements. |
| **Reference Knowledge** | `get_stereotype_info`, `list_stereotypes`, `get_antipattern_info`, `list_antipatterns` | Covers all 28 stereotypes/relations and 22 anti-pattern/mereology definitions. |

**MCP Prompts (`prompts/get`):** `ontouml_rules`, `stereotype_guide(stereotype)`, `antipattern_advisor(code?)`.

---

## 4. Complete OntoUML Anti-Pattern Catalog (20 Official + 2 Mereological)

Query detailed symptoms, detection criteria, and refactoring steps anytime via `get_antipattern_info(code)` or read `docs/ontouml/antipatterns_catalog.md` in the `ontouml-mcp` repository.

### Core 8 (BI-KOM Lecture 05)
1. **`BinOver`** — Association between overlapping types (reflexive, ancestor/descendant, or non-disjoint siblings) → Add `{disjoint}` roles/GS or OCL anti-reflexivity (`self.target <> self`).
2. **`DepPhase`** — `«Phase»` mediated to a `«Relator»` → Change stereotype to `«Role»` (or separate intrinsic phase from relational role).
3. **`FreeRole`** — `«Role»` without direct/inherited relational dependency (or sub-role adding no new relation) → Add `Relator` + `Mediation`, OCL derivation, or change to `«Phase»`/`«SubKind»`.
4. **`HetColl`** — `«Collective»` with `MemberOf` from distinct identity providers → Convert to functional complex (`ComponentOf`) or homogeneous `SubCollectionOf` sub-collectives.
5. **`MixRig`** — `«Mixin»` whose descendants are all rigid or all anti-rigid → Change to `«Category»` (rigid) or `«RoleMixin»`/`«PhaseMixin»` (anti-rigid).
6. **`MultDep`** — Sortal/`«Role»` directly mediated by `>= 2` unrelated `«Relator»`s → Split into orthogonal `«Role»`s (one per relator).
7. **`RelRig`** — `«Relator»` mediating a rigid sortal directly (contingent/non-readOnly) → Insert intermediate `«Role»`/`«RoleMixin»` (or reclassify rigid type as `«Mode»`).
8. **`UndefPhase`** — `«Phase»` partition lacking discriminator attribute or characterized `Quality`/`Mode` on supertype → Add state attribute/aspect or convert to `«Role»`s.

### Extended 12 (Full OntoUML / OpenPonk `OPOntoUMLValidator` Coverage)
9. **`DecInt`** — Class with `>= 2` concrete non-abstract parents → Fix GS/identity provider or drop redundant generalization.
10. **`GSRig`** — Rigid supertype's `GeneralizationSet` mixes rigid and anti-rigid subtypes → Split GS or fix stereotypes.
11. **`HomoFunc`** — Functional complex with a single `ComponentOf` part type (`lower >= 2`) → Change to `Collective` + `MemberOf` or add distinct parts.
12. **`ImpAbs`** — Association end (`upper >= 2`) targets a supertype with `>= 2` subtypes → Refine with `{subsets}` associations or OCL subtype multiplicity.
13. **`MixIden`** — Non-sortal whose sortal subtypes all share one single identity provider → Convert to a Sortal (`SubKind`/`Phase`/`Role`) or generalize additional Kinds.
14. **`PartOver`** — Part linked via multiple part-whole edges to overlapping wholes (`upper sum >= 2`) → Make wholes `{disjoint}` or add OCL `excludesAll`.
15. **`RelComp`** — Association pair `A` (`lower >= 1, upper > 1` on target) and `B` connecting compatible endpoints → Add OCL composition invariant (`excludes`/`includes`).
16. **`RelOver`** — `«Relator»` mediating overlapping types (`upper sum >= 2`) → Make mediated roles `{disjoint}` or add OCL `excludesAll`.
17. **`RelSpec`** — Two associations connecting identical or compatible supertype/subtype pairs → Specify `{subsets}`, `{redefines}`, or disjointness invariant.
18. **`RepRel`** — `«Relator»` where all mediations allow `upper > 1` → Tighten multiplicity to `1` or add OCL uniqueness invariant.
19. **`UndefFormal`** — `«Formal»`/`«DomainFormal»` between types lacking attributes or qualities → Add attributes/`Quality`/`Mode` + derivation invariant.
20. **`WholeOver`** — Whole linked via multiple part-whole edges to overlapping parts (`upper sum >= 2`) → Make parts `{disjoint}` or add OCL `excludesAll`.

### Mereology & Structural Axioms
- **`MereologicalCycle`** (cycle in part-whole graph) & **`MereologicalReflexivity`** (self-parthood).
- **`MissingPhasePartition`**, **`IncompletePhasePartition`**, **`SolitaryPhase`**, **`OrphanPhase`**.
- **`NoIdentityProvider`**, **`MultipleIdentityProviders`**, **`IdentityProviderSpecializesIdentityProvider`**, **`RigiditySpecializationViolation`**, **`NonSortalNotAbstract`**.
- **`SubCollectionOfNonCollective`**, **`SubQuantityOfNonQuantity`**, **`SubQuantityNotEssential`**, **`ContainmentWithoutQuantity`**, **`CharacterizationNonAspect`**, **`CharacterizationBearerMultiplicity`**, **`ModalMultiplicityViolation`**, **`RelatorInsufficientMediations`**.

---

## 5. CLI & Standalone Binary Usage

Works via the standalone binary (`ontouml-mcp`), zipapp (`python3 ontouml-mcp.pyz`), or module (`python3 -m ontouml_bridge`):

```bash
ontouml-mcp serialize model.opp -o model.ouml          # .opp -> OUML DSL
ontouml-mcp deserialize model.ouml -o rebuilt.opp     # OUML DSL -> .opp (STON v2)
ontouml-mcp inspect model.opp                         # Quick summary of classes/assocs/GS
ontouml-mcp verify model.opp --strict                 # Full OntoUML + anti-pattern check
ontouml-mcp antipatterns model.opp --json             # 20 anti-patterns + mereology scan
ontouml-mcp                                           # Start MCP stdio server (same as `mcp`)
```

---

## 6. OpenPonk Internals, STON v2/v3 & Headless Pharo Runbook

- **`.opp` Archive Layout**: ZIP containing `project/export-info.json`, `project.json`, `models.json`, and `models/<uuid>/model/model.xml` (OMG UML 2.5 XMI + `<OntoUML:*>` tags; `Datatype` uses `uml:DataType`) + `diagrams/1-<name>.ston` (`OPOpenPonkDiagram` STON).
- **STON v1/v2/v3 Compatibility**:
  - OpenPonk (`OPStonDiagramSerializer`) imports STON versions `1..3`. Version `3` (introduced in `OpenPonk/openponk@5576cb7a`) adds `#sourceAnchorBalance` / `#targetAnchorBalance` on `OPEdge` when an edge attaches to another edge (`hasEdgeAttachedToEdge`), and otherwise exports version `2`.
  - `ontouml-mcp` parses STON v1, v2, and v3 cleanly and emits valid STON v2 shapes (`#targetEdges : [ ]`, `#sourceEdges : [ ]`, `#ownedElements : [ ]` included to avoid Pharo `SRToManyLink` cycles).
- **Hardened Live Sync (`OPLiveSyncZnServer` + `OPLiveSyncServer`)**:
  - Binds strictly to loopback `127.0.0.1` with `SO_REUSEADDR = 1`, synchronous bind before fork on `Processor lowIOPriority`, and clean socket/process teardown on both quit and image snapshot (`shutDown:`).
  - Env vars: `OPENPONK_LIVESYNC_PORT` (default `9099`), `OPENPONK_LIVESYNC_AUTOSTART` (`0`/`1`; disabled by default in `--headless` runs to prevent port conflicts).
  - UI mutations synchronize via `UIManager default defer:` (`runOnUIAndWait:`); live validation/anti-pattern endpoints (`/verify`, `/antipatterns`) call OpenPonk's `OPOntoUMLValidator`.
- **Headless Pharo CLI**:
  ```bash
  # Evaluate Smalltalk expression (keep OPENPONK_LIVESYNC_AUTOSTART=0 unless starting LiveSync deliberately)
  OPENPONK_LIVESYNC_AUTOSTART=0 ./pharo/bin/pharo --headless ./image/openponk-class-editor.image eval "<smalltalk>"

  # Run OpenPonk-ClassEditor SUnit suite
  ./pharo/bin/pharo --headless ./image/openponk-class-editor.image test OpenPonk-ClassEditor-Tests
  ```
