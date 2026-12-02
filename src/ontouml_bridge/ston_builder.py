"""OntoUML Bridge - OpenPonk STON Diagram Builder

Generates valid OpenPonk STON v2 diagram strings (*.ston) from OntoUMLModel data structures,
compatible with OpenPonk's OPStonDiagramSerializer (minImportVersion=1..maxImportVersion=3),
with automatic collision-free layout calculation for newly added classes.
"""

from __future__ import annotations

import uuid
from typing import Dict, List, Optional, Tuple

from .model import OntoUMLClass, OntoUMLModel


def _fmt_num(val: float) -> str:
    fval = float(val)
    return str(int(fval)) if fval.is_integer() else str(round(fval, 2))


def _boxes_intersect(
    b1: Tuple[float, float, float, float],
    b2: Tuple[float, float, float, float],
    gap: float = 40.0,
) -> bool:
    """Check whether two bounding boxes intersect including an outer margin gap."""
    x1, y1, w1, h1 = b1
    x2, y2, w2, h2 = b2
    if x1 + w1 + gap <= x2 or x2 + w2 + gap <= x1:
        return False
    if y1 + h1 + gap <= y2 or y2 + h2 + gap <= y1:
        return False
    return True


def _auto_layout(
    model: OntoUMLModel,
    default_w: float = 100.0,
    default_h: float = 60.0,
    col_width: float = 240.0,
    row_height: float = 150.0,
    cols: int = 3,
) -> Dict[str, Tuple[float, float, float, float]]:
    """Generate bounds for all classes, keeping existing bounds intact,
    and computing collision-free coordinates for any newly added classes without bounds.
    """
    layout: Dict[str, Tuple[float, float, float, float]] = {}
    occupied: List[Tuple[float, float, float, float]] = []

    unplaced_classes: List[OntoUMLClass] = []
    for cls in model.classes:
        if cls.bounds:
            layout[cls.id] = cls.bounds
            occupied.append(cls.bounds)
        else:
            unplaced_classes.append(cls)

    for note in model.notes:
        if note.bounds:
            occupied.append(note.bounds)

    if not unplaced_classes:
        return layout

    if occupied:
        min_x = min(b[0] for b in occupied)
        max_y = max(b[1] + b[3] for b in occupied)
        start_x = min_x
        start_y = max_y + 80.0
    else:
        start_x = -300.0
        start_y = -200.0

    slot_index = 0
    for cls in unplaced_classes:
        placed = False
        while not placed:
            col = slot_index % cols
            row = slot_index // cols
            candidate = (start_x + col * col_width, start_y + row * row_height, default_w, default_h)
            slot_index += 1

            if not any(_boxes_intersect(candidate, occ) for occ in occupied):
                layout[cls.id] = candidate
                occupied.append(candidate)
                placed = True

    return layout


def _compute_edge_waypoints(
    src_bounds: Tuple[float, float, float, float],
    tgt_bounds: Tuple[float, float, float, float],
) -> List[Tuple[float, float]]:
    """Compute 2-point straight line waypoints connecting centers of two bounding boxes."""
    s_x, s_y, s_w, s_h = src_bounds
    t_x, t_y, t_w, t_h = tgt_bounds

    sc_x = s_x + s_w / 2.0
    sc_y = s_y + s_h / 2.0
    tc_x = t_x + t_w / 2.0
    tc_y = t_y + t_h / 2.0

    return [(round(sc_x, 1), round(sc_y, 1)), (round(tc_x, 1), round(tc_y, 1))]


def _normalize_hex_uuid(raw_id: Optional[str]) -> str:
    if raw_id:
        candidate = raw_id.replace("-", "").strip().lower()
        if len(candidate) == 32 and all(c in "0123456789abcdef" for c in candidate):
            return candidate
        return uuid.uuid5(uuid.NAMESPACE_OID, raw_id).hex
    return uuid.uuid4().hex


def build_ston(model: OntoUMLModel, include_associations: bool = False) -> str:
    """Generate valid STON v2 diagram representation for OpenPonk."""
    layout = _auto_layout(model)

    min_x = float("inf")
    min_y = float("inf")
    max_x = float("-inf")
    max_y = float("-inf")

    for x, y, w, h in layout.values():
        min_x = min(min_x, x)
        min_y = min(min_y, y)
        max_x = max(max_x, x + w)
        max_y = max(max_y, y + h)

    for note in model.notes:
        if note.bounds:
            nx, ny, nw, nh = note.bounds
            min_x = min(min_x, nx)
            min_y = min(min_y, ny)
            max_x = max(max_x, nx + nw)
            max_y = max(max_y, ny + nh)

    if min_x == float("inf"):
        min_x, min_y, max_x, max_y = -300.0, -200.0, 300.0, 200.0

    diag_w = max(400.0, max_x - min_x + 100.0)
    diag_h = max(300.0, max_y - min_y + 100.0)
    diag_x = min_x - 50.0
    diag_y = min_y - 50.0

    center_x = diag_x + diag_w / 2.0
    center_y = diag_y + diag_h / 2.0

    lines: List[str] = [
        "OPOpenPonkDiagram {",
        "\t#modelElements : [",
        f"\t\t'{model.id}'",
        "\t],",
        "\t#targetEdges : [ ],",
        "\t#sourceEdges : [ ],",
    ]

    owned_snippets: List[str] = []

    # 1. Class Shapes
    for cls in model.classes:
        bx, by, bw, bh = layout[cls.id]
        shape_lines = [
            "\t\tOPUmlClassShape {",
            "\t\t\t#modelElements : [",
            f"\t\t\t\t'{cls.id}'",
            "\t\t\t],",
            "\t\t\t#owningElement : @1,",
            "\t\t\t#targetEdges : [ ],",
            "\t\t\t#sourceEdges : [ ],",
            "\t\t\t#ownedElements : [ ],",
            "\t\t\t#bounds : OPNodeBounds {",
            f"\t\t\t\t#x : {_fmt_num(bx)},",
            f"\t\t\t\t#y : {_fmt_num(by)},",
            f"\t\t\t\t#width : {_fmt_num(bw)},",
            f"\t\t\t\t#height : {_fmt_num(bh)}",
            "\t\t\t}",
            "\t\t}",
        ]
        owned_snippets.append("\n".join(shape_lines))

    # 2. Association Shapes
    if include_associations:
        class_by_name = {c.name: c for c in model.classes}

        def get_class_bounds(id_or_name: Optional[str]) -> Optional[Tuple[float, float, float, float]]:
            if not id_or_name:
                return None
            if id_or_name in layout:
                return layout[id_or_name]
            if id_or_name in class_by_name:
                return layout.get(class_by_name[id_or_name].id)
            return None

        for assoc in model.associations:
            s_id = assoc.source_end.class_id if assoc.source_end else None
            t_id = assoc.target_end.class_id if assoc.target_end else None

            s_bounds = get_class_bounds(s_id) or get_class_bounds(assoc.source_end.class_name if assoc.source_end else None)
            t_bounds = get_class_bounds(t_id) or get_class_bounds(assoc.target_end.class_name if assoc.target_end else None)

            if assoc.points:
                pts = assoc.points
            elif s_bounds and t_bounds:
                pts = _compute_edge_waypoints(s_bounds, t_bounds)
            else:
                pts = [(0.0, 0.0), (100.0, 100.0)]

            wp_lines = [f"\t\t\t\tPoint [ {_fmt_num(px)}, {_fmt_num(py)} ]" for px, py in pts]

            shape_lines = [
                "\t\tOPUmlAssociationShape {",
                "\t\t\t#modelElements : [",
                f"\t\t\t\t'{assoc.id}'",
                "\t\t\t],",
                "\t\t\t#owningElement : @1,",
                "\t\t\t#targetEdges : [ ],",
                "\t\t\t#sourceEdges : [ ],",
                "\t\t\t#ownedElements : [ ],",
                "\t\t\t#waypoints : [",
                ",\n".join(wp_lines),
                "\t\t\t]",
                "\t\t}",
            ]
            owned_snippets.append("\n".join(shape_lines))

    # 3. Notes
    for note in model.notes:
        nx, ny, nw, nh = note.bounds if note.bounds else (-200.0, -100.0, 200.0, 80.0)
        n_uuid = _normalize_hex_uuid(note.id)
        escaped_text = note.text.replace("'", "''")

        shape_lines = [
            "\t\tOPNote {",
            "\t\t\t#modelElements : [ ],",
            "\t\t\t#owningElement : @1,",
            "\t\t\t#targetEdges : [ ],",
            "\t\t\t#sourceEdges : [ ],",
            "\t\t\t#ownedElements : [ ],",
            "\t\t\t#bounds : OPNodeBounds {",
            f"\t\t\t\t#x : {_fmt_num(nx)},",
            f"\t\t\t\t#y : {_fmt_num(ny)},",
            f"\t\t\t\t#width : {_fmt_num(nw)},",
            f"\t\t\t\t#height : {_fmt_num(nh)}",
            "\t\t\t},",
            "\t\t\t#uuid : UUID {",
            f"\t\t\t\t#uuidData : ByteArray [ '{n_uuid}' ]",
            "\t\t\t},",
            f"\t\t\t#text : '{escaped_text}'",
            "\t\t}",
        ]
        owned_snippets.append("\n".join(shape_lines))

    if owned_snippets:
        lines.append("\t#ownedElements : [")
        lines.append(",\n".join(owned_snippets))
        lines.append("\t],")
    else:
        lines.append("\t#ownedElements : [ ],")

    lines.extend([
        "\t#bounds : OPNodeBounds {",
        f"\t\t#x : {_fmt_num(diag_x)},",
        f"\t\t#y : {_fmt_num(diag_y)},",
        f"\t\t#width : {_fmt_num(diag_w)},",
        f"\t\t#height : {_fmt_num(diag_h)}",
        "\t},",
        "\t#isOpen : true,",
        "\t#isSelected : true,",
        "\t#camera : OPDiagramCamera {",
        "\t\t#scale : 0.75,",
        f"\t\t#position : Point [ {_fmt_num(center_x)}, {_fmt_num(center_y)} ]",
        "\t}",
        "}",
    ])

    return "\n".join(lines) + "\n"
