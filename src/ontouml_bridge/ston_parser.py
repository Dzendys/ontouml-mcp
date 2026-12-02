"""OntoUML Bridge - OpenPonk STON Diagram Parser

Parses Smalltalk Object Notation (STON) diagram files (*.ston) across STON
versions 1, 2, and 3 (including OPEdgeEndpointAnchor, sourceAnchor, targetAnchor,
and nested edges) and maps visual layout information back to OntoUMLModel elements.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple, Union

from .model import OntoUMLModel, OntoUMLNote


class STONParser:
    """Parser for Smalltalk Object Notation (STON)."""

    def __init__(self, text: str):
        self.text = text
        self.pos = 0
        self.length = len(text)
        self.objects: List[Any] = []  # 1-based indexed

    def skip_whitespace_and_comments(self) -> None:
        while self.pos < self.length:
            c = self.text[self.pos]
            if c in " \t\r\n":
                self.pos += 1
            elif c == '"':  # Smalltalk comment
                self.pos += 1
                while self.pos < self.length and self.text[self.pos] != '"':
                    self.pos += 1
                if self.pos < self.length:
                    self.pos += 1
            else:
                break

    def parse(self) -> Any:
        return self.parse_value()

    def parse_value(self) -> Any:
        self.skip_whitespace_and_comments()
        if self.pos >= self.length:
            return None
        c = self.text[self.pos]
        if c == "@":
            return self.parse_reference()
        if c == "'":
            return self.parse_string()
        if c == "#":
            return self.parse_symbol()
        if c == "[":
            return self.parse_list()
        if c == "{":
            return self.parse_map()
        if c in "-+0123456789":
            return self.parse_number()
        if c.isalpha() or c == "_":
            ident = self.parse_identifier()
            if ident == "true":
                return True
            if ident == "false":
                return False
            if ident == "nil":
                return None
            return self.parse_class_instance(ident)
        raise ValueError(f"Unexpected char '{c}' at position {self.pos}")

    def parse_reference(self) -> Dict[str, Any]:
        self.pos += 1  # skip @
        start = self.pos
        while self.pos < self.length and self.text[self.pos].isdigit():
            self.pos += 1
        ref_id = int(self.text[start:self.pos])
        return {"__type__": "STONReference", "index": ref_id}

    def parse_symbol(self) -> str:
        self.pos += 1  # skip #
        if self.pos < self.length and self.text[self.pos] == "'":
            return self.parse_string()
        start = self.pos
        while self.pos < self.length and (
            self.text[self.pos].isalnum() or self.text[self.pos] in "_-./:"
        ):
            self.pos += 1
        return self.text[start:self.pos]

    def parse_identifier(self) -> str:
        start = self.pos
        while self.pos < self.length and (self.text[self.pos].isalnum() or self.text[self.pos] in "_"):
            self.pos += 1
        return self.text[start:self.pos]

    def parse_string(self) -> str:
        self.pos += 1  # skip '
        chars: List[str] = []
        while self.pos < self.length:
            c = self.text[self.pos]
            if c == "'":
                if self.pos + 1 < self.length and self.text[self.pos + 1] == "'":
                    chars.append("'")
                    self.pos += 2
                else:
                    self.pos += 1
                    break
            elif c == "\\":
                if self.pos + 1 < self.length and self.text[self.pos + 1] in ("'", "\\", "n", "r", "t"):
                    nxt = self.text[self.pos + 1]
                    chars.append({"'": "'", "\\": "\\", "n": "\n", "r": "\r", "t": "\t"}[nxt])
                    self.pos += 2
                else:
                    chars.append(c)
                    self.pos += 1
            else:
                chars.append(c)
                self.pos += 1
        return "".join(chars)

    def parse_number(self) -> Union[int, float]:
        start = self.pos
        if self.text[self.pos] in "-+":
            self.pos += 1
        is_float = False
        while self.pos < self.length and (self.text[self.pos].isdigit() or self.text[self.pos] in ".eE-+"):
            if self.text[self.pos] == ".":
                if self.pos + 1 < self.length and self.text[self.pos + 1].isdigit():
                    is_float = True
                    self.pos += 1
                else:
                    break
            elif self.text[self.pos] in "eE":
                is_float = True
                self.pos += 1
                if self.pos < self.length and self.text[self.pos] in "-+":
                    self.pos += 1
            else:
                self.pos += 1
        num_str = self.text[start:self.pos]
        return float(num_str) if is_float else int(num_str)

    def parse_list(self) -> List[Any]:
        self.pos += 1  # skip [
        items: List[Any] = []
        self.objects.append(items)
        while True:
            self.skip_whitespace_and_comments()
            if self.pos >= self.length or self.text[self.pos] == "]":
                if self.pos < self.length:
                    self.pos += 1
                break
            item = self.parse_value()
            items.append(item)
            self.skip_whitespace_and_comments()
            if self.pos < self.length and self.text[self.pos] == ",":
                self.pos += 1
        return items

    def parse_map(self) -> Dict[Any, Any]:
        self.pos += 1  # skip {
        d: Dict[Any, Any] = {}
        self.objects.append(d)
        while True:
            self.skip_whitespace_and_comments()
            if self.pos >= self.length or self.text[self.pos] == "}":
                if self.pos < self.length:
                    self.pos += 1
                break
            key = self.parse_value()
            self.skip_whitespace_and_comments()
            if self.pos < self.length and self.text[self.pos] == ":":
                self.pos += 1
            val = self.parse_value()
            if isinstance(key, (str, int, float, bool)) or key is None:
                d[key] = val
            self.skip_whitespace_and_comments()
            if self.pos < self.length and self.text[self.pos] == ",":
                self.pos += 1
        return d

    def parse_class_instance(self, class_name: str) -> Dict[str, Any]:
        self.skip_whitespace_and_comments()
        if self.pos >= self.length:
            return {"__class__": class_name}
        c = self.text[self.pos]
        if c == "{":
            self.pos += 1
            obj: Dict[str, Any] = {"__class__": class_name}
            self.objects.append(obj)
            while True:
                self.skip_whitespace_and_comments()
                if self.pos >= self.length or self.text[self.pos] == "}":
                    if self.pos < self.length:
                        self.pos += 1
                    break
                key = self.parse_value()
                self.skip_whitespace_and_comments()
                if self.pos < self.length and self.text[self.pos] == ":":
                    self.pos += 1
                val = self.parse_value()
                if isinstance(key, str):
                    obj[key] = val
                self.skip_whitespace_and_comments()
                if self.pos < self.length and self.text[self.pos] == ",":
                    self.pos += 1
            return obj
        if c == "[":
            self.pos += 1
            obj = {"__class__": class_name, "__items__": []}
            self.objects.append(obj)
            while True:
                self.skip_whitespace_and_comments()
                if self.pos >= self.length or self.text[self.pos] == "]":
                    if self.pos < self.length:
                        self.pos += 1
                    break
                val = self.parse_value()
                obj["__items__"].append(val)
                self.skip_whitespace_and_comments()
                if self.pos < self.length and self.text[self.pos] == ",":
                    self.pos += 1
            return obj
        raise ValueError(f"Expected {{ or [ after class {class_name} at pos {self.pos}")

    def resolve(self, item: Any, _seen: Optional[Set[int]] = None) -> Any:
        """Resolve a STONReference to its actual object with cycle protection."""
        if isinstance(item, dict) and item.get("__type__") == "STONReference":
            idx = item["index"]
            seen = _seen if _seen is not None else set()
            if idx in seen:
                return None
            if 1 <= idx <= len(self.objects):
                seen.add(idx)
                return self.resolve(self.objects[idx - 1], seen)
            return None
        return item


def _extract_bounds(bounds_obj: Any, parser: STONParser) -> Optional[Tuple[float, float, float, float]]:
    """Extract (x, y, width, height) tuple from an OPNodeBounds object."""
    resolved = parser.resolve(bounds_obj)
    if isinstance(resolved, dict):
        x = float(resolved.get("x", 0))
        y = float(resolved.get("y", 0))
        w = float(resolved.get("width", 100))
        h = float(resolved.get("height", 60))
        return (x, y, w, h)
    return None


def _extract_waypoints(waypoints_obj: Any, parser: STONParser) -> List[Tuple[float, float]]:
    """Extract list of (x, y) coordinates from waypoints list."""
    points: List[Tuple[float, float]] = []
    resolved = parser.resolve(waypoints_obj)
    if isinstance(resolved, list):
        for pt in resolved:
            pt_resolved = parser.resolve(pt)
            if isinstance(pt_resolved, dict) and pt_resolved.get("__class__") == "Point":
                items = pt_resolved.get("__items__", [])
                if len(items) >= 2:
                    points.append((float(items[0]), float(items[1])))
    return points


def _extract_model_element_ids(item: Dict[str, Any], parser: STONParser) -> List[str]:
    me_list = parser.resolve(item.get("modelElements", []))
    if not isinstance(me_list, list):
        return []
    result: List[str] = []
    for entry in me_list:
        resolved = parser.resolve(entry)
        if isinstance(resolved, str):
            result.append(resolved)
    return result


def apply_ston_to_model(ston_content: str | bytes, model: OntoUMLModel) -> None:
    """Parse STON v1/v2/v3 diagram and populate bounds, waypoints, and notes in OntoUMLModel."""
    if isinstance(ston_content, bytes):
        text = ston_content.decode("utf-8")
    else:
        text = ston_content

    parser = STONParser(text)
    root = parser.parse()

    if not isinstance(root, dict) or root.get("__class__") != "OPOpenPonkDiagram":
        return

    owned_elements = parser.resolve(root.get("ownedElements", []))
    if not isinstance(owned_elements, list):
        return

    class_by_id = {cls.id: cls for cls in model.classes}
    assoc_by_id = {assoc.id: assoc for assoc in model.associations}

    # Iterate all parsed objects so shapes nested inside sourceEdges/targetEdges/anchors
    # (STON v2 and v3) are discovered uniformly.
    for item in parser.objects:
        if not isinstance(item, dict):
            continue
        cls_type = item.get("__class__")

        if cls_type in ("OPUmlClassShape", "OPUmlDataTypeShape", "OPUmlClassifierShape"):
            bounds = _extract_bounds(item.get("bounds"), parser)
            if bounds:
                for me in _extract_model_element_ids(item, parser):
                    if me in class_by_id:
                        class_by_id[me].bounds = bounds

        elif cls_type == "OPUmlAssociationShape":
            pts = _extract_waypoints(item.get("waypoints"), parser)
            if pts:
                for me in _extract_model_element_ids(item, parser):
                    if me in assoc_by_id:
                        assoc_by_id[me].points = pts

        elif cls_type == "OPNote":
            note_text = item.get("text")
            if note_text is None:
                note_text = ""
            bounds = _extract_bounds(item.get("bounds"), parser)
            uuid_obj = parser.resolve(item.get("uuid"))
            note_id = ""
            if isinstance(uuid_obj, dict):
                if "__items__" in uuid_obj and uuid_obj["__items__"]:
                    note_id = str(uuid_obj["__items__"][0])
                else:
                    bdata = parser.resolve(uuid_obj.get("uuidData"))
                    if isinstance(bdata, dict) and "__items__" in bdata and bdata["__items__"]:
                        note_id = str(bdata["__items__"][0])
            note = OntoUMLNote(id=note_id, text=str(note_text), bounds=bounds)
            if not any(n.text == note.text for n in model.notes):
                model.notes.append(note)
