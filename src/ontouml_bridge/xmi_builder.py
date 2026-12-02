"""OntoUML Bridge - OMG UML 2.5 / XMI Builder

Generates valid model.xml in OpenPonk OntoUML format from OntoUMLModel data structures.
Emits uml:DataType for Datatype/DataType classes (never invalid <OntoUML:Datatype>),
preserves isReadOnly on ownedEnd, and emits memberEnd in OpenPonk order (source first, target second).
"""

from __future__ import annotations

import uuid
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Tuple
from xml.dom import minidom

from .dsl import normalize_association_stereotype, normalize_class_stereotype
from .model import (
    OntoUMLAssociation,
    OntoUMLClass,
    OntoUMLEnd,
    OntoUMLModel,
)

XMI_NS = "http://www.omg.org/spec/XMI/20110701"
UML_NS = "http://www.omg.org/spec/UML/20110701"
ONTOUML_NS = "http://www.openponk.org/OntoUML/0.1#_0"


def _ensure_id(val: Optional[str]) -> str:
    return val if val else str(uuid.uuid4())


def _emit_multiplicity(elem: ET.Element, lower: int, upper: int) -> None:
    if lower == 0:
        ET.SubElement(
            elem,
            "lowerValue",
            {
                f"{{{XMI_NS}}}type": "uml:LiteralInteger",
                f"{{{XMI_NS}}}id": str(uuid.uuid4()),
            },
        )
    elif lower != 1:
        ET.SubElement(
            elem,
            "lowerValue",
            {
                f"{{{XMI_NS}}}type": "uml:LiteralInteger",
                f"{{{XMI_NS}}}id": str(uuid.uuid4()),
                "value": str(lower),
            },
        )

    if upper == -1:
        ET.SubElement(
            elem,
            "upperValue",
            {
                f"{{{XMI_NS}}}type": "uml:LiteralUnlimitedNatural",
                f"{{{XMI_NS}}}id": str(uuid.uuid4()),
                "value": "*",
            },
        )
    elif upper != 1:
        ET.SubElement(
            elem,
            "upperValue",
            {
                f"{{{XMI_NS}}}type": "uml:LiteralUnlimitedNatural",
                f"{{{XMI_NS}}}id": str(uuid.uuid4()),
                "value": str(upper),
            },
        )


def build_xmi(model: OntoUMLModel, pretty: bool = False) -> str:
    """Generate valid model.xml string matching OpenPonk format."""
    model_id = _ensure_id(model.id)
    model_name = model.name or "Model"

    # Ensure every class has a stable ID
    resolved_class_ids: Dict[int, str] = {}
    class_by_id: Dict[str, OntoUMLClass] = {}
    class_by_name: Dict[str, OntoUMLClass] = {}
    for idx, cls in enumerate(model.classes):
        cid = _ensure_id(cls.id)
        resolved_class_ids[idx] = cid
        class_by_id[cid] = cls
        if cls.name:
            class_by_name[cls.name] = cls

    assoc_by_id: Dict[str, OntoUMLAssociation] = {}
    assoc_by_name: Dict[str, OntoUMLAssociation] = {}
    for assoc in model.associations:
        if assoc.id:
            assoc_by_id[assoc.id] = assoc
        if assoc.name:
            assoc_by_name[assoc.name] = assoc

    def resolve_class_id(id_or_name: str) -> str:
        if id_or_name in class_by_id:
            return id_or_name
        if id_or_name in class_by_name:
            return _ensure_id(class_by_name[id_or_name].id)
        if id_or_name in assoc_by_id:
            return id_or_name
        if id_or_name in assoc_by_name:
            return _ensure_id(assoc_by_name[id_or_name].id)
        return id_or_name

    ET.register_namespace("uml", UML_NS)
    ET.register_namespace("xmi", XMI_NS)
    ET.register_namespace("OntoUML", ONTOUML_NS)

    root = ET.Element(f"{{{XMI_NS}}}XMI")

    pkg = ET.SubElement(
        root,
        f"{{{UML_NS}}}Package",
        {
            f"{{{XMI_NS}}}type": "uml:Package",
            f"{{{XMI_NS}}}id": model_id,
            "name": model_name,
        },
    )

    gen_ids: Dict[Tuple[str, str], str] = {}
    genset_gens: Dict[str, List[str]] = {}
    resolved_gs_ids: List[str] = []

    for gs in model.generalization_sets:
        gs_id = _ensure_id(gs.id)
        resolved_gs_ids.append(gs_id)
        genset_gens[gs_id] = []
        gen_parent_id = resolve_class_id(gs.general_classifier) if gs.general_classifier else None
        for spec in gs.generalizations:
            child_id = resolve_class_id(spec)
            if gen_parent_id:
                gid = gen_ids.get((child_id, gen_parent_id)) or str(uuid.uuid4())
                gen_ids[(child_id, gen_parent_id)] = gid
                genset_gens[gs_id].append(gid)

    # 1. Package elements: Classes & DataTypes
    for idx, cls in enumerate(model.classes):
        cid = resolved_class_ids[idx]
        if cls.is_datatype():
            ut = (cls.uml_type or "").strip()
            if ut in ("PrimitiveType", "uml:PrimitiveType"):
                xmi_type = "uml:PrimitiveType"
            elif ut in ("Enumeration", "uml:Enumeration"):
                xmi_type = "uml:Enumeration"
            else:
                xmi_type = "uml:DataType"
        else:
            xmi_type = "uml:Class"

        class_attrib = {
            f"{{{XMI_NS}}}type": xmi_type,
            f"{{{XMI_NS}}}id": cid,
            "name": cls.name,
        }
        if cls.is_abstract:
            class_attrib["isAbstract"] = "true"

        class_elem = ET.SubElement(pkg, "packagedElement", class_attrib)

        # Attributes
        for attr in cls.attributes:
            aid = _ensure_id(attr.id)
            attr_attrib = {
                f"{{{XMI_NS}}}type": "uml:Property",
                f"{{{XMI_NS}}}id": aid,
                "name": attr.name,
            }
            if attr.type_name and attr.type_name in class_by_name:
                attr_attrib["type"] = _ensure_id(class_by_name[attr.type_name].id)

            attr_elem = ET.SubElement(class_elem, "ownedAttribute", attr_attrib)
            if attr.lower != 1 or attr.upper != 1:
                _emit_multiplicity(attr_elem, attr.lower, attr.upper)

        # Generalizations
        for parent_ref in cls.generalizations:
            parent_id = resolve_class_id(parent_ref)
            gid = gen_ids.get((cid, parent_id)) or str(uuid.uuid4())
            gen_attrib = {
                f"{{{XMI_NS}}}type": "uml:Generalization",
                f"{{{XMI_NS}}}id": gid,
                "general": parent_id,
            }
            matching_gs = [gs_id for gs_id in resolved_gs_ids if gid in genset_gens.get(gs_id, [])]
            if matching_gs:
                gen_attrib["generalizationSet"] = " ".join(matching_gs)

            ET.SubElement(class_elem, "generalization", gen_attrib)

    # 2. Package elements: GeneralizationSets
    for gs, gs_id in zip(model.generalization_sets, resolved_gs_ids):
        g_list = genset_gens.get(gs_id, [])
        gs_attrib = {
            f"{{{XMI_NS}}}type": "uml:GeneralizationSet",
            f"{{{XMI_NS}}}id": gs_id,
            "generalization": " ".join(g_list),
            "isCovering": "true" if gs.is_complete else "false",
            "isDisjoint": "true" if gs.is_disjoint else "false",
        }
        if gs.name:
            gs_attrib["name"] = gs.name
        ET.SubElement(pkg, "packagedElement", gs_attrib)

    # 3. Package elements: Associations
    resolved_assoc_ids: List[str] = []
    for assoc in model.associations:
        aid = _ensure_id(assoc.id)
        resolved_assoc_ids.append(aid)
        src_end = assoc.source_end or OntoUMLEnd(id=str(uuid.uuid4()))
        tgt_end = assoc.target_end or OntoUMLEnd(id=str(uuid.uuid4()))

        src_end_id = _ensure_id(src_end.id)
        tgt_end_id = _ensure_id(tgt_end.id)

        assoc_attrib = {
            f"{{{XMI_NS}}}type": "uml:Association",
            f"{{{XMI_NS}}}id": aid,
            "memberEnd": f"{src_end_id} {tgt_end_id}",
        }
        if assoc.name:
            assoc_attrib["name"] = assoc.name

        assoc_elem = ET.SubElement(pkg, "packagedElement", assoc_attrib)

        for end, eid, is_src in [(src_end, src_end_id, True), (tgt_end, tgt_end_id, False)]:
            end_class_id = resolve_class_id(end.class_id or end.class_name or "")
            end_name = end.name or ("source" if is_src else "target")

            end_attrib = {
                f"{{{XMI_NS}}}type": "uml:Property",
                f"{{{XMI_NS}}}id": eid,
                "association": aid,
                "name": end_name,
            }
            if end_class_id:
                end_attrib["type"] = end_class_id
            if end.aggregation and end.aggregation != "none":
                end_attrib["aggregation"] = end.aggregation
            if end.is_read_only:
                end_attrib["isReadOnly"] = "true"

            end_elem = ET.SubElement(assoc_elem, "ownedEnd", end_attrib)
            _emit_multiplicity(end_elem, end.lower, end.upper)

    # 4. Profile Application
    prof_app = ET.SubElement(
        pkg,
        "profileApplication",
        {
            f"{{{XMI_NS}}}type": "uml:ProfileApplication",
            f"{{{XMI_NS}}}id": str(uuid.uuid4()),
        },
    )
    ET.SubElement(prof_app, "appliedProfile", {"href": ONTOUML_NS})

    # 5. Stereotype Tags at root level
    for idx, cls in enumerate(model.classes):
        if cls.is_datatype():
            # Datatypes are represented directly as uml:DataType, never <OntoUML:Datatype>
            continue
        st_norm = normalize_class_stereotype(cls.stereotype)
        if st_norm:
            tag_name = f"{{{ONTOUML_NS}}}{st_norm}"
            ET.SubElement(
                root,
                tag_name,
                {
                    f"{{{XMI_NS}}}id": str(uuid.uuid4()),
                    "base_Element": resolved_class_ids[idx],
                },
            )

    for assoc, aid in zip(model.associations, resolved_assoc_ids):
        st_norm = normalize_association_stereotype(assoc.stereotype)
        if st_norm:
            tag_name = f"{{{ONTOUML_NS}}}{st_norm}"
            tag_attrib = {
                f"{{{XMI_NS}}}id": str(uuid.uuid4()),
                "base_Element": aid,
            }
            for k, v in assoc.tags.items():
                if isinstance(v, bool):
                    if v:
                        tag_attrib[k] = "true"
                else:
                    tag_attrib[k] = str(v)

            ET.SubElement(root, tag_name, tag_attrib)

    raw_xml = ET.tostring(root, encoding="utf-8")
    parsed = minidom.parseString(raw_xml)

    if pretty:
        pretty_xml = parsed.toprettyxml(indent="    ", encoding="utf-8").decode("utf-8")
        lines = [line for line in pretty_xml.splitlines() if line.strip()]
        return "\n".join(lines) + "\n"
    return parsed.toxml(encoding="utf-8").decode("utf-8")


class XMIBuilder:
    """Wrapper class for build_xmi."""

    def __init__(self, model: OntoUMLModel):
        self.model = model

    def build_xml(self) -> str:
        return build_xmi(self.model)
