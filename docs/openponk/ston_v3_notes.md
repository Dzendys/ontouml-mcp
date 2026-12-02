# OpenPonk STON v3 Serialization Notes

Derived directly from `OpenPonk/openponk` commit [`5576cb7ae677d2d602d97635c98dd2fb14a7c056`](https://github.com/OpenPonk/openponk/commit/5576cb7ae677d2d602d97635c98dd2fb14a7c056) (*"Added core OPEdge endpoint anchor integration, undo command, and v3 STON versioning"*, 2026-12-02).

## 1. Summary of Changes in Commit `5576cb7a`

OpenPonk's persistence layer uses directory-based mementos (`OPMementoDirectorySerializer`) inside `.opp` ZIP archives, writing `export-info.json` metadata alongside `model/` and `diagrams/*.ston`. Commit `5576cb7a` introduces **edge-to-edge endpoint anchoring** (allowing an `OPEdge` source or target to attach along another host `OPEdge`, e.g., OntoUML `Derivation` connecting to a `Material` association) and **feature-gated STON v3 export versioning**.

## 2. Serializer Version Bounds (`OPSerializer`, `OPStonDiagramSerializer`, `OPStonModelSerializer`)

- **`OPStonDiagramSerializer`:**
  - `minImportVersion`: `1`
  - `exportVersion` (default): `2`
  - `maxImportVersion`: `3`
  - `formatName`: `#ston`
  - **Dynamic version selection (`exportVersionForDiagrams:`):**
    - If **any** diagram in `aCollectionOfDiagrams` satisfies `eachDiagram hasEdgeAttachedToEdge`, `OPStonDiagramSerializer` writes **`version: 3`** in `diagrams/export-info.json`.
    - Otherwise (standard node-to-node diagrams), it exports **`version: 2`** in `diagrams/export-info.json` and omits nil anchor balance keys (`sourceAnchorBalance`, `targetAnchorBalance`) from the STON output.
- **`OPStonModelSerializer`:**
  - `minImportVersion`: `1`
  - `exportVersion`: `2` (hook `exportVersionForModel:` defaults to `self class exportVersion`)
  - `maxImportVersion`: `3`
- **`OPMementoDirectorySerializer`:**
  - `saveDiagramsOf:to:` computes `diagramSerializer exportVersionForDiagrams: aMemento diagrams` and saves `diagrams/export-info.json` via `saveExportInfo:to:`.
  - `saveModelOf:to:` computes `modelSerializer exportVersionForModel: aMemento model` and saves `model/export-info.json`.
- **`OPSerializer class >> forExportInfo:`:**
  - Rejects `version > maxImportVersion` (e.g., `version: 4`) with `OPUnsupportedSerializer`.
  - Resolves tie-breaking when multiple serializers share identical `minImportVersion` and `maxImportVersion`.

## 3. New `OPEdge` STON Fields & Semantics

`OPEdge class >> stonAllInstVarNames` now includes:
```smalltalk
super stonAllInstVarNames , #( #source #target #waypoints #sourceAnchorBalance #targetAnchorBalance )
```

- **`sourceAnchorBalance` / `targetAnchorBalance`:** Optional `Number` clamped to `[0, 1]` (representing normalized anchor position along a host edge; defaults to `0.5` at render time when `nil`).
- **Omission on v2:** When a diagram has no edge-to-edge attachments, `sourceAnchorBalance` and `targetAnchorBalance` are `nil` and omitted from the serialized `.ston` file (`export-info.json` stays at `version: 2`).
- **Legacy v1 & v2 Compatibility:** Loading legacy v1 or v2 `.ston` diagrams materializes `OPEdge` instances with `sourceAnchorBalance = nil` and `targetAnchorBalance = nil`.
- **Cycle Prevention:** `OPEdge >> source:` / `target:` and `OPDiagramElement >> dependsOnDiagramElement:` / `OPEdge >> wouldCreateEdgeCycleWith:` guard against circular edge-to-edge attachments and self-owned label attachments.
- **Undo Support:** `OPModifyEdgeAnchorCommand` records `oldBalance` and `newBalance` for `#source` / `#target` without marking the domain model dirty (`affectsModel` is `false`).

## 4. Implications for `ontouml-mcp` / External `.opp` Tooling

1. **Reading `.opp` / `.ston` files:** Must accept `diagrams/export-info.json` and `model/export-info.json` versions **`1`, `2`, and `3`** (STON v1/v2/v3 compatibility), and gracefully parse or ignore `#sourceAnchorBalance` and `#targetAnchorBalance` on `OPEdge` subclasses when present.
2. **Writing `.opp` / `.ston` files:** Standard node-to-node diagrams remain valid as `version: 2` (omitting nil anchor balances). If edge-to-edge attachments (such as `Derivation` targeting an association edge) are emitted with anchor balances, `diagrams/export-info.json` should declare `version: 3` (or OpenPonk v5 will still import v1–v3).
