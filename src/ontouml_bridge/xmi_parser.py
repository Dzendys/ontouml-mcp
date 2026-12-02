"""OntoUML Bridge - OMG UML 2.5 / XMI Parser

Parses model.xml into OntoUMLModel data structures.
Supports uml:Class, uml:DataType, uml:PrimitiveType, uml:Enumeration,
isReadOnly association ends, and accurate memberEnd ordering matching OpenPonk.
"""

from __future__ import annotations

import uuid
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

from .model import (
    OntoUMLAssociation,
    OntoUMLAttribute,
    OntoUMLClass,
    OntoUMLEnd,
    OntoUMLGeneralizationSet,
    OntoUMLModel,
)

XMI_NS = "http://www.omg.org/spec/XMI/20110701"
UML_NS = "http://www.omg.org/spec/UML/20110701"
ONTOUML_NS = "http://www.openponk.org/OntoUML/0.1#_0"

XMI_ID = f"{{{XMI_NS}}}id"
XMI_TYPE = f"{{{XMI_NS}}}type"

_CLASSIFIER_TYPES = {
    "uml:Class": "Class",
    "uml:DataType": "DataType",
    "uml:PrimitiveType": "PrimitiveType",
    "uml:Enumeration": "Enumeration",
}
_BUILTIN_TYPE_PACKAGE_NAMES = {"CommonTypes", "PrimitiveTypes", "UMLPrimitiveTypes"}


def _clean_tag(tag: str) -> str:
    """Strip XML namespace prefix from tag."""
    if "}" in tag:
        return tag.split("}", 1)[1]
    if ":" in tag:
        return tag.split(":", 1)[1]
    return tag


def _get_id(elem: ET.Element) -> str:
    """Retrieve xmi:id or id from element."""
    return elem.attrib.get(XMI_ID) or elem.attrib.get("id") or str(uuid.uuid4())


def _get_xmi_type(elem: ET.Element) -> str:
    return elem.attrib.get(XMI_TYPE) or elem.attrib.get("type", "")


def _classify_packaged_element(elem_type: str) -> Optional[str]:
    if elem_type in _CLASSIFIER_TYPES:
        return _CLASSIFIER_TYPES[elem_type]
    for suffix, canonical in (
        ("Class", "Class"),
        ("DataType", "DataType"),
        ("PrimitiveType", "PrimitiveType"),
        ("Enumeration", "Enumeration"),
    ):
        if elem_type.endswith(suffix):
            return canonical
    return None


def _parse_multiplicity(end_elem: ET.Element) -> Tuple[int, int, str]:
    """Parse lowerValue and upperValue from property/end element."""
    low_val: Optional[int] = None
    up_val: Optional[int] = None

    for child in end_elem:
        tag = _clean_tag(child.tag)
        if tag == "lowerValue":
            v = child.attrib.get("value")
            low_val = int(v) if v is not None else 0
        elif tag == "upperValue":
            v = child.attrib.get("value")
            if v in ("*", "-1"):
                up_val = -1
            elif v is not None:
                up_val = int(v)
            else:
                up_val = 1

    lower = low_val if low_val is not None else 1
    upper = up_val if up_val is not None else 1

    if lower == upper:
        mult_str = "*" if lower == -1 else str(lower)
    else:
        u_str = "*" if upper == -1 else str(upper)
        mult_str = f"{lower}..{u_str}"

    return lower, upper, mult_str


def parse_xmi(xml_content: str | bytes) -> OntoUMLModel:
    """Parse XML string or bytes representing an OpenPonk model.xml into OntoUMLModel."""
    if isinstance(xml_content, bytes):
        text = xml_content.decode("utf-8")
    else:
        text = xml_content

    # In OpenPonk, root <xmi:XMI> may omit xmlns:OntoUML declaration which breaks strict XML parsers
    if "xmlns:OntoUML=" not in text:
        text = text.replace("<xmi:XMI", f'<xmi:XMI xmlns:OntoUML="{ONTOUML_NS}"', 1)

    root = ET.fromstring(text)

    # 1. Parse Stereotypes and Tags at root
    stereotypes_by_element: Dict[str, Tuple[str, Dict[str, Any]]] = {}

    for child in root:
        clean_name = _clean_tag(child.tag)
        if clean_name in ("Package", "XMI"):
            continue

        stereotype_name = clean_name
        base_id = None
        tags: Dict[str, Any] = {}

        for k, v in child.attrib.items():
            attr_name = _clean_tag(k)
            if attr_name == "base_Element" or attr_name.startswith("base_"):
                base_id = v
            elif attr_name not in ("id", "type"):
                if v.lower() == "true":
                    tags[attr_name] = True
                elif v.lower() == "false":
                    tags[attr_name] = False
                else:
                    tags[attr_name] = v

        if base_id:
            stereotypes_by_element[base_id] = (stereotype_name, tags)

    # 2. Find uml:Package
    pkg_elem = None
    for child in root:
        if _clean_tag(child.tag) == "Package":
            pkg_elem = child
            break

    if pkg_elem is None:
        raise ValueError("Invalid XMI: <uml:Package> element not found in root")

    pkg_id = _get_id(pkg_elem)
    pkg_name = pkg_elem.attrib.get("name", "")
    model = OntoUMLModel(id=pkg_id, name=pkg_name)

    classes_by_id: Dict[str, OntoUMLClass] = {}
    type_names_by_id: Dict[str, str] = {}
    generalization_to_parent: Dict[str, str] = {}
    generalization_to_child: Dict[str, str] = {}
    class_owned_ends: Dict[str, List[ET.Element]] = {}
    raw_attr_refs: List[OntoUMLAttribute] = []
    association_elems: List[ET.Element] = []
    genset_elems: List[ET.Element] = []

    def _collect_builtin_types(pkg: ET.Element) -> None:
        for sub in pkg:
            sub_type = _get_xmi_type(sub)
            if _clean_tag(sub.tag) == "packagedElement":
                if sub_type == "uml:Package" or sub_type.endswith("Package"):
                    _collect_builtin_types(sub)
                elif _classify_packaged_element(sub_type):
                    tid = _get_id(sub)
                    tname = sub.attrib.get("name", "")
                    if tname:
                        type_names_by_id[tid] = tname

    def _process_package(pkg: ET.Element) -> None:
        for elem in pkg:
            tag = _clean_tag(elem.tag)
            if tag != "packagedElement":
                continue
            elem_type = _get_xmi_type(elem)
            elem_id = _get_id(elem)

            if elem_type == "uml:Package" or elem_type.endswith("Package"):
                sub_pkg_name = elem.attrib.get("name", "")
                if sub_pkg_name in _BUILTIN_TYPE_PACKAGE_NAMES:
                    _collect_builtin_types(elem)
                else:
                    _process_package(elem)
                continue

            classifier_kind = _classify_packaged_element(elem_type)
            if classifier_kind:
                cname = elem.attrib.get("name", "")
                is_abstract = elem.attrib.get("isAbstract", "false").lower() == "true"
                st_name, _ = stereotypes_by_element.get(elem_id, (None, {}))
                if st_name is None and classifier_kind in ("DataType", "PrimitiveType", "Enumeration"):
                    st_name = "Datatype"

                ontocls = OntoUMLClass(
                    id=elem_id,
                    name=cname,
                    stereotype=st_name,
                    is_abstract=is_abstract,
                    uml_type=classifier_kind,
                )

                for sub in elem:
                    sub_tag = _clean_tag(sub.tag)
                    if sub_tag == "ownedAttribute":
                        assoc_id = sub.attrib.get("association")
                        if assoc_id:
                            class_owned_ends.setdefault(assoc_id, []).append(sub)
                        else:
                            aid = _get_id(sub)
                            aname = sub.attrib.get("name", "")
                            atype = sub.attrib.get("type")
                            lower, upper, _ = _parse_multiplicity(sub)
                            attr = OntoUMLAttribute(
                                id=aid,
                                name=aname,
                                type_name=atype,
                                lower=lower,
                                upper=upper,
                            )
                            ontocls.attributes.append(attr)
                            raw_attr_refs.append(attr)

                    elif sub_tag == "generalization":
                        gen_id = _get_id(sub)
                        parent_id = sub.attrib.get("general")
                        genset_id = sub.attrib.get("generalizationSet")
                        if parent_id:
                            ontocls.generalizations.append(parent_id)
                            generalization_to_parent[gen_id] = parent_id
                            generalization_to_child[gen_id] = elem_id
                        if genset_id:
                            for gsid in genset_id.split():
                                ontocls.generalization_set_ids.append(gsid)

                classes_by_id[elem_id] = ontocls
                if cname:
                    type_names_by_id[elem_id] = cname
                model.classes.append(ontocls)

            elif elem_type == "uml:GeneralizationSet" or elem_type.endswith("GeneralizationSet"):
                genset_elems.append(elem)
            elif elem_type == "uml:Association" or elem_type.endswith("Association"):
                association_elems.append(elem)
            elif elem_type == "uml:Generalization" or elem_type.endswith("Generalization"):
                # Package-level generalization (some UML models store specific on the element)
                spec_id = elem.attrib.get("specific")
                parent_id = elem.attrib.get("general")
                if spec_id and parent_id:
                    generalization_to_parent[elem_id] = parent_id
                    generalization_to_child[elem_id] = spec_id

    # 3. Collect elements from root package
    _process_package(pkg_elem)

    # Resolve attribute type UUIDs to human-readable type names (e.g. Date, String)
    for attr in raw_attr_refs:
        if attr.type_name and attr.type_name in type_names_by_id:
            attr.type_name = type_names_by_id[attr.type_name]

    # Attach any package-level generalizations that specified specific + general
    for gen_id, spec_id in generalization_to_child.items():
        if spec_id in classes_by_id:
            parent_id = generalization_to_parent.get(gen_id)
            if parent_id and parent_id not in classes_by_id[spec_id].generalizations:
                classes_by_id[spec_id].generalizations.append(parent_id)

    # 4. GeneralizationSets
    for elem in genset_elems:
        elem_id = _get_id(elem)
        gname = elem.attrib.get("name")
        is_disjoint = elem.attrib.get("isDisjoint", "false").lower() == "true"
        is_covering = elem.attrib.get("isCovering", "false").lower() == "true"
        gen_refs = elem.attrib.get("generalization", "").split()

        specific_classifiers: List[str] = []
        general_classifier: Optional[str] = None

        for gref in gen_refs:
            child_id = generalization_to_child.get(gref)
            parent_id = generalization_to_parent.get(gref)
            if child_id:
                child_cls = classes_by_id.get(child_id)
                specific_classifiers.append(child_cls.name if child_cls else child_id)
            if parent_id and not general_classifier:
                parent_cls = classes_by_id.get(parent_id)
                general_classifier = parent_cls.name if parent_cls else parent_id

        model.generalization_sets.append(
            OntoUMLGeneralizationSet(
                id=elem_id,
                name=gname,
                general_classifier=general_classifier,
                is_disjoint=is_disjoint,
                is_complete=is_covering,
                generalizations=specific_classifiers,
            )
        )

    # 5. Associations (memberEnd[0] = source, memberEnd[1] = target matching OntoUMLModelQuery)
    for elem in association_elems:
        elem_id = _get_id(elem)
        aname = elem.attrib.get("name")
        st_name, st_tags = stereotypes_by_element.get(elem_id, (None, {}))
        member_end_ids = elem.attrib.get("memberEnd", "").split()

        end_elements: Dict[str, ET.Element] = {}
        for sub in elem:
            if _clean_tag(sub.tag) == "ownedEnd":
                eid = _get_id(sub)
                end_elements[eid] = sub

        for class_end in class_owned_ends.get(elem_id, []):
            eid = _get_id(class_end)
            end_elements[eid] = class_end

        ordered_end_elems: List[ET.Element] = []
        if member_end_ids:
            for me_id in member_end_ids:
                if me_id in end_elements:
                    ordered_end_elems.append(end_elements[me_id])
            for eid, e in end_elements.items():
                if eid not in member_end_ids:
                    ordered_end_elems.append(e)
        else:
            ordered_end_elems = list(end_elements.values())

        parsed_ends: List[OntoUMLEnd] = []
        for e_elem in ordered_end_elems:
            eid = _get_id(e_elem)
            ename = e_elem.attrib.get("name")
            target_type_id = e_elem.attrib.get("type", "")
            agg = e_elem.attrib.get("aggregation", "none")
            is_read_only = e_elem.attrib.get("isReadOnly", "false").lower() == "true"
            is_navigable = e_elem.attrib.get("isNavigable", "true").lower() != "false"
            lower, upper, mult_str = _parse_multiplicity(e_elem)

            target_cls = classes_by_id.get(target_type_id)
            target_name = target_cls.name if target_cls else type_names_by_id.get(target_type_id)

            parsed_ends.append(
                OntoUMLEnd(
                    id=eid,
                    name=ename,
                    class_id=target_type_id,
                    class_name=target_name,
                    lower=lower,
                    upper=upper,
                    multiplicity=mult_str,
                    aggregation=agg,
                    is_navigable=is_navigable,
                    is_read_only=is_read_only,
                )
            )

        src_end = parsed_ends[0] if len(parsed_ends) > 0 else None
        tgt_end = parsed_ends[1] if len(parsed_ends) > 1 else None

        model.associations.append(
            OntoUMLAssociation(
                id=elem_id,
                name=aname,
                stereotype=st_name,
                source_end=src_end,
                target_end=tgt_end,
                tags=st_tags,
            )
        )

    model.build_indexes()
    return model


class XMIParser:
    """Wrapper class for parse_xmi."""

    def __init__(self, xml_content: str | bytes):
        self.xml_content = xml_content

    def parse(self) -> OntoUMLModel:
        return parse_xmi(self.xml_content)
