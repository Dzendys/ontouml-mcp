"""OpenPonk Live Sync Client.

Communicates with the embedded OPLiveSyncServer running inside the OpenPonk
Pharo environment on 127.0.0.1 (default port 9099, configurable via
OPENPONK_LIVESYNC_PORT).
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
import uuid
from typing import Any, Dict, List, Optional, Tuple

from .model import (
    OntoUMLAssociation,
    OntoUMLAttribute,
    OntoUMLClass,
    OntoUMLEnd,
    OntoUMLGeneralizationSet,
    OntoUMLModel,
    OntoUMLNote,
)

DEFAULT_PORT = 9099
DEFAULT_TIMEOUT = 1.0


class LiveServerError(RuntimeError):
    """Raised when the OpenPonk LiveSync server returns an HTTP or JSON error."""


def get_default_port() -> int:
    """Resolve the LiveSync HTTP port.

    If module-level DEFAULT_PORT has been overridden from 9099 (e.g. in tests),
    return it directly; otherwise read OPENPONK_LIVESYNC_PORT (default 9099).
    """
    if DEFAULT_PORT != 9099:
        return int(DEFAULT_PORT)
    raw = os.environ.get("OPENPONK_LIVESYNC_PORT", "").strip()
    if raw:
        try:
            parsed = int(raw)
            if parsed > 0:
                return parsed
        except ValueError:
            pass
    return 9099


def _resolve_port(port: Optional[int]) -> int:
    return get_default_port() if port is None else int(port)


def _extract_error_message(raw_body: str, fallback: str) -> str:
    if raw_body:
        try:
            err_data = json.loads(raw_body)
            if isinstance(err_data, dict):
                msg = err_data.get("error") or err_data.get("message")
                if msg:
                    return str(msg)
        except Exception:
            pass
        return raw_body.strip()
    return fallback


def _request(
    endpoint: str,
    method: str = "GET",
    data: Optional[Dict[str, Any]] = None,
    port: Optional[int] = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> Dict[str, Any]:
    resolved_port = _resolve_port(port)
    url = f"http://127.0.0.1:{resolved_port}/{endpoint.lstrip('/')}"
    headers = {"Content-Type": "application/json"}
    body = json.dumps(data).encode("utf-8") if data is not None else None

    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            if not raw.strip():
                return {"status": "ok"}
            parsed = json.loads(raw)
            if isinstance(parsed, dict) and (
                parsed.get("status") == "error" or bool(parsed.get("error"))
            ):
                err_msg = parsed.get("error") or parsed.get("message") or "Unknown LiveSync error"
                raise LiveServerError(str(err_msg))
            return parsed
    except LiveServerError:
        raise
    except urllib.error.HTTPError as e:
        try:
            err_body = e.read().decode("utf-8", errors="replace")
        except Exception:
            err_body = ""
        msg = _extract_error_message(err_body, str(e.reason or "HTTP error"))
        raise LiveServerError(f"HTTP {e.code}: {msg}") from e
    except Exception as e:
        raise ConnectionError(
            f"Could not connect to OpenPonk at 127.0.0.1:{resolved_port} - {e}"
        ) from e


_live_status_cache: Dict[int, Tuple[float, bool]] = {}


def clear_live_status_cache() -> None:
    """Clear cached OpenPonk live availability results."""
    _live_status_cache.clear()


def is_live_available(
    port: Optional[int] = None,
    timeout: float = 0.5,
    max_age: float = 1.0,
) -> bool:
    """Return True if OpenPonk LiveSyncServer is running and responsive."""
    resolved_port = _resolve_port(port)
    now = time.time()
    cached = _live_status_cache.get(resolved_port)
    if cached and (now - cached[0] < max_age):
        return cached[1]

    try:
        status = get_status(port=resolved_port, timeout=timeout)
        res = status.get("status") == "ok"
    except Exception:
        res = False

    _live_status_cache[resolved_port] = (now, res)
    return res


def get_status(
    port: Optional[int] = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> Dict[str, Any]:
    """Retrieve server and active workbench status."""
    return _request("status", method="GET", port=port, timeout=timeout)


def get_live_model_dict(
    port: Optional[int] = None,
    timeout: float = 2.0,
) -> Dict[str, Any]:
    """Retrieve current model elements and diagram shapes as a raw dictionary."""
    return _request("model", method="GET", port=port, timeout=timeout)


def _parse_bounds(raw_bounds: Any) -> Optional[Tuple[float, float, float, float]]:
    if not raw_bounds:
        return None
    if isinstance(raw_bounds, dict):
        return (
            float(raw_bounds.get("x", 0.0)),
            float(raw_bounds.get("y", 0.0)),
            float(raw_bounds.get("width", 100.0)),
            float(raw_bounds.get("height", 60.0)),
        )
    if isinstance(raw_bounds, (list, tuple)) and len(raw_bounds) >= 4:
        return (
            float(raw_bounds[0]),
            float(raw_bounds[1]),
            float(raw_bounds[2]),
            float(raw_bounds[3]),
        )
    return None


def _parse_attribute_entry(raw_attr: Any) -> OntoUMLAttribute:
    if isinstance(raw_attr, dict):
        a_id = str(raw_attr.get("id") or uuid.uuid4())
        a_name = str(raw_attr.get("name", ""))
        a_type = raw_attr.get("type") or raw_attr.get("type_name")
        if "lower" in raw_attr or "upper" in raw_attr:
            low = int(raw_attr.get("lower", 1))
            raw_up = raw_attr.get("upper", 1)
            up = -1 if str(raw_up) in ("*", "-1", "N", "n") else int(raw_up)
        elif raw_attr.get("multiplicity"):
            low, up = OntoUMLEnd.parse_multiplicity(str(raw_attr["multiplicity"]))
        else:
            low, up = 1, 1
        return OntoUMLAttribute(
            id=a_id,
            name=a_name,
            type_name=str(a_type) if a_type else None,
            lower=low,
            upper=up,
        )

    text = str(raw_attr).strip()
    a_name = text
    a_type: Optional[str] = None
    low, up = 1, 1
    mult_match = re.search(r"\[([^\]]+)\]", text)
    if mult_match:
        low, up = OntoUMLEnd.parse_multiplicity(mult_match.group(1))
        text = (text[:mult_match.start()] + text[mult_match.end():]).strip()
    if ":" in text:
        lhs, rhs = text.split(":", 1)
        a_name = lhs.strip()
        a_type = rhs.strip() or None
    else:
        a_name = text
    return OntoUMLAttribute(
        id=str(uuid.uuid4()),
        name=a_name,
        type_name=a_type,
        lower=low,
        upper=up,
    )


def live_model_to_ontouml(model_dict: Dict[str, Any]) -> OntoUMLModel:
    """Convert a live model dictionary from OpenPonk into an OntoUMLModel instance."""
    name = model_dict.get("modelName") or model_dict.get("projectName") or "LiveModel"
    model_id = model_dict.get("id") or str(uuid.uuid4())
    model = OntoUMLModel(id=model_id, name=name)

    gens_map: Dict[str, List[str]] = {}
    for g in model_dict.get("generalizations", []):
        spec = g.get("specific")
        gen = g.get("general")
        if spec and gen:
            gens_map.setdefault(spec, []).append(gen)

    for c in model_dict.get("classes", []):
        c_id = c.get("id") or str(uuid.uuid4())
        c_name = c.get("name", "Unnamed")
        st = c.get("stereotype")
        is_abs = bool(c.get("isAbstract", c.get("is_abstract", False)))
        is_dt = bool(c.get("isDataType", c.get("is_datatype", False)))
        if not st and is_dt:
            st = "Datatype"

        attrs = [_parse_attribute_entry(a) for a in c.get("attributes", [])]
        bounds = _parse_bounds(c.get("bounds"))

        gens: List[str] = []
        for g_ref in gens_map.get(c_name, []) + gens_map.get(c_id, []) + list(c.get("generalizations", [])):
            if g_ref and g_ref not in gens:
                gens.append(g_ref)

        uml_type = "DataType" if (is_dt or (st or "").strip().lower() == "datatype") else "Class"
        ont_cls = OntoUMLClass(
            id=c_id,
            name=c_name,
            stereotype=st,
            is_abstract=is_abs,
            attributes=attrs,
            generalizations=gens,
            bounds=bounds,
            uml_type=uml_type,
        )
        model.classes.append(ont_cls)

    model.build_indexes()

    for a in model_dict.get("associations", []):
        a_id = a.get("id") or str(uuid.uuid4())
        a_name = a.get("name") or None
        st = a.get("stereotype")
        from_cls = a.get("from", "")
        to_cls = a.get("to", "")
        from_mult = str(a.get("from_mult", "1"))
        to_mult = str(a.get("to_mult", "1"))
        from_role = a.get("from_role") or None
        to_role = a.get("to_role") or None
        from_agg = str(a.get("from_aggregation") or "none").lower()
        to_agg = str(a.get("to_aggregation") or "none").lower()

        s_low, s_up = OntoUMLEnd.parse_multiplicity(from_mult)
        t_low, t_up = OntoUMLEnd.parse_multiplicity(to_mult)

        tags: Dict[str, Any] = {}
        raw_tags = a.get("tags")
        if isinstance(raw_tags, dict):
            for k, v in raw_tags.items():
                if v:
                    tags[k] = v
        for src_k, dst_k in (
            ("essential", "essential"),
            ("inseparable", "inseparable"),
            ("immutablePart", "immutablePart"),
            ("immutable_part", "immutablePart"),
            ("immutableWhole", "immutableWhole"),
            ("immutable_whole", "immutableWhole"),
        ):
            if a.get(src_k):
                tags[dst_k] = True

        global_ro = bool(a.get("is_read_only", a.get("isReadOnly", False)))
        s_ro = bool(a.get("from_is_read_only", a.get("from_read_only", global_ro)))
        t_ro = bool(a.get("to_is_read_only", a.get("to_read_only", global_ro)))

        src_resolved = model.get_class(from_cls) if from_cls else None
        tgt_resolved = model.get_class(to_cls) if to_cls else None

        assoc = OntoUMLAssociation(
            id=a_id,
            name=a_name,
            stereotype=st,
            source_end=OntoUMLEnd(
                id=str(uuid.uuid4()),
                name=from_role,
                class_id=src_resolved.id if src_resolved else "",
                class_name=from_cls or (src_resolved.name if src_resolved else None),
                lower=s_low,
                upper=s_up,
                multiplicity=from_mult,
                aggregation=from_agg,
                is_read_only=s_ro,
            ),
            target_end=OntoUMLEnd(
                id=str(uuid.uuid4()),
                name=to_role,
                class_id=tgt_resolved.id if tgt_resolved else "",
                class_name=to_cls or (tgt_resolved.name if tgt_resolved else None),
                lower=t_low,
                upper=t_up,
                multiplicity=to_mult,
                aggregation=to_agg,
                is_read_only=t_ro,
            ),
            tags=tags,
        )
        model.associations.append(assoc)

    raw_gsets = model_dict.get("generalizationSets")
    if raw_gsets is None:
        raw_gsets = model_dict.get("generalization_sets", [])
    for gs in raw_gsets:
        gs_id = gs.get("id") or str(uuid.uuid4())
        gs_name = gs.get("name")
        general = gs.get("general") or gs.get("general_classifier")
        specifics = list(gs.get("specifics") or gs.get("generalizations") or [])
        is_disjoint = bool(gs.get("isDisjoint", gs.get("is_disjoint", False)))
        is_complete = bool(
            gs.get("isCovering", gs.get("isComplete", gs.get("is_complete", False)))
        )
        model.generalization_sets.append(
            OntoUMLGeneralizationSet(
                id=gs_id,
                name=gs_name,
                general_classifier=general,
                is_disjoint=is_disjoint,
                is_complete=is_complete,
                generalizations=specifics,
            )
        )

    for n in model_dict.get("notes", []):
        n_id = n.get("id") or str(uuid.uuid4())
        n_text = str(n.get("text", ""))
        n_bounds = _parse_bounds(n.get("bounds"))
        model.notes.append(OntoUMLNote(id=n_id, text=n_text, bounds=n_bounds))

    model.build_indexes()
    return model


def add_class(
    name: str,
    stereotype: str,
    extends: Optional[str] = None,
    is_abstract: bool = False,
    attributes: Optional[List[str]] = None,
    x: Optional[float] = None,
    y: Optional[float] = None,
    width: float = 100.0,
    height: float = 60.0,
    auto_layout: bool = False,
    port: Optional[int] = None,
    timeout: float = 2.0,
) -> Dict[str, Any]:
    """Inject a new class into the running OpenPonk diagram canvas."""
    payload: Dict[str, Any] = {
        "name": name,
        "stereotype": stereotype,
        "is_abstract": is_abstract,
        "attributes": attributes or [],
        "width": width,
        "height": height,
        "auto_layout": auto_layout,
    }
    if extends:
        payload["extends"] = extends
    if x is not None and y is not None:
        payload["x"] = x
        payload["y"] = y

    return _request("class", method="POST", data=payload, port=port, timeout=timeout)


def update_class(
    name: str,
    stereotype: Optional[str] = None,
    is_abstract: Optional[bool] = None,
    attributes: Optional[List[str]] = None,
    replace_attributes: bool = False,
    element_id: Optional[str] = None,
    port: Optional[int] = None,
    timeout: float = 2.0,
) -> Dict[str, Any]:
    """Update an existing class in the running OpenPonk model."""
    payload: Dict[str, Any] = {"name": name}
    if element_id:
        payload["id"] = element_id
    if stereotype is not None:
        payload["stereotype"] = stereotype
    if is_abstract is not None:
        payload["is_abstract"] = bool(is_abstract)
    if attributes is not None:
        payload["attributes"] = list(attributes)
        payload["append"] = not replace_attributes
        payload["mode"] = "replace" if replace_attributes else "append"

    return _request("update_class", method="POST", data=payload, port=port, timeout=timeout)


def add_association(
    from_class: str,
    to_class: str,
    stereotype: str = "Mediation",
    from_mult: str = "1",
    to_mult: str = "1",
    from_role: Optional[str] = None,
    to_role: Optional[str] = None,
    from_aggregation: str = "none",
    to_aggregation: str = "none",
    essential: bool = False,
    inseparable: bool = False,
    immutable_part: bool = False,
    immutable_whole: bool = False,
    name: Optional[str] = None,
    port: Optional[int] = None,
    timeout: float = 2.0,
) -> Dict[str, Any]:
    """Inject a new association into the running OpenPonk diagram canvas."""
    payload: Dict[str, Any] = {
        "from": from_class,
        "to": to_class,
        "stereotype": stereotype,
        "from_mult": from_mult,
        "to_mult": to_mult,
        "from_aggregation": from_aggregation or "none",
        "to_aggregation": to_aggregation or "none",
        "essential": essential,
        "inseparable": inseparable,
        "immutable_part": immutable_part,
        "immutable_whole": immutable_whole,
        "name": name or "",
    }
    if from_role:
        payload["from_role"] = from_role
    if to_role:
        payload["to_role"] = to_role

    return _request("association", method="POST", data=payload, port=port, timeout=timeout)


def add_generalization(
    specific: str,
    general: str,
    port: Optional[int] = None,
    timeout: float = 2.0,
) -> Dict[str, Any]:
    """Inject a generalization inheritance arrow between two existing classes."""
    payload = {"specific": specific, "general": general}
    return _request("generalization", method="POST", data=payload, port=port, timeout=timeout)


def add_generalization_set(
    name: str,
    general: str,
    specifics: List[str],
    is_disjoint: bool = True,
    is_complete: bool = True,
    port: Optional[int] = None,
    timeout: float = 2.0,
) -> Dict[str, Any]:
    """Inject or update a GeneralizationSet in the running OpenPonk model."""
    payload = {
        "name": name,
        "general": general,
        "specifics": specifics,
        "is_disjoint": is_disjoint,
        "is_complete": is_complete,
    }
    return _request("generalization_set", method="POST", data=payload, port=port, timeout=timeout)


def delete_element(
    name: Optional[str] = None,
    element_id: Optional[str] = None,
    kind: Optional[str] = None,
    specific: Optional[str] = None,
    general: Optional[str] = None,
    port: Optional[int] = None,
    timeout: float = 2.0,
) -> Dict[str, Any]:
    """Delete a class, association, generalization, or generalization set from live OpenPonk."""
    payload: Dict[str, Any] = {}
    if element_id:
        payload["id"] = element_id
    if name:
        payload["name"] = name
    if kind:
        payload["kind"] = kind
    if specific:
        payload["specific"] = specific
    if general:
        payload["general"] = general
    if not payload:
        raise ValueError("delete_element requires 'name', 'element_id', or ('specific' and 'general').")

    return _request("delete", method="POST", data=payload, port=port, timeout=timeout)


def load_xmi_into_live(
    xmi: str,
    name: Optional[str] = None,
    layout: bool = True,
    port: Optional[int] = None,
    timeout: float = 10.0,
) -> Dict[str, Any]:
    """Load an OMG UML 2.5 / OntoUML XMI string into the active OpenPonk project."""
    payload: Dict[str, Any] = {
        "xmi": xmi,
        "layout": bool(layout),
    }
    if name:
        payload["name"] = name
    return _request("load_xmi", method="POST", data=payload, port=port, timeout=timeout)


def verify_live(
    highlight: bool = False,
    port: Optional[int] = None,
    timeout: float = 5.0,
) -> Dict[str, Any]:
    """Run OpenPonk's native OPOntoUMLValidator verification on the active live model."""
    endpoint = "verify?highlight=true" if highlight else "verify"
    return _request(endpoint, method="GET", port=port, timeout=timeout)


def detect_antipatterns_live(
    highlight: bool = False,
    port: Optional[int] = None,
    timeout: float = 5.0,
) -> Dict[str, Any]:
    """Run OpenPonk's native anti-pattern rules on the active live model."""
    endpoint = "antipatterns?highlight=true" if highlight else "antipatterns"
    return _request(endpoint, method="GET", port=port, timeout=timeout)


def clear_highlights_live(
    port: Optional[int] = None,
    timeout: float = 2.0,
) -> Dict[str, Any]:
    """Clear validation highlights from the active OpenPonk diagram."""
    return _request("clear_highlights", method="POST", data={}, port=port, timeout=timeout)


def trigger_layout(
    port: Optional[int] = None,
    timeout: float = 5.0,
) -> Dict[str, Any]:
    """Trigger OpenPonk's default layouter to rearrange elements on canvas."""
    return _request("layout", method="POST", data={}, port=port, timeout=timeout)


def save_project(
    port: Optional[int] = None,
    timeout: float = 5.0,
) -> Dict[str, Any]:
    """Trigger OpenPonk to save the active project to disk."""
    return _request("save", method="POST", data={}, port=port, timeout=timeout)


def export_live_png(
    output_path: str,
    zoom: float = 1.0,
    port: Optional[int] = None,
    timeout: float = 10.0,
) -> Dict[str, Any]:
    """Export the active OpenPonk diagram canvas as a PNG image."""
    payload: Dict[str, Any] = {"path": output_path}
    if zoom != 1.0:
        payload["zoom"] = zoom
    return _request("export_png", method="POST", data=payload, port=port, timeout=timeout)


def evaluate_smalltalk(
    expression: str,
    port: Optional[int] = None,
    timeout: float = 5.0,
) -> Dict[str, Any]:
    """Evaluate an arbitrary Smalltalk expression in OpenPonk's runtime environment."""
    return _request("eval", method="POST", data={"expression": expression}, port=port, timeout=timeout)
