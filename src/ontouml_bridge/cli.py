"""OntoUML Bridge CLI Interface.

Command-line tool to serialize, deserialize, inspect, verify, scan anti-patterns,
and run the OntoUML MCP server.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from .antipatterns import ALL_ANTIPATTERN_CODES, check_model
from .converter import dsl_to_opp, load_opp, opp_to_dsl
from .dsl import parse_dsl
from .live_client import get_live_model_dict, is_live_available, live_model_to_ontouml
from .model import OntoUMLModel


def _load_model_from_arg(input_ref: str) -> OntoUMLModel:
    if input_ref == "live":
        if not is_live_available():
            raise ConnectionError("OpenPonk live instance is not reachable.")
        return live_model_to_ontouml(get_live_model_dict())
    if input_ref.endswith(".opp"):
        return load_opp(input_ref)
    with open(input_ref, "r", encoding="utf-8") as f:
        return parse_dsl(f.read())


def _issue_to_dict(iss) -> dict:
    return {
        "severity": iss.severity,
        "code": iss.code,
        "title": iss.title,
        "message": iss.message,
        "affected_elements": list(iss.affected_elements),
        "suggestion": iss.suggestion,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ontouml-bridge",
        description="OntoUML Bridge CLI (serialize, deserialize, inspect, verify, antipatterns, mcp)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # serialize: opp -> ouml
    ser_parser = subparsers.add_parser("serialize", help="Convert .opp file to .ouml DSL")
    ser_parser.add_argument("input_opp", help="Path to input .opp file")
    ser_parser.add_argument("-o", "--output", help="Path to output .ouml file (prints to stdout if omitted)")
    ser_parser.add_argument("--bounds", action="store_true", help="Include coordinates in DSL")
    ser_parser.add_argument("--issues", action="store_true", help="Prepend verification issues as comments")

    # deserialize: ouml -> opp
    deser_parser = subparsers.add_parser("deserialize", help="Convert .ouml DSL to .opp file")
    deser_parser.add_argument("input_dsl", help="Path to input .ouml file")
    deser_parser.add_argument("-o", "--output", required=True, help="Path to output .opp file")
    deser_parser.add_argument("--template", help="Optional template .opp file to preserve project UUID/metadata")
    deser_parser.add_argument("--pharo-native", action="store_true", help="Finalize layout using headless OpenPonk")

    # inspect: print summary
    inspect_parser = subparsers.add_parser("inspect", help="Inspect .opp, .ouml, or 'live' model")
    inspect_parser.add_argument("input_file", help="Path to .opp/.ouml file or 'live'")

    # verify: run full ontological & antipattern check
    verify_parser = subparsers.add_parser("verify", help="Verify OntoUML rules & anti-patterns")
    verify_parser.add_argument("input_file", help="Path to .opp/.ouml file or 'live'")
    verify_parser.add_argument("--json", action="store_true", help="Output issues as JSON")
    verify_parser.add_argument("--strict", action="store_true", help="Exit with code 1 if any ERROR is found")

    # antipatterns: run 20+ anti-pattern scan
    ap_parser = subparsers.add_parser("antipatterns", help="Scan for all 20+ OntoUML anti-patterns")
    ap_parser.add_argument("input_file", help="Path to .opp/.ouml file or 'live'")
    ap_parser.add_argument("--json", action="store_true", help="Output anti-patterns as JSON")

    # mcp: launch stdio MCP server
    subparsers.add_parser("mcp", help="Run the OntoUML MCP JSON-RPC stdio server")

    args = parser.parse_args(argv)

    if args.command == "serialize":
        dsl_text = opp_to_dsl(args.input_opp, include_bounds=args.bounds, include_issues=args.issues)
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(dsl_text)
            print(f"Serialized {args.input_opp} -> {args.output}")
        else:
            print(dsl_text, end="")
        return 0

    if args.command == "deserialize":
        with open(args.input_dsl, "r", encoding="utf-8") as f:
            dsl_text = f.read()
        dsl_to_opp(
            dsl_text,
            args.output,
            template_opp_path=args.template,
            use_pharo_native=args.pharo_native,
        )
        print(f"Deserialized {args.input_dsl} -> {args.output}")
        return 0

    if args.command == "inspect":
        model = _load_model_from_arg(args.input_file)
        print(f"Model: {model.name} (UUID: {model.id})")
        print(f"Classes ({len(model.classes)}):")
        for c in model.classes:
            st = f"<{c.stereotype}>" if c.stereotype else ""
            print(f"  - {c.name} {st} (id={c.id})")
            for a in c.attributes:
                print(f"      + {a.name}: {a.type_name or 'String'} [{a.multiplicity_str()}]")
        print(f"Associations ({len(model.associations)}):")
        for a in model.associations:
            st = f"<{a.stereotype}>" if a.stereotype else ""
            s_name = a.source_end.class_name if a.source_end else "?"
            t_name = a.target_end.class_name if a.target_end else "?"
            tags = f" {a.tags}" if a.tags else ""
            print(f"  - {st} {s_name} -> {t_name}{tags}")
        print(f"Generalization Sets ({len(model.generalization_sets)}):")
        for gs in model.generalization_sets:
            print(
                f"  - {gs.name} on {gs.general_classifier}: {gs.generalizations} "
                f"(disjoint={gs.is_disjoint}, complete={gs.is_complete})"
            )
        return 0

    if args.command == "verify":
        model = _load_model_from_arg(args.input_file)
        issues = check_model(model)
        if args.json:
            print(json.dumps([_issue_to_dict(i) for i in issues], indent=2))
        else:
            print(f"Verification for '{model.name}': {len(issues)} issue(s)")
            for iss in issues:
                elems = f" [{', '.join(iss.affected_elements)}]" if iss.affected_elements else ""
                print(f"  [{iss.severity}] {iss.code}{elems}: {iss.message}")
        if args.strict and any(i.severity == "ERROR" for i in issues):
            return 1
        return 0

    if args.command == "antipatterns":
        model = _load_model_from_arg(args.input_file)
        issues = [i for i in check_model(model) if i.code in ALL_ANTIPATTERN_CODES]
        if args.json:
            print(json.dumps([_issue_to_dict(i) for i in issues], indent=2))
        else:
            print(f"Anti-patterns for '{model.name}': {len(issues)} found")
            for iss in issues:
                elems = f" [{', '.join(iss.affected_elements)}]" if iss.affected_elements else ""
                print(f"  [{iss.code}] {iss.title}{elems}: {iss.message}")
        return 0

    if args.command == "mcp":
        from .mcp_server import main as mcp_main

        mcp_main()
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
