# OpenPonk Platform Overview

Synthesized from [openponk.org](https://openponk.org), [`OpenPonk/.github`](https://github.com/OpenPonk/.github), and the individual OpenPonk repository READMEs.

## 1. What OpenPonk Is

**OpenPonk** is an open, extensible metamodeling platform and diagram workbench implemented in [Pharo](https://pharo.org/) Smalltalk, developed at the Centre for Conceptual Modeling and Implementation (CCMi), Faculty of Information Technology, Czech Technical University in Prague (FIT CTU).

- **Desktop & Platform Support:** Portable 64-bit desktop builds for Windows, Linux, and macOS (32-bit OSes are not supported).
- **Pharo Version Compatibility:**
  - OpenPonk v5 / `master` branch: **Pharo 14**
  - OpenPonk v4: **Pharo 12**
  - Earlier versions (v3 -> Pharo 9, v2 -> Pharo 8; v1 and 0.x are no longer loadable).
- **Supported Notations:**
  - UML Class Diagrams (OMG UML 2.5 metamodel & XMI support via `class-editor`)
  - **OntoUML** (ontologically focused UML profile, pattern wizards, verifications, and UML transformations)
  - BORM ORD, BPMN 2.0, Petri Nets, Finite State Machines (FSM), Markov Chains, ERD, DEMO.

## 2. Five-Layer Runtime Architecture

From [`architecture_core.md`](./architecture_core.md):

1. **Domain Model (`Models` tag):** Pure domain concepts (e.g., `OpenPonk-UML-Metamodel` classes or subclasses of `OPModelObject`). Only mandatory requirement is implementing `#uuid`. Persistent.
2. **ViewModel (`ViewModels` tag):** Unified API over heterogeneous domain models for structural hierarchy, element creation/deletion, labels/icons, and property forms (`OPPropertiesForm` / `OPDynamicForm` / Magritte). Transient.
3. **DiagramElement / Shape (`DiagramElements` tag):** Visual state (`OPDiagramElement`, `OPNode`, `OPBoundNode`, `OPEdge`, `OPDiagram` / `OPOpenPonkDiagram`) wrapping Roassal3 `RSCanvas` / `RSShape` bounds, waypoints, anchor balances, and styling. Persistent.
4. **Controller (`Controllers` tag):** `OPDiagramController` and `OPElementController` mediating canvas interactions, announcements, and `OPCommand`s via `OPUndoManager`. Transient (exists only for open diagram tabs).
5. **Workbench & Editor GUI (`OpenPonk-Spec`):** Spec2 `OPWorkbench`, tabbed `OPEditor`s, Project Tree, tool palettes, and `OPCanvasPresenter` (`SpRoassalPresenter`).

**Single-Representation Invariant:** Within a single diagram, a domain model element is represented by at most one `DiagramElement` (`Shape`) and at most one `OPElementController`.

## 3. UML & OntoUML Repository Ecosystem

| Repository | Purpose | Key Packages |
| :--- | :--- | :--- |
| `openponk` | Core platform (Roassal3 wrapper, Core, Morphic, Spec2 GUI, persistence, Undo/Redo) | `OpenPonk-Roassal`, `OpenPonk-Core`, `OpenPonk-Morphic`, `OpenPonk-Spec` |
| `class-editor` | UML Class Diagram editor, profile UI, profile generator wizard (`complete` group pulls OntoUML) | `OpenPonk-ClassEditor`, `OpenPonk-ClassEditor-Plugins` |
| `uml-metamodel` | Meta-layer + generated OMG UML 2.5 metamodel (*generated — never edit manually*) | `OpenPonk-UML-Meta`, `OpenPonk-UML-Metamodel` |
| `uml-profiles` | UML profile registration and stereotype application mechanism | `OpenPonk-UML-Profiles` |
| `uml-xmi` | XMI serialization/deserialization for UML models & applied profiles | `OpenPonk-UML-XMI` |
| `ontouml-profile` | OntoUML stereotype profile and Class Editor UI extension | `OpenPonk-OntoUML-Profile`, `OpenPonk-OntoUML-Plugin` |
| `ontouml-modelquery` | Query utilities over OntoUML-stereotyped UML models | `OpenPonk-OntoUML-ModelQuery` |
| `ontouml-patterns` | Ontology-driven design pattern templates & wizards | `OpenPonk-OntoUML-Patterns` |
| `ontouml-verifications` | OntoUML syntax/semantics rules, anti-pattern detection, diagnostic UI | `OpenPonk-OntoUML-Verifications` |
| `openponk-ontouml-to-uml-transformation` | Model-to-model transformation from OntoUML to implementation UML | `OpenPonk-OntoUML-Transformations` |
| `validation` | Headless model validation framework (`model` group) + transient diagram highlighting & Spec2 UI | `OpenPonk-ModelValidation`, `OpenPonk-Validation` |
| `specs-repository` | Published XMI profile definitions (e.g., `https://openponk.org/OntoUML/1.0/OntoUML.profile.xmi`) | — |

## 4. Metacello Installation Snippets

- **Class Editor (complete with OntoUML & Git):**
  ```smalltalk
  Metacello new
      baseline: 'OpenPonkClassEditor';
      repository: 'github://OpenPonk/class-editor';
      load: 'complete'.
  ```
- **Core Platform Only:**
  ```smalltalk
  Metacello new
      baseline: 'OpenPonk';
      repository: 'github://OpenPonk/openponk';
      load.
  ```
- **Headless Validation Engine Only (no GUI):**
  ```smalltalk
  Metacello new
      baseline: 'OpenPonkValidation';
      repository: 'github://OpenPonk/validation:main';
      load: 'model'.
  ```
