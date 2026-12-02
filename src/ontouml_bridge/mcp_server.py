"""OntoUML MCP Server.

Provides a standard Model Context Protocol (MCP) stdio JSON-RPC 2.0 server
enabling LLM agents to:
1. Inspect, parse, and serialize OntoUML models (OUML DSL <-> .opp archives).
2. Live sync with a running OpenPonk GUI (status, model read, XMI load, class/
   association/generalization/GS authoring, update, deletion, layout, save,
   PNG export, Smalltalk eval).
3. Offline compilation and AST updates when OpenPonk is closed.
4. Verify models and detect all 20+ OntoUML anti-patterns and mereological axioms
   using Python static validation, OpenPonk native VerificationController, or
   both combined.
5. Access deep ontological knowledge via MCP prompts and reference tools.
"""

from __future__ import annotations

import json
import os
import re
import sys
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple

from .antipatterns import (
    ALL_ANTIPATTERN_CODES,
    OntoUMLIssue,
    OntoUMLValidator,
)
from .converter import ProjectConverter, code_to_opp, load_opp, opp_to_code
from .dsl import (
    dumps,
    loads,
    normalize_association_stereotype,
    normalize_class_stereotype,
)
from .live_client import (
    add_association as live_add_association,
    add_class as live_add_class,
    add_generalization as live_add_generalization,
    add_generalization_set as live_add_generalization_set,
    delete_element as live_delete_element,
    detect_antipatterns_live,
    evaluate_smalltalk as live_evaluate_smalltalk,
    export_live_png,
    get_default_port,
    get_live_model_dict,
    get_status as get_live_status,
    is_live_available,
    live_model_to_ontouml,
    load_xmi_into_live,
    save_project as live_save_project,
    trigger_layout as live_trigger_layout,
    update_class as live_update_class,
    verify_live,
)
from .model import (
    OntoUMLAssociation,
    OntoUMLAttribute,
    OntoUMLClass,
    OntoUMLEnd,
    OntoUMLGeneralizationSet,
    OntoUMLModel,
)
from .prompts import (
    get_antipattern_docs,
    get_ontouml_system_prompt,
    get_stereotype_docs,
    list_all_antipatterns,
    list_all_stereotypes,
)
from .ston_builder import _auto_layout
from .xmi_builder import build_xmi


def _gen_uuid() -> str:
    return str(uuid.uuid4())


def _parse_attr_spec(raw: Any) -> OntoUMLAttribute:
    """Parse 'name: Type [mult]' or 'name' or dict into an OntoUMLAttribute."""
    if isinstance(raw, dict):
        a_id = str(raw.get("id") or _gen_uuid())
        a_name = str(raw.get("name", ""))
        a_type = raw.get("type") or raw.get("type_name")
        if raw.get("multiplicity"):
            low, up = OntoUMLEnd.parse_multiplicity(str(raw["multiplicity"]))
        else:
            low = int(raw.get("lower", 1))
            raw_up = raw.get("upper", 1)
            up = -1 if str(raw_up) in ("*", "-1", "N", "n") else int(raw_up)
        return OntoUMLAttribute(id=a_id, name=a_name, type_name=a_type, lower=low, upper=up)

    text = str(raw).strip()
    low, up = 1, 1
    mult_match = re.search(r"\[([^\]]+)\]", text)
    if mult_match:
        low, up = OntoUMLEnd.parse_multiplicity(mult_match.group(1))
        text = (text[:mult_match.start()] + text[mult_match.end():]).strip()

    a_type: Optional[str] = None
    if ":" in text:
        lhs, rhs = text.split(":", 1)
        a_name = lhs.strip()
        a_type = rhs.strip() or None
    else:
        a_name = text
    return OntoUMLAttribute(id=_gen_uuid(), name=a_name, type_name=a_type, lower=low, upper=up)


_CANONICAL_AP_BY_LOWER: Dict[str, str] = {c.lower(): c for c in ALL_ANTIPATTERN_CODES}


def _normalize_openponk_code(raw_code: Optional[str]) -> str:
    """Normalize OpenPonk VerificationController rule identities to canonical codes."""
    if not raw_code:
        return "OpenPonkRule"
    code = str(raw_code).strip()
    low = code.lower()
    if low in _CANONICAL_AP_BY_LOWER:
        return _CANONICAL_AP_BY_LOWER[low]

    stripped = code
    for prefix in ("OPOntoUML", "OntoUML", "OP"):
        if stripped.startswith(prefix) and len(stripped) > len(prefix):
            stripped = stripped[len(prefix):]
            break
    for suffix in ("AntipatternRule", "AntiPatternRule", "VerificationRule", "Rule"):
        if stripped.endswith(suffix) and len(stripped) > len(suffix):
            stripped = stripped[:-len(suffix)]
            break

    s_low = stripped.lower()
    if s_low in _CANONICAL_AP_BY_LOWER:
        return _CANONICAL_AP_BY_LOWER[s_low]
    return stripped or code


def _normalize_severity(raw_sev: Optional[str]) -> str:
    s = str(raw_sev or "WARNING").strip().lstrip("#").upper()
    if s in ("ERROR", "ERR", "CRITICAL"):
        return "ERROR"
    if s in ("INFO", "INFORMATION", "HINT"):
        return "INFO"
    return "WARNING"


def _merge_issues(
    py_issues: Optional[List[OntoUMLIssue]],
    op_issues: Optional[List[Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    """Merge and deduplicate Python and OpenPonk diagnostic issues."""
    merged: List[Dict[str, Any]] = []

    if py_issues:
        for iss in py_issues:
            merged.append({
                "source": "Python",
                "severity": _normalize_severity(iss.severity),
                "code": iss.code,
                "title": iss.title,
                "message": iss.message,
                "affected_elements": list(iss.affected_elements),
                "suggestion": iss.suggestion,
                "documentation_url": "",
            })

    if op_issues:
        for raw in op_issues:
            norm_code = _normalize_openponk_code(raw.get("code"))
            sev = _normalize_severity(raw.get("severity"))
            elem = raw.get("element")
            elem_str = str(elem).strip() if elem else ""
            msg = str(raw.get("message") or "").strip()
            doc_url = str(raw.get("documentationUrl") or "").strip()

            matched_idx: Optional[int] = None
            elem_lower = elem_str.lower()
            for idx, existing in enumerate(merged):
                if existing["code"].lower() != norm_code.lower():
                    continue
                ex_elems = {e.strip().lower() for e in existing["affected_elements"] if e}
                if (
                    (elem_lower and elem_lower in ex_elems)
                    or (not elem_lower and not ex_elems)
                    or (elem_lower.startswith("an opuml") and any(f"'{ex}'" in elem_lower for ex in ex_elems))
                ):
                    matched_idx = idx
                    break

            if matched_idx is not None:
                existing = merged[matched_idx]
                if "OpenPonk" not in existing["source"]:
                    existing["source"] = f"{existing['source']}+OpenPonk"
                if doc_url and not existing["documentation_url"]:
                    existing["documentation_url"] = doc_url
            else:
                merged.append({
                    "source": "OpenPonk",
                    "severity": sev,
                    "code": norm_code,
                    "title": norm_code,
                    "message": msg,
                    "affected_elements": [elem_str] if elem_str else [],
                    "suggestion": "",
                    "documentation_url": doc_url,
                })

    return merged


def _load_model_for_ref(
    model_ref: Optional[str],
    server: Optional["OntoUMLMCPServer"] = None,
) -> OntoUMLModel:
    if server is not None:
        return server.get_or_load_model(model_ref)
    if not model_ref or model_ref == "live":
        if not is_live_available():
            raise ConnectionError(
                f"OpenPonk live instance is not reachable on port {get_default_port()}."
            )
        return live_model_to_ontouml(get_live_model_dict())
    if os.path.exists(model_ref):
        if model_ref.endswith(".opp"):
            return load_opp(model_ref)
        with open(model_ref, "r", encoding="utf-8") as f:
            return loads(f.read())
    if "package " in model_ref:
        return loads(model_ref)
    raise FileNotFoundError(f"Model file or DSL target not found: {model_ref}")


def _resolve_validation_engine(model_ref: Optional[str], engine: str) -> Tuple[str, bool]:
    eng = (engine or "auto").strip().lower()
    if eng not in ("auto", "python", "openponk", "combined"):
        raise ValueError(f"Invalid engine '{engine}'. Must be one of: auto, python, openponk, combined.")

    is_live_target = model_ref in (None, "", "live")
    if eng == "auto":
        if is_live_target and is_live_available():
            return "combined", is_live_target
        return "python", is_live_target

    if eng in ("openponk", "combined") and not is_live_target:
        raise ValueError(
            f"Engine '{eng}' requires live OpenPonk ('live' target), got '{model_ref}'."
        )
    return eng, is_live_target


def run_verification(
    model_code_or_path: Optional[str] = "live",
    engine: str = "auto",
    highlight: bool = False,
    server: Optional["OntoUMLMCPServer"] = None,
    antipatterns_only: bool = False,
) -> Dict[str, Any]:
    """Run OntoUML verification or anti-pattern detection across Python/OpenPonk engines."""
    resolved_engine, is_live_target = _resolve_validation_engine(model_code_or_path, engine)

    if is_live_target and not is_live_available():
        raise ConnectionError(
            f"OpenPonk live instance is not reachable on port {get_default_port()}."
        )

    py_issues: Optional[List[OntoUMLIssue]] = None
    op_issues: Optional[List[Dict[str, Any]]] = None
    model: Optional[OntoUMLModel] = None
    ap_set: Set[str] = set(ALL_ANTIPATTERN_CODES)

    if resolved_engine in ("python", "combined"):
        model = _load_model_for_ref(model_code_or_path, server=server)
        raw_py = OntoUMLValidator(model).validate()
        if antipatterns_only:
            py_issues = [i for i in raw_py if i.code in ap_set]
        else:
            py_issues = raw_py

    if resolved_engine in ("openponk", "combined"):
        live_res = (
            detect_antipatterns_live(highlight=highlight)
            if antipatterns_only
            else verify_live(highlight=highlight)
        )
        op_issues = list(live_res.get("issues", []))
        if model is None:
            try:
                model = _load_model_for_ref("live", server=server)
            except Exception:
                model = None

    merged = _merge_issues(py_issues, op_issues)
    source_desc = "Live OpenPonk Window" if is_live_target else str(model_code_or_path)
    return {
        "model_name": model.name if model else "LiveModel",
        "target": source_desc,
        "engine": resolved_engine,
        "classes_count": len(model.classes) if model else None,
        "associations_count": len(model.associations) if model else None,
        "issues": merged,
    }


def _mcp_tool_ok(req_id: Any, text: str) -> Dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "result": {"content": [{"type": "text", "text": text}]},
    }


def _mcp_tool_error(req_id: Any, text: str) -> Dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "result": {
            "content": [{"type": "text", "text": text}],
            "isError": True,
        },
    }


def _jsonrpc_error(req_id: Any, code: int, message: str) -> Dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": code, "message": message},
    }


class OntoUMLMCPServer:
    """Standard Model Context Protocol (MCP) Server using stdio JSON-RPC 2.0."""

    def __init__(self) -> None:
        self.active_models: Dict[str, OntoUMLModel] = {}

    def get_or_load_model(self, model_id_or_path: Optional[str] = None) -> OntoUMLModel:
        if not model_id_or_path or model_id_or_path == "live":
            if is_live_available():
                m_dict = get_live_model_dict()
                model = live_model_to_ontouml(m_dict)
                self.active_models["live"] = model
                return model
            if model_id_or_path == "live":
                raise ConnectionError(
                    f"OpenPonk live instance is not reachable on port {get_default_port()}."
                )
            raise ValueError("No model specified and OpenPonk live instance is not reachable.")

        if model_id_or_path in self.active_models:
            return self.active_models[model_id_or_path]

        if os.path.exists(model_id_or_path):
            if model_id_or_path.endswith(".opp"):
                model, _ = ProjectConverter.opp_to_model(model_id_or_path)
            else:
                with open(model_id_or_path, "r", encoding="utf-8") as f:
                    model = loads(f.read())
            self._cache_model(model_id_or_path, model)
            return model

        if "package " in model_id_or_path:
            model = loads(model_id_or_path)
            self._cache_model(model_id_or_path, model)
            return model

        pkg_name = (
            os.path.splitext(os.path.basename(model_id_or_path))[0]
            if ("." in model_id_or_path or "/" in model_id_or_path or os.path.sep in model_id_or_path)
            else model_id_or_path
        )
        model = OntoUMLModel(id=_gen_uuid(), name=pkg_name)
        self._cache_model(model_id_or_path, model)
        return model

    def _cache_model(self, ref: str, model: OntoUMLModel) -> None:
        self.active_models[ref] = model
        if model.id:
            self.active_models[model.id] = model
        if model.name:
            self.active_models[model.name] = model

    def _persist_model_if_file(
        self, model: OntoUMLModel, model_ref: Optional[str]
    ) -> Optional[str]:
        """Persist model to file if model_ref specifies a file path."""
        if not model_ref or model_ref == "live":
            return None
        is_file_target = (
            model_ref.endswith((".opp", ".ouml", ".txt"))
            or os.path.sep in model_ref
            or "/" in model_ref
            or os.path.exists(model_ref)
        )
        if not is_file_target:
            return None
        parent_dir = os.path.dirname(os.path.abspath(model_ref))
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        if model_ref.endswith(".opp"):
            ProjectConverter.model_to_opp(model, model_ref)
        else:
            with open(model_ref, "w", encoding="utf-8") as f:
                f.write(dumps(model))
        return os.path.abspath(model_ref)

    def _resolve_target_mode(
        self, model_ref: Optional[str], live_flag: Optional[bool]
    ) -> Tuple[bool, bool]:
        """Return (use_live, use_offline) for editing tools."""
        live_active = is_live_available()
        if live_flag is True and not live_active:
            raise ConnectionError(
                f"OpenPonk live instance is not reachable on port {get_default_port()}."
            )
        if model_ref == "live" and not live_active:
            raise ConnectionError(
                f"OpenPonk live instance is not reachable on port {get_default_port()}."
            )
        should_use_live = (live_flag is True) or (
            live_flag is None and (model_ref in (None, "", "live") or live_active)
        )
        use_live = bool(should_use_live and live_active)
        use_offline = bool(model_ref and model_ref != "live")
        if live_flag is False and not use_offline:
            raise ValueError("Offline mode requested (live=False), but no 'model_code_or_path' was provided.")
        if not use_live and not use_offline:
            raise ConnectionError(
                "OpenPonk live instance is not running and no offline 'model_code_or_path' was specified."
            )
        return use_live, use_offline

    def handle_initialize(self, req_id: Any, params: Dict[str, Any]) -> Dict[str, Any]:
        client_proto = params.get("protocolVersion", "2024-11-05")
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": client_proto,
                "capabilities": {
                    "experimental": {},
                    "prompts": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                    "tools": {"listChanged": False},
                },
                "serverInfo": {
                    "name": "ontouml-mcp",
                    "version": "2.0.0",
                },
            },
        }

    def handle_tools_list(self, req_id: Any) -> Dict[str, Any]:
        tools = [
            {
                "name": "get_live_status",
                "description": (
                    "Check whether the OpenPonk GUI application is running and ready for live diagram operations."
                ),
                "inputSchema": {"type": "object", "properties": {}},
            },
            {
                "name": "get_live_model",
                "description": (
                    "Fetch the active model, classes, generalizations, generalization sets, associations, "
                    "and notes from the running OpenPonk window."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "format": {
                            "type": "string",
                            "enum": ["dsl", "json"],
                            "description": "Output format: 'dsl' (OUML DSL) or 'json'.",
                            "default": "dsl",
                        }
                    },
                },
            },
            {
                "name": "load_into_live",
                "description": (
                    "Compile an OUML DSL string, .ouml file, or .opp file to XMI and load it into the "
                    "running OpenPonk GUI, replacing the active diagram model."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "code_or_path": {
                            "type": "string",
                            "description": "OUML DSL string, path to .ouml file, or path to .opp project file.",
                        },
                        "name": {
                            "type": "string",
                            "description": "Optional model name override.",
                        },
                        "layout": {
                            "type": "boolean",
                            "description": "Whether to auto-layout elements after loading (default True).",
                            "default": True,
                        },
                    },
                    "required": ["code_or_path"],
                },
            },
            {
                "name": "layout_live_diagram",
                "description": (
                    "Trigger OpenPonk's default auto-layouter to rearrange classes and relations on the active canvas."
                ),
                "inputSchema": {"type": "object", "properties": {}},
            },
            {
                "name": "save_live_project",
                "description": "Save the currently open project in the running OpenPonk GUI to disk.",
                "inputSchema": {"type": "object", "properties": {}},
            },
            {
                "name": "export_live_preview",
                "description": "Export the active OpenPonk diagram canvas as a PNG image file.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "output_path": {
                            "type": "string",
                            "description": "Output PNG file path.",
                        },
                        "zoom": {
                            "type": "number",
                            "description": "Optional zoom factor (default 1.0).",
                            "default": 1.0,
                        },
                    },
                    "required": ["output_path"],
                },
            },
            {
                "name": "openponk_eval",
                "description": "Evaluate a Smalltalk expression inside the running OpenPonk Pharo runtime.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "expression": {
                            "type": "string",
                            "description": "Smalltalk code to evaluate.",
                        }
                    },
                    "required": ["expression"],
                },
            },
            {
                "name": "serialize_project",
                "description": "Serialize an OpenPonk .opp project archive into OUML DSL code.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "opp_path": {
                            "type": "string",
                            "description": "Path to the input .opp project file.",
                        },
                        "include_layout": {
                            "type": "boolean",
                            "description": "Include diagram bounds coordinates.",
                            "default": True,
                        },
                        "include_issues": {
                            "type": "boolean",
                            "description": "Prepend detected validation/anti-pattern issues as comments.",
                            "default": True,
                        },
                    },
                    "required": ["opp_path"],
                },
            },
            {
                "name": "deserialize_project",
                "description": "Compile OUML DSL code into an OpenPonk .opp project archive.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "code": {
                            "type": "string",
                            "description": "OUML DSL code representing the OntoUML model.",
                        },
                        "output_opp_path": {
                            "type": "string",
                            "description": "Path where the output .opp file will be written.",
                        },
                        "template_opp_path": {
                            "type": "string",
                            "description": "Optional template .opp file to preserve project metadata.",
                        },
                        "use_pharo_native": {
                            "type": "boolean",
                            "description": "Optionally finalize STON diagram layout using headless Pharo.",
                            "default": False,
                        },
                    },
                    "required": ["code", "output_opp_path"],
                },
            },
            {
                "name": "add_class",
                "description": (
                    "Add a new class with an OntoUML stereotype (live OpenPonk canvas and/or offline model). "
                    "Phase requires 'extends' and advises grouping sibling Phases via 'add_generalization_set'. "
                    "Non-sortals (Category, Mixin, RoleMixin, PhaseMixin) automatically enforce is_abstract=True."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Class name (e.g. 'Driver')."},
                        "stereotype": {
                            "type": "string",
                            "description": "OntoUML stereotype.",
                            "enum": [
                                "Kind", "SubKind", "Phase", "Role", "Collective", "Quantity",
                                "Relator", "Quality", "Mode", "Category", "PhaseMixin",
                                "RoleMixin", "Mixin", "Datatype", "DataType",
                            ],
                        },
                        "extends": {
                            "type": "string",
                            "description": "Parent classifier name (required for Phase; recommended for SubKind/Role).",
                        },
                        "is_abstract": {
                            "type": "boolean",
                            "description": "Whether the class is abstract (forced True for non-sortals).",
                            "default": False,
                        },
                        "attributes": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of attributes ('name' or 'name: Type [mult]').",
                        },
                        "x": {"type": "number", "description": "Optional X-coordinate on canvas."},
                        "y": {"type": "number", "description": "Optional Y-coordinate on canvas."},
                        "width": {"type": "number", "description": "Width in pixels.", "default": 100},
                        "height": {"type": "number", "description": "Height in pixels.", "default": 60},
                        "auto_layout": {
                            "type": "boolean",
                            "description": "Run OpenPonk layouter after adding the class.",
                            "default": False,
                        },
                        "model_code_or_path": {
                            "type": "string",
                            "description": "Optional .opp/.ouml path, OUML code, or 'live'.",
                        },
                        "live": {
                            "type": "boolean",
                            "description": "Explicitly enable or disable live OpenPonk injection.",
                        },
                    },
                    "required": ["name", "stereotype"],
                },
            },
            {
                "name": "update_class",
                "description": (
                    "Update an existing class's stereotype, abstractness, or attributes "
                    "(live OpenPonk canvas and/or offline model)."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Existing class name or ID."},
                        "stereotype": {
                            "type": "string",
                            "description": "New OntoUML stereotype.",
                        },
                        "is_abstract": {
                            "type": "boolean",
                            "description": "New abstractness flag.",
                        },
                        "attributes": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Attributes to append or replace ('name' or 'name: Type').",
                        },
                        "replace_attributes": {
                            "type": "boolean",
                            "description": "Replace all attributes instead of appending (default False).",
                            "default": False,
                        },
                        "model_code_or_path": {
                            "type": "string",
                            "description": "Optional .opp/.ouml path, OUML code, or 'live'.",
                        },
                        "live": {
                            "type": "boolean",
                            "description": "Explicitly enable or disable live OpenPonk update.",
                        },
                    },
                    "required": ["name"],
                },
            },
            {
                "name": "add_association",
                "description": (
                    "Add an OntoUML association between two classes with multiplicities, roles, "
                    "aggregation kinds, and modal tags (live OpenPonk canvas and/or offline model)."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "stereotype": {
                            "type": "string",
                            "enum": [
                                "ComponentOf", "MemberOf", "SubCollectionOf", "SubQuantityOf",
                                "Containment", "Mediation", "Characterization", "DomainFormal",
                                "Formal", "Material", "Derivation", "Comparative",
                                "ExternalDependence",
                            ],
                            "description": "Association stereotype.",
                        },
                        "from_class": {"type": "string", "description": "Source class name."},
                        "to_class": {"type": "string", "description": "Target class name."},
                        "from_multiplicity": {"type": "string", "default": "1"},
                        "from_role": {"type": "string"},
                        "from_aggregation": {
                            "type": "string",
                            "enum": ["none", "shared", "composite"],
                            "default": "none",
                        },
                        "to_multiplicity": {"type": "string", "default": "1"},
                        "to_role": {"type": "string"},
                        "to_aggregation": {
                            "type": "string",
                            "enum": ["none", "shared", "composite"],
                            "default": "none",
                        },
                        "essential": {"type": "boolean", "default": False},
                        "inseparable": {"type": "boolean", "default": False},
                        "immutable_part": {"type": "boolean", "default": False},
                        "immutable_whole": {"type": "boolean", "default": False},
                        "name": {"type": "string", "description": "Optional association name."},
                        "model_code_or_path": {
                            "type": "string",
                            "description": "Optional .opp/.ouml path, OUML code, or 'live'.",
                        },
                        "live": {
                            "type": "boolean",
                            "description": "Explicitly enable or disable live OpenPonk injection.",
                        },
                    },
                    "required": ["stereotype", "from_class", "to_class"],
                },
            },
            {
                "name": "add_generalization",
                "description": (
                    "Add an inheritance/generalization arrow from a specific (child) class to a "
                    "general (parent) class (live OpenPonk canvas and/or offline model)."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "specific": {"type": "string", "description": "Child/specific class name."},
                        "general": {"type": "string", "description": "Parent/general class name."},
                        "model_code_or_path": {
                            "type": "string",
                            "description": "Optional .opp/.ouml path, OUML code, or 'live'.",
                        },
                        "live": {
                            "type": "boolean",
                            "description": "Explicitly enable or disable live OpenPonk injection.",
                        },
                    },
                    "required": ["specific", "general"],
                },
            },
            {
                "name": "add_generalization_set",
                "description": (
                    "Create or update an OntoUML Generalization Set grouping sibling subtypes "
                    "(e.g. Phase partition with {disjoint, complete} constraints) live or offline."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "default": "GS"},
                        "general_classifier": {
                            "type": "string",
                            "description": "Superclass / general classifier name.",
                        },
                        "specific_classifiers": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of sibling subclass names (at least 2 for a partition).",
                        },
                        "is_disjoint": {"type": "boolean", "default": True},
                        "is_complete": {"type": "boolean", "default": True},
                        "model_code_or_path": {
                            "type": "string",
                            "description": "Optional .opp/.ouml path, OUML code, or 'live'.",
                        },
                        "live": {
                            "type": "boolean",
                            "description": "Explicitly enable or disable live OpenPonk injection.",
                        },
                    },
                    "required": ["general_classifier", "specific_classifiers"],
                },
            },
            {
                "name": "remove_element",
                "description": (
                    "Remove a class, association, generalization, or generalization set by name or ID "
                    "(live OpenPonk canvas and/or offline model)."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Element name to remove."},
                        "element_id": {"type": "string", "description": "Element UUID/ID to remove."},
                        "kind": {
                            "type": "string",
                            "enum": ["class", "association", "generalization", "generalization_set"],
                            "description": "Optional element kind filter.",
                        },
                        "specific": {
                            "type": "string",
                            "description": "For kind='generalization', specific class name.",
                        },
                        "general": {
                            "type": "string",
                            "description": "For kind='generalization', general class name.",
                        },
                        "model_code_or_path": {
                            "type": "string",
                            "description": "Optional .opp/.ouml path, OUML code, or 'live'.",
                        },
                        "live": {
                            "type": "boolean",
                            "description": "Explicitly enable or disable live deletion.",
                        },
                    },
                },
            },
            {
                "name": "verify_model",
                "description": (
                    "Run full OntoUML ontological rule validation and anti-pattern checks on a live "
                    "OpenPonk diagram or offline .opp/.ouml/OUML model."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "model_code_or_path": {
                            "type": "string",
                            "description": "Path to .opp/.ouml file, OUML DSL string, or 'live'.",
                            "default": "live",
                        },
                        "engine": {
                            "type": "string",
                            "enum": ["auto", "python", "openponk", "combined"],
                            "description": "Validation engine ('auto' uses combined when live, else python).",
                            "default": "auto",
                        },
                        "highlight": {
                            "type": "boolean",
                            "description": "Highlight affected elements in the live OpenPonk diagram.",
                            "default": False,
                        },
                    },
                },
            },
            {
                "name": "detect_antipatterns",
                "description": (
                    "Scan a model for all 20 official OntoUML anti-patterns "
                    "(BinOver, DecInt, DepPhase, FreeRole, GSRig, HetColl, HomoFunc, ImpAbs, "
                    "MixIden, MixRig, MultDep, PartOver, RelComp, RelOver, RelRig, RelSpec, "
                    "RepRel, UndefFormal, UndefPhase, WholeOver) plus MereologicalCycle and "
                    "MereologicalReflexivity."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "model_code_or_path": {
                            "type": "string",
                            "description": "Path to .opp/.ouml file, OUML DSL string, or 'live'.",
                            "default": "live",
                        },
                        "engine": {
                            "type": "string",
                            "enum": ["auto", "python", "openponk", "combined"],
                            "description": "Validation engine ('auto' uses combined when live, else python).",
                            "default": "auto",
                        },
                        "highlight": {
                            "type": "boolean",
                            "description": "Highlight anti-pattern elements in the live OpenPonk diagram.",
                            "default": False,
                        },
                    },
                },
            },
            {
                "name": "get_stereotype_info",
                "description": "Return detailed rules, rigidity, identity behavior, and examples for an OntoUML stereotype.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "stereotype": {
                            "type": "string",
                            "description": "Stereotype name (e.g. 'Kind', 'Role', 'Relator', 'ComponentOf').",
                        }
                    },
                    "required": ["stereotype"],
                },
            },
            {
                "name": "list_stereotypes",
                "description": "List all OntoUML class and association stereotypes with their ontological metadata.",
                "inputSchema": {"type": "object", "properties": {}},
            },
            {
                "name": "get_antipattern_info",
                "description": "Return detailed symptom, risk, detection criteria, and refactoring solutions for an OntoUML anti-pattern.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "code": {
                            "type": "string",
                            "description": "Anti-pattern code (e.g. 'DepPhase', 'RelRig', 'BinOver', 'WholeOver', 'MereologicalCycle').",
                        }
                    },
                    "required": ["code"],
                },
            },
            {
                "name": "list_antipatterns",
                "description": "List all 20 official OntoUML anti-patterns plus mereological structural axioms.",
                "inputSchema": {"type": "object", "properties": {}},
            },
        ]
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools}}

    def handle_tool_call(
        self, req_id: Any, name: str, args: Dict[str, Any]
    ) -> Dict[str, Any]:
        try:
            if name == "get_live_status":
                if not is_live_available():
                    return _mcp_tool_ok(
                        req_id,
                        "OpenPonk Live Sync is OFFLINE (OpenPonk GUI is not running or LiveSync is disabled).\n"
                        "Offline .opp and .ouml workflows remain available.",
                    )
                st = get_live_status()
                return _mcp_tool_ok(
                    req_id,
                    "OpenPonk Live Sync is ONLINE!\n"
                    f"• Project: {st.get('projectName', 'None')}\n"
                    f"• Model: {st.get('modelName', 'None')} ({st.get('elementsCount', 0)} packaged elements)\n"
                    f"• Diagram: Active ({st.get('diagramShapesCount', 0)} shapes rendered on canvas)\n"
                    f"• Port: {st.get('port', get_default_port())}",
                )

            elif name == "get_live_model":
                if not is_live_available():
                    raise ConnectionError("OpenPonk live instance is not running.")
                fmt = args.get("format", "dsl")
                m_dict = get_live_model_dict()
                if fmt == "json":
                    return _mcp_tool_ok(req_id, json.dumps(m_dict, indent=2))
                model = live_model_to_ontouml(m_dict)
                return _mcp_tool_ok(req_id, dumps(model))

            elif name == "load_into_live":
                if not is_live_available():
                    raise ConnectionError("OpenPonk live instance is not running.")
                code_or_path = args["code_or_path"]
                override_name = args.get("name")
                layout = bool(args.get("layout", True))

                if os.path.isfile(code_or_path):
                    if code_or_path.endswith(".opp"):
                        model = load_opp(code_or_path)
                    else:
                        with open(code_or_path, "r", encoding="utf-8") as f:
                            model = loads(f.read())
                else:
                    model = loads(code_or_path)

                xmi_str = build_xmi(model, pretty=False)
                res = load_xmi_into_live(
                    xmi_str,
                    name=override_name or model.name,
                    layout=layout,
                )
                self.active_models.pop("live", None)
                return _mcp_tool_ok(
                    req_id,
                    f"Loaded model '{res.get('modelName', model.name)}' into live OpenPonk "
                    f"({res.get('elementsCount', len(model.classes))} elements, "
                    f"{res.get('diagramShapesCount', 0)} diagram shapes, layout={layout}).",
                )

            elif name == "layout_live_diagram":
                if not is_live_available():
                    raise ConnectionError("OpenPonk live instance is not running.")
                live_trigger_layout()
                return _mcp_tool_ok(
                    req_id,
                    "OpenPonk layouter executed: diagram shapes rearranged on active canvas.",
                )

            elif name == "save_live_project":
                if not is_live_available():
                    raise ConnectionError("OpenPonk live instance is not running.")
                live_save_project()
                return _mcp_tool_ok(req_id, "Project saved to disk by OpenPonk.")

            elif name == "export_live_preview":
                if not is_live_available():
                    raise ConnectionError("OpenPonk live instance is not running.")
                output_path = args["output_path"]
                zoom = float(args.get("zoom", 1.0))
                res = export_live_png(output_path, zoom=zoom)
                saved = res.get("path", output_path)
                return _mcp_tool_ok(req_id, f"Exported live OpenPonk diagram PNG to '{saved}'.")

            elif name == "openponk_eval":
                if not is_live_available():
                    raise ConnectionError("OpenPonk live instance is not running.")
                expr = args["expression"]
                res = live_evaluate_smalltalk(expr)
                return _mcp_tool_ok(req_id, f"Result: {res.get('result')}")

            elif name == "serialize_project":
                opp_path = args["opp_path"]
                include_layout = bool(args.get("include_layout", True))
                include_issues = bool(args.get("include_issues", True))
                code = opp_to_code(
                    opp_path,
                    include_layout=include_layout,
                    include_issues=include_issues,
                )
                return _mcp_tool_ok(req_id, code)

            elif name == "deserialize_project":
                code = args["code"]
                output_path = args["output_opp_path"]
                template_path = args.get("template_opp_path")
                use_pharo_native = bool(args.get("use_pharo_native", False))
                model = code_to_opp(
                    code,
                    output_path,
                    template_opp_path=template_path,
                    use_pharo_native=use_pharo_native,
                )
                return _mcp_tool_ok(
                    req_id,
                    f"Successfully compiled OUML into '{output_path}' "
                    f"({len(model.classes)} classes, {len(model.associations)} associations).",
                )

            elif name == "add_class":
                c_name = args["name"]
                st = normalize_class_stereotype(args["stereotype"]) or args["stereotype"]
                extends = args.get("extends")
                is_abs = bool(args.get("is_abstract", False))
                attrs = args.get("attributes") or []
                x = args.get("x")
                y = args.get("y")
                w = float(args.get("width", 100.0))
                h = float(args.get("height", 60.0))
                auto_layout = bool(args.get("auto_layout", False))
                model_ref = args.get("model_code_or_path")
                live_flag = args.get("live")

                advisories: List[str] = []
                st_lower = (st or "").strip().lower()
                if st_lower == "phase":
                    if not extends:
                        raise ValueError(
                            f"OntoUML Rule Violation: Phase '{c_name}' MUST specify a parent classifier "
                            f"via 'extends' (e.g. extends='Person')."
                        )
                    advisories.append(
                        f"[OntoUML Rule: Phase Partitioning] Phase '{c_name}' specializes '{extends}'. "
                        f"Phases must belong to a {{disjoint, complete}} Generalization Set with >= 2 sibling "
                        f"phases via 'add_generalization_set'."
                    )
                elif st_lower in ("category", "mixin", "rolemixin", "phasemixin"):
                    if not is_abs:
                        is_abs = True
                        advisories.append(
                            f"[OntoUML Rule Enforced] Non-sortal '{c_name}' <<{st}>> set to is_abstract=True."
                        )
                elif st_lower == "role":
                    advisories.append(
                        f"[OntoUML Advisory: Role] '{c_name}' is a relational Role; ensure it connects to "
                        f"a Relator via Mediation (min multiplicity >= 1) or inherits one."
                    )
                elif st_lower == "datatype":
                    advisories.append(
                        f"[OntoUML Info] '{c_name}' is a Datatype (value type without identity)."
                    )

                use_live, use_offline = self._resolve_target_mode(model_ref, live_flag)

                live_res: Optional[Dict[str, Any]] = None
                if use_live:
                    live_res = live_add_class(
                        name=c_name,
                        stereotype=st,
                        extends=extends,
                        is_abstract=is_abs,
                        attributes=attrs,
                        x=x,
                        y=y,
                        width=w,
                        height=h,
                        auto_layout=auto_layout,
                    )

                updated_code: Optional[str] = None
                saved_path: Optional[str] = None
                if use_offline:
                    model = self.get_or_load_model(model_ref)
                    bounds = (
                        (float(x), float(y), w, h)
                        if (x is not None and y is not None)
                        else None
                    )
                    new_cls = OntoUMLClass(
                        id=_gen_uuid(),
                        name=c_name,
                        stereotype=st,
                        is_abstract=is_abs,
                        attributes=[_parse_attr_spec(a) for a in attrs],
                        generalizations=[extends] if extends else [],
                        bounds=bounds,
                        uml_type="DataType" if st_lower == "datatype" else "Class",
                    )
                    model.classes.append(new_cls)
                    if not new_cls.bounds:
                        new_cls.bounds = _auto_layout(model).get(new_cls.id)
                    model.build_indexes()
                    saved_path = self._persist_model_if_file(model, model_ref)
                    updated_code = dumps(model)

                parts: List[str] = []
                if live_res:
                    msg = f"[LIVE] Injected class '{c_name}' <<{st}>> into OpenPonk."
                    if live_res.get("rendered"):
                        msg += " Diagram shape instantiated on canvas."
                    parts.append(msg)
                if updated_code:
                    parts.append(f"Added class '{c_name}' <<{st}>> (offline).")
                    if saved_path:
                        parts.append(f"Saved model to '{saved_path}'.")
                if advisories:
                    parts.extend(advisories)
                if updated_code:
                    parts.append(f"\nUpdated OUML code:\n```\n{updated_code}\n```")
                return _mcp_tool_ok(req_id, "\n".join(parts))

            elif name == "update_class":
                c_name = args["name"]
                raw_st = args.get("stereotype")
                st = (
                    (normalize_class_stereotype(raw_st) or raw_st)
                    if raw_st is not None
                    else None
                )
                is_abs = args.get("is_abstract")
                attrs = args.get("attributes")
                replace_attrs = bool(args.get("replace_attributes", False))
                model_ref = args.get("model_code_or_path")
                live_flag = args.get("live")

                use_live, use_offline = self._resolve_target_mode(model_ref, live_flag)

                live_res: Optional[Dict[str, Any]] = None
                if use_live:
                    live_res = live_update_class(
                        name=c_name,
                        stereotype=st,
                        is_abstract=is_abs,
                        attributes=attrs,
                        replace_attributes=replace_attrs,
                    )

                updated_code: Optional[str] = None
                saved_path: Optional[str] = None
                if use_offline:
                    model = self.get_or_load_model(model_ref)
                    cls = model.get_class(c_name)
                    if cls is None:
                        raise ValueError(f"Class '{c_name}' not found in model.")
                    if st is not None:
                        cls.stereotype = st
                        cls.uml_type = "DataType" if st.strip().lower() == "datatype" else "Class"
                    if is_abs is not None:
                        cls.is_abstract = bool(is_abs)
                    if attrs is not None:
                        parsed_attrs = [_parse_attr_spec(a) for a in attrs]
                        if replace_attrs:
                            cls.attributes = parsed_attrs
                        else:
                            cls.attributes.extend(parsed_attrs)
                    model.build_indexes()
                    saved_path = self._persist_model_if_file(model, model_ref)
                    updated_code = dumps(model)

                parts: List[str] = []
                if live_res:
                    parts.append(f"[LIVE] Updated class '{c_name}' in OpenPonk.")
                if updated_code:
                    parts.append(f"Updated class '{c_name}' (offline).")
                    if saved_path:
                        parts.append(f"Saved model to '{saved_path}'.")
                    parts.append(f"\nUpdated OUML code:\n```\n{updated_code}\n```")
                return _mcp_tool_ok(req_id, "\n".join(parts))

            elif name == "add_association":
                st = normalize_association_stereotype(args["stereotype"]) or args["stereotype"]
                from_cls = args["from_class"]
                to_cls = args["to_class"]
                s_mult = str(args.get("from_multiplicity", "1"))
                t_mult = str(args.get("to_multiplicity", "1"))
                from_role = args.get("from_role")
                to_role = args.get("to_role")
                from_agg = args.get("from_aggregation", "none")
                to_agg = args.get("to_aggregation", "none")
                essential = bool(args.get("essential", False))
                inseparable = bool(args.get("inseparable", False))
                immutable_part = bool(args.get("immutable_part", False))
                immutable_whole = bool(args.get("immutable_whole", False))
                assoc_name = args.get("name")
                model_ref = args.get("model_code_or_path")
                live_flag = args.get("live")

                use_live, use_offline = self._resolve_target_mode(model_ref, live_flag)

                live_res: Optional[Dict[str, Any]] = None
                if use_live:
                    live_res = live_add_association(
                        from_class=from_cls,
                        to_class=to_cls,
                        stereotype=st,
                        from_mult=s_mult,
                        to_mult=t_mult,
                        from_role=from_role,
                        to_role=to_role,
                        from_aggregation=from_agg,
                        to_aggregation=to_agg,
                        essential=essential,
                        inseparable=inseparable,
                        immutable_part=immutable_part,
                        immutable_whole=immutable_whole,
                        name=assoc_name,
                    )

                updated_code: Optional[str] = None
                saved_path: Optional[str] = None
                if use_offline:
                    model = self.get_or_load_model(model_ref)
                    s_low, s_up = OntoUMLEnd.parse_multiplicity(s_mult)
                    t_low, t_up = OntoUMLEnd.parse_multiplicity(t_mult)
                    tags: Dict[str, Any] = {}
                    if essential:
                        tags["essential"] = True
                    if inseparable:
                        tags["inseparable"] = True
                    if immutable_part:
                        tags["immutablePart"] = True
                    if immutable_whole:
                        tags["immutableWhole"] = True
                    src_resolved = model.get_class(from_cls)
                    tgt_resolved = model.get_class(to_cls)
                    assoc = OntoUMLAssociation(
                        id=_gen_uuid(),
                        name=assoc_name,
                        stereotype=st,
                        source_end=OntoUMLEnd(
                            id=_gen_uuid(),
                            name=from_role,
                            class_id=src_resolved.id if src_resolved else "",
                            class_name=from_cls,
                            lower=s_low,
                            upper=s_up,
                            multiplicity=s_mult,
                            aggregation=from_agg,
                        ),
                        target_end=OntoUMLEnd(
                            id=_gen_uuid(),
                            name=to_role,
                            class_id=tgt_resolved.id if tgt_resolved else "",
                            class_name=to_cls,
                            lower=t_low,
                            upper=t_up,
                            multiplicity=t_mult,
                            aggregation=to_agg,
                        ),
                        tags=tags,
                    )
                    model.associations.append(assoc)
                    saved_path = self._persist_model_if_file(model, model_ref)
                    updated_code = dumps(model)

                active_tags = [
                    label
                    for flag, label in (
                        (essential, "essential"),
                        (inseparable, "inseparable"),
                        (immutable_part, "immutablePart"),
                        (immutable_whole, "immutableWhole"),
                    )
                    if flag
                ]
                tag_str = f" {{{', '.join(active_tags)}}}" if active_tags else ""

                parts: List[str] = []
                if live_res:
                    msg = f"[LIVE] Injected relation <<{st}>>{tag_str} {from_cls} ({s_mult}) -> {to_cls} ({t_mult}) into OpenPonk."
                    if live_res.get("rendered"):
                        msg += " Association edge rendered on canvas."
                    parts.append(msg)
                if updated_code:
                    parts.append(f"Added association <<{st}>>{tag_str} {from_cls} -> {to_cls} (offline).")
                    if saved_path:
                        parts.append(f"Saved model to '{saved_path}'.")
                    parts.append(f"\nUpdated OUML code:\n```\n{updated_code}\n```")
                return _mcp_tool_ok(req_id, "\n".join(parts))

            elif name == "add_generalization":
                child = args["specific"]
                parent = args["general"]
                model_ref = args.get("model_code_or_path")
                live_flag = args.get("live")

                use_live, use_offline = self._resolve_target_mode(model_ref, live_flag)

                live_res: Optional[Dict[str, Any]] = None
                if use_live:
                    live_res = live_add_generalization(specific=child, general=parent)

                updated_code: Optional[str] = None
                saved_path: Optional[str] = None
                if use_offline:
                    model = self.get_or_load_model(model_ref)
                    target_cls = model.get_class(child)
                    if target_cls is None:
                        raise ValueError(f"Specific class '{child}' not found in model.")
                    if parent not in target_cls.generalizations:
                        target_cls.generalizations.append(parent)
                    saved_path = self._persist_model_if_file(model, model_ref)
                    updated_code = dumps(model)

                parts: List[str] = []
                if live_res:
                    parts.append(f"[LIVE] Injected generalization '{child}' -> '{parent}' into OpenPonk.")
                if updated_code:
                    parts.append(f"Added generalization '{child}' -> '{parent}' (offline).")
                    if saved_path:
                        parts.append(f"Saved model to '{saved_path}'.")
                    parts.append(f"\nUpdated OUML code:\n```\n{updated_code}\n```")
                return _mcp_tool_ok(req_id, "\n".join(parts))

            elif name == "add_generalization_set":
                gs_name = args.get("name", "GS")
                parent_cls = args.get("general_classifier") or args.get("general")
                specific_list = list(
                    args.get("specific_classifiers") or args.get("specifics") or []
                )
                is_disjoint = bool(args.get("is_disjoint", True))
                is_complete = bool(args.get("is_complete", True))
                model_ref = args.get("model_code_or_path")
                live_flag = args.get("live")

                if not parent_cls:
                    raise ValueError("Missing required parameter 'general_classifier'.")

                use_live, use_offline = self._resolve_target_mode(model_ref, live_flag)

                advisories: List[str] = []
                if len(specific_list) < 2:
                    advisories.append(
                        f"[OntoUML Partition Advisory] Generalization Set '{gs_name}' lists {len(specific_list)} "
                        f"subtype(s). Partitions (especially for Phase or SubKind) require >= 2 subtypes."
                    )

                live_res: Optional[Dict[str, Any]] = None
                if use_live:
                    live_res = live_add_generalization_set(
                        name=gs_name,
                        general=parent_cls,
                        specifics=specific_list,
                        is_disjoint=is_disjoint,
                        is_complete=is_complete,
                    )

                updated_code: Optional[str] = None
                saved_path: Optional[str] = None
                if use_offline:
                    model = self.get_or_load_model(model_ref)
                    for spec_name in specific_list:
                        spec_cls = model.get_class(spec_name)
                        if spec_cls and parent_cls not in spec_cls.generalizations:
                            spec_cls.generalizations.append(parent_cls)

                    existing_gs = next(
                        (g for g in model.generalization_sets if g.name == gs_name or g.id == gs_name),
                        None,
                    )
                    if existing_gs:
                        existing_gs.general_classifier = parent_cls
                        for s in specific_list:
                            if s not in existing_gs.generalizations:
                                existing_gs.generalizations.append(s)
                        existing_gs.is_disjoint = is_disjoint
                        existing_gs.is_complete = is_complete
                    else:
                        model.generalization_sets.append(
                            OntoUMLGeneralizationSet(
                                id=_gen_uuid(),
                                name=gs_name,
                                general_classifier=parent_cls,
                                is_disjoint=is_disjoint,
                                is_complete=is_complete,
                                generalizations=specific_list,
                            )
                        )
                    saved_path = self._persist_model_if_file(model, model_ref)
                    updated_code = dumps(model)

                constraints: List[str] = []
                if is_disjoint:
                    constraints.append("disjoint")
                if is_complete:
                    constraints.append("complete")
                constraint_str = f"{{{', '.join(constraints)}}}" if constraints else "{}"

                parts: List[str] = []
                if live_res:
                    parts.append(
                        f"[LIVE] Applied Generalization Set '{gs_name}' {constraint_str} on '{parent_cls}' "
                        f"grouping ({', '.join(specific_list)}) in OpenPonk."
                    )
                if updated_code:
                    parts.append(
                        f"Applied Generalization Set '{gs_name}' {constraint_str} on '{parent_cls}' "
                        f"grouping ({', '.join(specific_list)}) (offline)."
                    )
                    if saved_path:
                        parts.append(f"Saved model to '{saved_path}'.")
                if advisories:
                    parts.extend(advisories)
                if updated_code:
                    parts.append(f"\nUpdated OUML code:\n```\n{updated_code}\n```")
                return _mcp_tool_ok(req_id, "\n".join(parts))

            elif name == "remove_element":
                el_name = args.get("name")
                el_id = args.get("element_id")
                kind = args.get("kind")
                specific = args.get("specific")
                general = args.get("general")
                model_ref = args.get("model_code_or_path")
                live_flag = args.get("live")

                if not el_name and not el_id and not (specific and general):
                    raise ValueError(
                        "remove_element requires 'name', 'element_id', or ('specific' and 'general')."
                    )

                use_live, use_offline = self._resolve_target_mode(model_ref, live_flag)

                live_res: Optional[Dict[str, Any]] = None
                if use_live:
                    live_res = live_delete_element(
                        name=el_name,
                        element_id=el_id,
                        kind=kind,
                        specific=specific,
                        general=general,
                    )

                updated_code: Optional[str] = None
                saved_path: Optional[str] = None
                removed_desc = el_name or el_id or f"{specific}->{general}"
                if use_offline:
                    model = self.get_or_load_model(model_ref)
                    removed = False

                    if kind in (None, "class"):
                        key = el_id or el_name or ""
                        target_cls = model.get_class(key)
                        if target_cls is not None:
                            removed_ids = {target_cls.id, target_cls.name}
                            model.classes = [c for c in model.classes if c.id != target_cls.id]
                            for c in model.classes:
                                c.generalizations = [g for g in c.generalizations if g not in removed_ids]
                            model.associations = [
                                a
                                for a in model.associations
                                if not (
                                    (a.source_end and (a.source_end.class_id in removed_ids or a.source_end.class_name in removed_ids))
                                    or (a.target_end and (a.target_end.class_id in removed_ids or a.target_end.class_name in removed_ids))
                                )
                            ]
                            new_gsets: List[OntoUMLGeneralizationSet] = []
                            for gs in model.generalization_sets:
                                if gs.general_classifier in removed_ids:
                                    continue
                                gs.generalizations = [g for g in gs.generalizations if g not in removed_ids]
                                new_gsets.append(gs)
                            model.generalization_sets = new_gsets
                            removed = True

                    if not removed and kind in (None, "association"):
                        before = len(model.associations)
                        model.associations = [
                            a
                            for a in model.associations
                            if not ((el_id and a.id == el_id) or (el_name and a.name == el_name))
                        ]
                        removed = len(model.associations) < before

                    if not removed and kind in (None, "generalization_set"):
                        before = len(model.generalization_sets)
                        model.generalization_sets = [
                            gs
                            for gs in model.generalization_sets
                            if not ((el_id and gs.id == el_id) or (el_name and gs.name == el_name))
                        ]
                        removed = len(model.generalization_sets) < before

                    if not removed and kind in (None, "generalization") and specific and general:
                        spec_cls = model.get_class(specific)
                        gen_cls = model.get_class(general)
                        if spec_cls:
                            drop_refs = {general}
                            if gen_cls:
                                drop_refs.update({gen_cls.id, gen_cls.name})
                            before = len(spec_cls.generalizations)
                            spec_cls.generalizations = [
                                g for g in spec_cls.generalizations if g not in drop_refs
                            ]
                            removed = len(spec_cls.generalizations) < before

                    if not removed:
                        raise ValueError(f"Element '{removed_desc}' not found for removal.")

                    model.build_indexes()
                    saved_path = self._persist_model_if_file(model, model_ref)
                    updated_code = dumps(model)

                parts: List[str] = []
                if live_res:
                    parts.append(f"[LIVE] Removed element '{removed_desc}' from OpenPonk.")
                if updated_code:
                    parts.append(f"Removed element '{removed_desc}' (offline).")
                    if saved_path:
                        parts.append(f"Saved model to '{saved_path}'.")
                    parts.append(f"\nUpdated OUML code:\n```\n{updated_code}\n```")
                return _mcp_tool_ok(req_id, "\n".join(parts))

            elif name == "verify_model":
                model_ref = args.get("model_code_or_path", "live")
                engine = args.get("engine", "auto")
                highlight = bool(args.get("highlight", False))
                res = run_verification(
                    model_code_or_path=model_ref,
                    engine=engine,
                    highlight=highlight,
                    server=self,
                    antipatterns_only=False,
                )
                issues = res["issues"]
                counts_str = (
                    f" ({res['classes_count']} classes, {res['associations_count']} associations)"
                    if res["classes_count"] is not None
                    else ""
                )
                lines = [
                    f"Model: {res['model_name']} [{res['target']} | engine={res['engine']}]{counts_str}",
                    f"Total issues detected: {len(issues)}\n",
                ]
                if not issues:
                    lines.append("Result: PASS - Model is sound with 0 ontological violations.")
                else:
                    for iss in issues:
                        elems = (
                            f" (Elements: {', '.join(iss['affected_elements'])})"
                            if iss["affected_elements"]
                            else ""
                        )
                        sug = f"\n   Suggestion: {iss['suggestion']}" if iss["suggestion"] else ""
                        lines.append(
                            f"• [{iss['source']}] [{iss['severity']}] {iss['code']}: {iss['message']}{elems}{sug}"
                        )
                return _mcp_tool_ok(req_id, "\n".join(lines))

            elif name == "detect_antipatterns":
                model_ref = args.get("model_code_or_path", "live")
                engine = args.get("engine", "auto")
                highlight = bool(args.get("highlight", False))
                res = run_verification(
                    model_code_or_path=model_ref,
                    engine=engine,
                    highlight=highlight,
                    server=self,
                    antipatterns_only=True,
                )
                issues = res["issues"]
                lines = [
                    f"Anti-Pattern Scan for '{res['model_name']}' [{res['target']} | engine={res['engine']}]: "
                    f"{len(issues)} found (checked {len(ALL_ANTIPATTERN_CODES)} rules)."
                ]
                if not issues:
                    lines.append("No anti-patterns detected! The model is clean.")
                else:
                    for iss in issues:
                        elems = (
                            f" (Elements: {', '.join(iss['affected_elements'])})"
                            if iss["affected_elements"]
                            else ""
                        )
                        lines.append(
                            f"• [{iss['source']}] [{iss['code']}] {iss['title']}: {iss['message']}{elems}"
                        )
                        if iss["suggestion"]:
                            lines.append(f"  Fix: {iss['suggestion']}")
                return _mcp_tool_ok(req_id, "\n".join(lines))

            elif name == "get_stereotype_info":
                st = args["stereotype"]
                return _mcp_tool_ok(req_id, get_stereotype_docs(st))

            elif name == "list_stereotypes":
                return _mcp_tool_ok(req_id, json.dumps(list_all_stereotypes(), indent=2))

            elif name == "get_antipattern_info":
                code = args["code"]
                return _mcp_tool_ok(req_id, get_antipattern_docs(code))

            elif name == "list_antipatterns":
                return _mcp_tool_ok(req_id, json.dumps(list_all_antipatterns(), indent=2))

            else:
                return _jsonrpc_error(req_id, -32601, f"Tool not found: {name}")

        except Exception as e:
            return _mcp_tool_error(req_id, str(e))

    def handle_prompts_list(self, req_id: Any) -> Dict[str, Any]:
        prompts = [
            {
                "name": "ontouml_rules",
                "description": (
                    "Comprehensive guide on OntoUML rules, UFO foundations, sortality, rigidity, "
                    "identity backbone, and all 20+ anti-patterns."
                ),
                "arguments": [],
            },
            {
                "name": "stereotype_guide",
                "description": (
                    "Detailed explanation of a specific OntoUML stereotype with allowed connections and examples."
                ),
                "arguments": [
                    {
                        "name": "stereotype",
                        "description": "Stereotype name (e.g. Kind, Relator, Phase, ComponentOf).",
                        "required": True,
                    }
                ],
            },
            {
                "name": "antipattern_advisor",
                "description": (
                    "Complete guide on detecting, explaining, and fixing all 20 official OntoUML anti-patterns "
                    "plus MereologicalCycle and MereologicalReflexivity."
                ),
                "arguments": [
                    {
                        "name": "code",
                        "description": f"Optional anti-pattern code ({', '.join(ALL_ANTIPATTERN_CODES)}).",
                        "required": False,
                    }
                ],
            },
        ]
        return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": prompts}}

    def handle_prompts_get(
        self, req_id: Any, name: str, args: Dict[str, Any]
    ) -> Dict[str, Any]:
        if name == "ontouml_rules":
            content = get_ontouml_system_prompt()
        elif name == "stereotype_guide":
            st = args.get("stereotype", "Kind")
            content = get_stereotype_docs(st)
        elif name == "antipattern_advisor":
            code = args.get("code")
            if code:
                content = get_antipattern_docs(code)
            else:
                docs = [get_antipattern_docs(ap["code"]) for ap in list_all_antipatterns()]
                content = "\n\n---\n\n".join(docs)
        else:
            return _jsonrpc_error(req_id, -32601, f"Prompt not found: {name}")

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "description": f"Prompt: {name}",
                "messages": [
                    {
                        "role": "user",
                        "content": {"type": "text", "text": content},
                    }
                ],
            },
        }

    def handle_message(self, msg: Any) -> Optional[Dict[str, Any]]:
        """Dispatch a single parsed JSON-RPC 2.0 request or notification."""
        if not isinstance(msg, dict):
            return _jsonrpc_error(None, -32602, "Invalid Request: expected JSON object.")

        msg_id = msg.get("id")
        method = msg.get("method")
        params = msg.get("params")

        # Notifications MUST NOT receive any response.
        if (
            msg_id is None
            or (isinstance(method, str) and method.startswith("notifications/"))
            or method in ("initialized", "cancelled")
        ):
            return None

        if not isinstance(method, str) or not method:
            return _jsonrpc_error(msg_id, -32602, "Invalid Request: missing 'method'.")

        if params is None:
            params = {}
        elif not isinstance(params, dict):
            return _jsonrpc_error(msg_id, -32602, "Invalid params: expected object.")

        if method == "initialize":
            return self.handle_initialize(msg_id, params)
        if method == "ping":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
        if method == "tools/list":
            return self.handle_tools_list(msg_id)
        if method == "tools/call":
            tool_name = params.get("name")
            if not isinstance(tool_name, str) or not tool_name:
                return _jsonrpc_error(msg_id, -32602, "Invalid params: 'name' must be a non-empty string.")
            tool_args = params.get("arguments", {})
            if tool_args is None:
                tool_args = {}
            elif not isinstance(tool_args, dict):
                return _jsonrpc_error(msg_id, -32602, "Invalid params: 'arguments' must be an object.")
            return self.handle_tool_call(msg_id, tool_name, tool_args)
        if method == "prompts/list":
            return self.handle_prompts_list(msg_id)
        if method == "prompts/get":
            prompt_name = params.get("name")
            if not isinstance(prompt_name, str) or not prompt_name:
                return _jsonrpc_error(msg_id, -32602, "Invalid params: 'name' must be a non-empty string.")
            prompt_args = params.get("arguments", {})
            if prompt_args is None:
                prompt_args = {}
            elif not isinstance(prompt_args, dict):
                return _jsonrpc_error(msg_id, -32602, "Invalid params: 'arguments' must be an object.")
            return self.handle_prompts_get(msg_id, prompt_name, prompt_args)
        if method == "resources/list":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"resources": []}}
        if method == "resources/templates/list":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"resourceTemplates": []}}
        if method == "logging/setLevel":
            return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
        return _jsonrpc_error(msg_id, -32601, f"Method not supported: {method}")

    def run(self) -> None:
        """Run the JSON-RPC 2.0 loop reading from stdin and writing to stdout."""
        debug_log_path = os.environ.get("ONTOUML_MCP_DEBUG_LOG", "").strip()

        def _debug_log(prefix: str, text: str) -> None:
            if not debug_log_path:
                return
            try:
                with open(debug_log_path, "a", encoding="utf-8") as f:
                    f.write(f"{prefix}: {text}\n")
            except Exception:
                pass

        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            _debug_log("RECV", line)

            try:
                msg = json.loads(line)
            except Exception as exc:
                resp = _jsonrpc_error(None, -32700, f"Parse error: {exc}")
                out_line = json.dumps(resp) + "\n"
                _debug_log("SEND", out_line.strip())
                sys.stdout.write(out_line)
                sys.stdout.flush()
                continue

            resp = self.handle_message(msg)
            if resp is None:
                continue

            out_line = json.dumps(resp) + "\n"
            _debug_log("SEND", out_line.strip())
            sys.stdout.write(out_line)
            sys.stdout.flush()


def main() -> None:
    server = OntoUMLMCPServer()
    server.run()


if __name__ == "__main__":
    main()
