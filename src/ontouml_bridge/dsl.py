"""OntoUML Bridge - OUML DSL Engine

Parses and formats the AI-readable OUML DSL (Domain Specific Language)
for OntoUML models, bridging visual OpenPonk models with text-based LLM agents.
"""

from __future__ import annotations

import json
import re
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

CLASS_STEREOTYPES = {
    "kind", "subkind", "phase", "role", "collective", "quantity",
    "relator", "quality", "mode", "category", "phasemixin",
    "rolemixin", "mixin", "datatype",
}

ASSOCIATION_STEREOTYPES = {
    "componentof", "memberof", "subcollectionof", "subquantityof",
    "containment", "mediation", "characterization", "domainformal",
    "formal", "material", "derivation", "comparative", "externaldependence",
    "association",
}

CANONICAL_CLASS_STEREOTYPES = {
    "kind": "Kind",
    "subkind": "SubKind",
    "phase": "Phase",
    "role": "Role",
    "collective": "Collective",
    "quantity": "Quantity",
    "relator": "Relator",
    "quality": "Quality",
    "mode": "Mode",
    "category": "Category",
    "phasemixin": "PhaseMixin",
    "rolemixin": "RoleMixin",
    "mixin": "Mixin",
    "datatype": "Datatype",
}

CANONICAL_ASSOCIATION_STEREOTYPES = {
    "componentof": "ComponentOf",
    "memberof": "MemberOf",
    "subcollectionof": "SubCollectionOf",
    "subquantityof": "SubQuantityOf",
    "containment": "Containment",
    "mediation": "Mediation",
    "characterization": "Characterization",
    "domainformal": "DomainFormal",
    "formal": "DomainFormal",
    "material": "Material",
    "derivation": "Derivation",
    "comparative": "Comparative",
    "externaldependence": "ExternalDependence",
}

# Reusable token patterns matching either "Quoted Name" or UnquotedIdentifier
_NAME_PAT = r'(?:"([^"]*)"|([A-Za-z_][\w.-]*))'


def _extract_name(quoted: Optional[str], unquoted: Optional[str]) -> str:
    if quoted is not None:
        return quoted
    return unquoted or ""


def normalize_class_stereotype(s: Optional[str]) -> Optional[str]:
    if not s:
        return None
    cleaned = s.strip().lower()
    return CANONICAL_CLASS_STEREOTYPES.get(cleaned, s[0].upper() + s[1:])


def normalize_association_stereotype(s: Optional[str]) -> Optional[str]:
    if not s:
        return None
    cleaned = s.strip().lower()
    if cleaned in ("association", "none"):
        return None
    return CANONICAL_ASSOCIATION_STEREOTYPES.get(cleaned, s[0].upper() + s[1:])


def _to_camel_case(s: str) -> str:
    """Convert stereotype name like ComponentOf to camelCase."""
    if not s:
        return ""
    if s[0].islower():
        return s
    return s[0].lower() + s[1:]


def _strip_comments(text: str) -> str:
    """Strip //, #, and /* ... */ comments ONLY outside double-quoted string literals."""
    out: List[str] = []
    i = 0
    n = len(text)
    in_string = False

    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_string = False
            i += 1
            continue

        if ch == '"':
            in_string = True
            out.append(ch)
            i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
        elif ch == "#":
            i += 1
            while i < n and text[i] != "\n":
                i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2
        else:
            out.append(ch)
            i += 1

    return "".join(out)


def _find_matching_brace(text: str, open_pos: int) -> int:
    """Find matching '}' for '{' at open_pos, ignoring braces inside double-quoted strings."""
    depth = 0
    i = open_pos
    n = len(text)
    in_string = False

    while i < n:
        ch = text[i]
        if in_string:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return -1


def _find_outside_quotes(text: str, target: str, start: int = 0) -> int:
    """Find first occurrence of target char outside double-quoted strings."""
    i = start
    n = len(text)
    in_string = False
    while i < n:
        ch = text[i]
        if in_string:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
            elif ch == target:
                return i
        i += 1
    return -1


def format_dsl(model: OntoUMLModel, include_bounds: bool = False) -> str:
    """Format an OntoUMLModel into human and LLM readable OUML DSL syntax."""
    lines: List[str] = []

    # Package declaration
    pkg_id_attr = f' [id="{model.id}"]' if model.id else ""
    lines.append(f'package "{model.name}"{pkg_id_attr}\n')

    class_by_id = {c.id: c for c in model.classes}
    class_by_name = {c.name: c for c in model.classes}

    # Classes & Stereotypes
    lines.append("// --- Classes & Stereotypes ---")
    for cls in model.classes:
        if cls.is_datatype() and not cls.stereotype:
            st = "datatype"
        else:
            st = _to_camel_case(cls.stereotype) if cls.stereotype else "kind"
        id_part = f'id="{cls.id}"'
        options: List[str] = [id_part]
        if cls.is_abstract:
            options.append("abstract=true")
        if include_bounds and cls.bounds:
            bx, by, bw, bh = cls.bounds
            options.append(f"bounds=({bx},{by},{bw},{bh})")

        opt_str = f" [{', '.join(options)}]"

        extends_str = ""
        if cls.generalizations:
            parent_names = []
            for g in cls.generalizations:
                p_cls = class_by_id.get(g) or class_by_name.get(g)
                p_name = p_cls.name if p_cls else g
                parent_names.append(f'"{p_name}"')
            extends_str = f" extends {', '.join(parent_names)}"

        if cls.attributes:
            lines.append(f'{st} "{cls.name}"{opt_str}{extends_str} {{')
            for attr in cls.attributes:
                type_str = f": {attr.type_name}" if attr.type_name else ""
                mult_str = f" [{attr.multiplicity_str()}]" if (attr.lower != 1 or attr.upper != 1) else ""
                lines.append(f'    attribute "{attr.name}"{mult_str}{type_str}')
            lines.append("}\n")
        else:
            lines.append(f'{st} "{cls.name}"{opt_str}{extends_str}')

    lines.append("")

    # Generalization Sets
    if model.generalization_sets:
        lines.append("// --- Generalization Sets ---")
        for gs in model.generalization_sets:
            gs_id = f' [id="{gs.id}"]' if gs.id else ""
            on_str = f' on "{gs.general_classifier}"' if gs.general_classifier else ""
            lines.append(f'generalizationSet "{gs.name or "GS"}"{gs_id}{on_str} {{')
            lines.append(f"    disjoint: {'true' if gs.is_disjoint else 'false'},")
            lines.append(f"    complete: {'true' if gs.is_complete else 'false'},")
            gen_names = [f'"{g}"' for g in gs.generalizations]
            lines.append(f"    generalizations: [{', '.join(gen_names)}]")
            lines.append("}\n")

    # Associations
    if model.associations:
        lines.append("// --- Associations & Relations ---")
        for assoc in model.associations:
            st = _to_camel_case(assoc.stereotype) if assoc.stereotype else "association"
            name_part = f' "{assoc.name}"' if assoc.name else ""

            options = []
            if assoc.id:
                options.append(f'id="{assoc.id}"')
            for tag_k, tag_v in sorted(assoc.tags.items()):
                if isinstance(tag_v, bool):
                    if tag_v:
                        options.append(f"{tag_k}=true")
                else:
                    options.append(f'{tag_k}="{tag_v}"')

            opt_str = f" [{', '.join(options)}]" if options else ""
            lines.append(f"{st}{name_part}{opt_str} {{")

            for label, end in (("from", assoc.source_end), ("to", assoc.target_end)):
                if not end:
                    continue
                c_ref = end.class_name or (class_by_id[end.class_id].name if end.class_id in class_by_id else end.class_id)
                mult = f" [{end.multiplicity_str()}]"
                details = []
                if end.name:
                    details.append(end.name)
                if end.aggregation and end.aggregation != "none":
                    details.append(end.aggregation)
                if end.is_read_only:
                    details.append("readOnly")
                det_str = f" ({', '.join(details)})" if details else ""
                lines.append(f'    {label}: "{c_ref}"{mult}{det_str}')

            lines.append("}\n")

    # Notes
    if model.notes:
        lines.append("// --- Notes ---")
        for note in model.notes:
            opts = []
            if note.id:
                opts.append(f'id="{note.id}"')
            if include_bounds and note.bounds:
                bx, by, bw, bh = note.bounds
                opts.append(f"bounds=({bx},{by},{bw},{bh})")
            opt_str = f" [{', '.join(opts)}]" if opts else ""
            escaped_text = note.text.replace("\\", "\\\\").replace('"', '\\"')
            lines.append(f'note{opt_str} "{escaped_text}"\n')

    return "\n".join(lines).strip() + "\n"


def _parse_options(opt_str: str) -> Dict[str, Any]:
    """Parse key=value pairs inside [id="...", essential=true]."""
    options: Dict[str, Any] = {}
    if not opt_str:
        return options

    pairs = re.findall(r'(\w+)\s*=\s*(?:"([^"]*)"|(\([^)]*\))|([^\s,\]]+))', opt_str)
    for k, v_str, v_tuple, v_bare in pairs:
        if v_str != "" or f'{k}=""' in opt_str:
            options[k] = v_str
        elif v_tuple != "":
            nums = [float(x.strip()) for x in v_tuple.strip("()").split(",")]
            options[k] = tuple(nums)
        elif v_bare.lower() == "true":
            options[k] = True
        elif v_bare.lower() == "false":
            options[k] = False
        else:
            try:
                options[k] = int(v_bare)
            except ValueError:
                try:
                    options[k] = float(v_bare)
                except ValueError:
                    options[k] = v_bare
    return options


def _parse_name_list(raw: str) -> List[str]:
    """Parse comma-separated quoted or unquoted names (e.g. '"Man", Woman')."""
    results: List[str] = []
    for m in re.finditer(_NAME_PAT, raw):
        val = _extract_name(m.group(1), m.group(2))
        if val:
            results.append(val)
    return results


def _parse_end_line(line: str) -> Tuple[str, str, Optional[str], str, bool]:
    """Parse 'from: "ClassName" [1..*] (endName, composite, readOnly)' -> (class_name, mult, end_name, agg, read_only)."""
    c_match = re.match(r'\s*' + _NAME_PAT, line)
    class_name = _extract_name(c_match.group(1), c_match.group(2)) if c_match else ""

    m_match = re.search(r'\[([^\]]+)\]', line)
    mult = m_match.group(1).strip() if m_match else "1..1"

    d_match = re.search(r'\(([^)]+)\)', line)
    end_name: Optional[str] = None
    agg = "none"
    is_read_only = False

    if d_match:
        parts = [p.strip() for p in d_match.group(1).split(",")]
        for p in parts:
            p_low = p.lower()
            if p_low in ("composite", "shared", "none"):
                agg = p_low
            elif p_low in ("readonly", "isreadonly"):
                is_read_only = True
            elif not end_name and p:
                end_name = p.strip('"')

    return class_name, mult, end_name, agg, is_read_only


def _parse_class_header(header: str) -> Optional[Tuple[str, str, Dict[str, Any], List[str]]]:
    """Parse '<stereotype> <Name> [opts] (extends <P1>, <P2>)?'."""
    m = re.match(
        r'^([a-zA-Z_]\w*)\s+' + _NAME_PAT + r'(?:\s*\[([^\]]*)\])?(?:\s+extends\s+([^;{]+))?\s*$',
        header.strip(),
    )
    if not m:
        return None
    st_raw = m.group(1)
    c_name = _extract_name(m.group(2), m.group(3))
    opts = _parse_options(m.group(4) or "")
    extends_raw = m.group(5)
    parents = _parse_name_list(extends_raw) if extends_raw else []
    return st_raw, c_name, opts, parents


def parse_dsl(dsl_text: str) -> OntoUMLModel:
    """Parse OUML DSL text into an OntoUMLModel object."""
    clean_text = _strip_comments(dsl_text)

    # 1. Package (quoted or unquoted)
    pkg_match = re.search(r'^\s*package\s+' + _NAME_PAT + r'(?:\s*\[([^\]]*)\])?', clean_text, re.MULTILINE)
    if pkg_match:
        pkg_name = _extract_name(pkg_match.group(1), pkg_match.group(2))
        pkg_opts = _parse_options(pkg_match.group(3) or "")
        pkg_id = pkg_opts.get("id") or str(uuid.uuid4())
    else:
        pkg_name = "Untitled"
        pkg_id = str(uuid.uuid4())

    model = OntoUMLModel(id=pkg_id, name=pkg_name)
    classes_by_name: Dict[str, OntoUMLClass] = {}

    pos = 0
    length = len(clean_text)

    while pos < length:
        while pos < length and clean_text[pos] in " \t\r\n;":
            pos += 1
        if pos >= length:
            break

        if re.match(r'package\s+', clean_text[pos:]):
            line_end = clean_text.find("\n", pos)
            pos = line_end + 1 if line_end != -1 else length
            continue

        brace_open = _find_outside_quotes(clean_text, "{", pos)
        newline = clean_text.find("\n", pos)

        # Single-line statement without braces
        if brace_open == -1 or (newline != -1 and newline < brace_open):
            line = clean_text[pos:newline if newline != -1 else length].strip()
            pos = newline + 1 if newline != -1 else length
            if not line:
                continue

            # Note: note [opts] "text"
            note_match = re.match(r'^note(?:\s*\[([^\]]*)\])?\s*"((?:\\.|[^"\\])*)"\s*$', line)
            if note_match:
                n_opts = _parse_options(note_match.group(1) or "")
                n_id = n_opts.get("id") or str(uuid.uuid4())
                n_bounds = n_opts.get("bounds")
                n_text = note_match.group(2).replace('\\"', '"').replace("\\\\", "\\")
                model.notes.append(OntoUMLNote(id=n_id, text=n_text, bounds=n_bounds))
                continue

            # Standalone class
            parsed_cls = _parse_class_header(line)
            if parsed_cls:
                st_raw, c_name, opts, parents = parsed_cls
                c_id = opts.get("id") or str(uuid.uuid4())
                is_abs = bool(opts.get("abstract", False))
                bounds = opts.get("bounds")
                st_title = normalize_class_stereotype(st_raw)
                ontocls = OntoUMLClass(
                    id=c_id,
                    name=c_name,
                    stereotype=st_title,
                    is_abstract=is_abs,
                    generalizations=parents,
                    bounds=bounds,
                    uml_type="DataType" if (st_title or "").lower() == "datatype" else "Class",
                )
                classes_by_name[c_name] = ontocls
                model.classes.append(ontocls)
            continue

        # Block: header { body }
        brace_end = _find_matching_brace(clean_text, brace_open)
        if brace_end == -1:
            break

        header = clean_text[pos:brace_open].strip()
        body = clean_text[brace_open + 1:brace_end].strip()
        pos = brace_end + 1

        # 1) GeneralizationSet block
        gs_match = re.match(
            r'^generalizationSet(?:\s+' + _NAME_PAT + r')?(?:\s*\[([^\]]*)\])?(?:\s+on\s+' + _NAME_PAT + r')?\s*$',
            header,
        )
        if gs_match:
            gs_name = _extract_name(gs_match.group(1), gs_match.group(2)) or "GS"
            gs_opts = _parse_options(gs_match.group(3) or "")
            general_cls = _extract_name(gs_match.group(4), gs_match.group(5)) or None
            gs_id = gs_opts.get("id") or str(uuid.uuid4())

            disjoint = bool(re.search(r'disjoint\s*:\s*true', body, re.IGNORECASE))
            complete = bool(re.search(r'(?:complete|covering)\s*:\s*true', body, re.IGNORECASE))

            gens: List[str] = []
            gens_match = re.search(r'generalizations\s*:\s*\[([^\]]*)\]', body)
            if gens_match:
                gens = _parse_name_list(gens_match.group(1))

            model.generalization_sets.append(
                OntoUMLGeneralizationSet(
                    id=gs_id,
                    name=gs_name,
                    general_classifier=general_cls,
                    is_disjoint=disjoint,
                    is_complete=complete,
                    generalizations=gens,
                )
            )
            continue

        # 2) Association block
        first_word = header.split()[0].lower() if header.split() else ""
        if first_word in ASSOCIATION_STEREOTYPES or re.search(r'^\s*from\s*:', body, re.MULTILINE):
            assoc_match = re.match(
                r'^([a-zA-Z_]\w*)(?:\s+' + _NAME_PAT + r')?(?:\s*\[([^\]]*)\])?\s*$',
                header,
            )
            st_raw = assoc_match.group(1) if assoc_match else "association"
            a_name = _extract_name(assoc_match.group(2), assoc_match.group(3)) if assoc_match else ""
            a_opts = _parse_options(assoc_match.group(4) or "") if assoc_match else {}

            a_id = a_opts.pop("id", str(uuid.uuid4()))
            tags = a_opts

            s_end: Optional[OntoUMLEnd] = None
            t_end: Optional[OntoUMLEnd] = None

            for bline in body.splitlines():
                bline = bline.strip()
                from_match = re.match(r'^from:?\s*(.*)', bline)
                to_match = re.match(r'^to:?\s*(.*)', bline)
                if from_match:
                    c_name, mult, e_name, agg, ro = _parse_end_line(from_match.group(1))
                    s_end = OntoUMLEnd(
                        id=str(uuid.uuid4()),
                        name=e_name,
                        class_name=c_name,
                        multiplicity=mult,
                        aggregation=agg,
                        is_read_only=ro,
                    )
                elif to_match:
                    c_name, mult, e_name, agg, ro = _parse_end_line(to_match.group(1))
                    t_end = OntoUMLEnd(
                        id=str(uuid.uuid4()),
                        name=e_name,
                        class_name=c_name,
                        multiplicity=mult,
                        aggregation=agg,
                        is_read_only=ro,
                    )

            st_title = normalize_association_stereotype(st_raw)
            model.associations.append(
                OntoUMLAssociation(
                    id=a_id,
                    name=a_name or None,
                    stereotype=st_title,
                    source_end=s_end,
                    target_end=t_end,
                    tags=tags,
                )
            )
            continue

        # 3) Class block with attributes
        parsed_cls = _parse_class_header(header)
        if parsed_cls:
            st_raw, c_name, opts, parents = parsed_cls
            c_id = opts.get("id") or str(uuid.uuid4())
            is_abs = bool(opts.get("abstract", False))
            bounds = opts.get("bounds")

            attributes: List[OntoUMLAttribute] = []
            for bline in body.splitlines():
                bline = bline.strip()
                if not bline:
                    continue
                if bline.startswith("attribute"):
                    a_match = re.match(
                        r'attribute\s+' + _NAME_PAT + r'(?:\s*\[([^\]]*)\])?(?:\s*:\s*' + _NAME_PAT + r')?',
                        bline,
                    )
                    if a_match:
                        aname = _extract_name(a_match.group(1), a_match.group(2))
                        amult = a_match.group(3)
                        atype = _extract_name(a_match.group(4), a_match.group(5)) or None
                        low, up = OntoUMLEnd.parse_multiplicity(amult) if amult else (1, 1)
                        attributes.append(
                            OntoUMLAttribute(
                                id=str(uuid.uuid4()),
                                name=aname,
                                type_name=atype,
                                lower=low,
                                upper=up,
                            )
                        )

            st_title = normalize_class_stereotype(st_raw)
            ontocls = OntoUMLClass(
                id=c_id,
                name=c_name,
                stereotype=st_title,
                is_abstract=is_abs,
                attributes=attributes,
                generalizations=parents,
                bounds=bounds,
                uml_type="DataType" if (st_title or "").lower() == "datatype" else "Class",
            )
            classes_by_name[c_name] = ontocls
            model.classes.append(ontocls)

    # Resolve class_id for association ends
    for assoc in model.associations:
        if assoc.source_end and assoc.source_end.class_name:
            c = classes_by_name.get(assoc.source_end.class_name)
            if c:
                assoc.source_end.class_id = c.id
        if assoc.target_end and assoc.target_end.class_name:
            c = classes_by_name.get(assoc.target_end.class_name)
            if c:
                assoc.target_end.class_id = c.id

    model.build_indexes()
    return model


# Standard aliases
dumps = format_dsl
loads = parse_dsl


def to_json(model: OntoUMLModel) -> str:
    """Exports model as structured JSON."""
    data = {
        "id": model.id,
        "name": model.name,
        "classes": [
            {
                "id": c.id,
                "name": c.name,
                "stereotype": c.stereotype,
                "is_abstract": c.is_abstract,
                "is_datatype": c.is_datatype(),
                "attributes": [
                    {
                        "id": a.id,
                        "name": a.name,
                        "type": a.type_name,
                        "multiplicity": a.multiplicity_str(),
                    }
                    for a in c.attributes
                ],
                "generalizations": c.generalizations,
                "bounds": c.bounds,
            }
            for c in model.classes
        ],
        "generalization_sets": [
            {
                "id": gs.id,
                "name": gs.name,
                "general_classifier": gs.general_classifier,
                "is_disjoint": gs.is_disjoint,
                "is_complete": gs.is_complete,
                "generalizations": gs.generalizations,
            }
            for gs in model.generalization_sets
        ],
        "associations": [
            {
                "id": a.id,
                "name": a.name,
                "stereotype": a.stereotype,
                "tags": a.tags,
                "source": {
                    "class": a.source_end.class_name if a.source_end else None,
                    "mult": a.source_end.multiplicity_str() if a.source_end else None,
                    "role": a.source_end.name if a.source_end else None,
                    "aggregation": a.source_end.aggregation if a.source_end else "none",
                    "is_read_only": a.source_end.is_read_only if a.source_end else False,
                },
                "target": {
                    "class": a.target_end.class_name if a.target_end else None,
                    "mult": a.target_end.multiplicity_str() if a.target_end else None,
                    "role": a.target_end.name if a.target_end else None,
                    "aggregation": a.target_end.aggregation if a.target_end else "none",
                    "is_read_only": a.target_end.is_read_only if a.target_end else False,
                },
            }
            for a in model.associations
        ],
        "notes": [
            {"id": n.id, "text": n.text, "bounds": n.bounds}
            for n in model.notes
        ],
    }
    return json.dumps(data, indent=2, ensure_ascii=False)
