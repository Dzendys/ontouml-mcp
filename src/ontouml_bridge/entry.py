"""Unified cross-platform entrypoint for ontouml-mcp binary and zipapp."""

from __future__ import annotations

import sys


def main_mcp() -> int:
    """Launch MCP stdio server by default, or dispatch CLI subcommands when provided."""
    args = sys.argv[1:]
    if not args or args[0] == "mcp":
        from ontouml_bridge.mcp_server import main as run_mcp

        run_mcp()
        return 0

    from ontouml_bridge.cli import main as run_cli

    return int(run_cli(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main_mcp())
