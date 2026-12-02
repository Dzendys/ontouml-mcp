# OntoUML MCP (`ontouml-mcp`)

Cross-platform **Model Context Protocol (MCP)** server, **OUML DSL** compiler, **OpenPonk `.opp`** converter, and **20+ OntoUML anti-pattern validation engine** with zero external runtime dependencies (Python 3.10+ standard library only).

## Features

- **Zero Runtime Dependencies**: Pure Python 3.10+ stdlib—compiles cleanly to standalone binaries on Linux, macOS, and Windows.
- **Full OpenPonk `.opp` Interoperability**: Bidirectional conversion between OpenPonk `.opp` archives (OMG UML 2.5 XMI + STON v1/v2/v3 diagrams) and human/LLM-friendly OUML DSL.
- **Live Sync with OpenPonk GUI**: Real-time model inspection, class/association/generalization injection, updates, deletion, XMI loading, layout, verification highlighting, and PNG preview export over `OPLiveSyncServer`.
- **Complete 20+ Anti-Pattern & Ontological Validator**:
  - All 20 classic OntoUML anti-patterns: `BinOver`, `DecInt`, `DepPhase`, `FreeRole`, `GSRig`, `HetColl`, `HomoFunc`, `ImpAbs`, `MixIden`, `MixRig`, `MultDep`, `PartOver`, `RelComp`, `RelOver`, `RelRig`, `RelSpec`, `RepRel`, `UndefFormal`, `UndefPhase`, `WholeOver`
  - Structural & mereological rules: `MereologicalCycle`, `MereologicalReflexivity`, `MissingPhasePartition`, `IncompletePhasePartition`, `SolitaryPhase`, `OrphanPhase`, `NoIdentityProvider`, `MultipleIdentityProviders`, `IdentityProviderSpecializesIdentityProvider`, `RigiditySpecializationViolation`, `NonSortalNotAbstract`, `SubCollectionOfNonCollective`, `SubQuantityOfNonQuantity`, `SubQuantityNotEssential`, `ContainmentWithoutQuantity`, `CharacterizationNonAspect`, `CharacterizationBearerMultiplicity`, `ModalMultiplicityViolation`, `RelatorInsufficientMediations`.

## Installation

### From Source (Editable or Wheel)

```bash
pip install -e .
```

Or build and install the wheel:

```bash
python scripts/build_binary.py --target wheel
pip install dist/ontouml_mcp-2.0.0-py3-none-any.whl
```

### Standalone ZipApp (`.pyz`)

```bash
python scripts/build_binary.py --target zipapp
python dist/ontouml-mcp.pyz --help
```

### Standalone Native Binary (PyInstaller)

```bash
pip install -e ".[build]"
python scripts/build_binary.py --target pyinstaller
```

Produces `dist/ontouml-mcp` (Linux/macOS) or `dist/ontouml-mcp.exe` (Windows).

## CLI Usage

Running `ontouml-mcp` with no arguments (or `ontouml-mcp mcp`) starts the MCP stdio server. Subcommands work on both `ontouml-mcp` and `ontouml-bridge`:

```bash
# Serialize OpenPonk .opp project to OUML DSL
ontouml-bridge serialize model.opp -o model.ouml --bounds

# Compile OUML DSL into OpenPonk .opp archive
ontouml-bridge deserialize model.ouml -o model.opp

# Inspect .opp or .ouml summary
ontouml-bridge inspect model.opp

# Verify OntoUML rules & anti-patterns (use --strict to exit 1 on errors)
ontouml-bridge verify model.opp --strict

# Scan specifically for the 20+ OntoUML anti-patterns
ontouml-bridge antipatterns model.opp --json

# Start MCP stdio server
ontouml-mcp
```

## MCP Client Configuration

### Linux / macOS

```json
{
  "mcpServers": {
    "ontouml": {
      "command": "ontouml-mcp",
      "args": []
    }
  }
}
```

Or using the standalone `.pyz` / PyInstaller binary:

```json
{
  "mcpServers": {
    "ontouml": {
      "command": "/path/to/dist/ontouml-mcp",
      "args": []
    }
  }
}
```

### Windows

```json
{
  "mcpServers": {
    "ontouml": {
      "command": "C:\\path\\to\\ontouml-mcp.exe",
      "args": []
    }
  }
}
```

## Environment Variables

- `OPENPONK_LIVESYNC_PORT`: Override OpenPonk LiveSync HTTP port (default: `9099`).
- `OPENPONK_PHARO_BIN`: Explicit path to Pharo VM binary for headless `.opp` finalization.
- `OPENPONK_IMAGE`: Explicit path to OpenPonk `.image` file for headless finalization.
- `OPENPONK_HOME`: OpenPonk installation root directory.
- `ONTOUML_MCP_DEBUG_LOG`: Optional file path to enable opt-in MCP JSON-RPC traffic logging.

## Agent Skill (`skills/openponk`)

A portable agent skill describing live vs. offline workflows, all 21 MCP tools, the 20 OntoUML anti-patterns + mereology rules, `.opp` / STON v1–v3 internals, and headless Pharo commands is bundled at [`skills/openponk/SKILL.md`](skills/openponk/SKILL.md).

Install or link it into an agent's skills directory (for example Antigravity, Claude Code, Codex, or Cursor):

```bash
mkdir -p ~/.gemini/config/skills/openponk
ln -sf /path/to/ontouml-mcp/skills/openponk/SKILL.md ~/.gemini/config/skills/openponk/SKILL.md
```

## Development & Testing

```bash
pip install -e ".[dev]"
pytest -v
```
