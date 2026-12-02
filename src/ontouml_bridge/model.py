"""OntoUML Bridge - Core Data Structures

Represents parsed OntoUML models, classes, associations, generalization sets,
and notes with support for diagram coordinates and ontological properties.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple, Union


_IDENTITY_PROVIDER_STEREOTYPES = {
    "kind", "collective", "quantity", "relator", "quality", "mode"
}
_SORTAL_STEREOTYPES = _IDENTITY_PROVIDER_STEREOTYPES | {"subkind", "phase", "role"}
_NON_SORTAL_STEREOTYPES = {"category", "mixin", "rolemixin", "phasemixin"}


@dataclass
class OntoUMLAttribute:
    id: str
    name: str
    type_name: Optional[str] = None
    lower: int = 1
    upper: int = 1  # -1 represents unbounded (*)

    def multiplicity_str(self) -> str:
        if self.lower == self.upper:
            return str(self.lower) if self.lower != -1 else "*"
        u_str = "*" if self.upper == -1 else str(self.upper)
        return f"{self.lower}..{u_str}"


@dataclass
class OntoUMLEnd:
    id: str = ""
    name: Optional[str] = None
    class_id: str = ""
    class_name: Optional[str] = None
    lower: int = 1
    upper: int = 1  # -1 represents unbounded (*)
    multiplicity: Optional[str] = None
    aggregation: str = "none"  # 'none', 'shared', 'composite'
    is_navigable: bool = True
    is_read_only: bool = False

    def __post_init__(self) -> None:
        if self.multiplicity and (self.lower == 1 and self.upper == 1):
            parsed_lower, parsed_upper = self.parse_multiplicity(self.multiplicity)
            self.lower = parsed_lower
            self.upper = parsed_upper

    @staticmethod
    def parse_multiplicity(mult: str) -> Tuple[int, int]:
        m = mult.strip()
        if not m:
            return 1, 1
        if ".." in m:
            parts = m.split("..", 1)
            low_part = parts[0].strip()
            high_part = parts[1].strip()
            low = int(low_part) if low_part.isdigit() else 0
            high = -1 if high_part in ("*", "-1", "N", "n") else int(high_part)
            return low, high
        if m in ("*", "-1", "N", "n"):
            return 0, -1
        if m.isdigit():
            val = int(m)
            return val, val
        return 1, 1

    def multiplicity_str(self) -> str:
        if self.multiplicity:
            return self.multiplicity
        if self.lower == self.upper:
            return str(self.lower) if self.lower != -1 else "*"
        u_str = "*" if self.upper == -1 else str(self.upper)
        return f"{self.lower}..{u_str}"


@dataclass
class OntoUMLAssociation:
    id: str
    name: Optional[str] = None
    stereotype: Optional[str] = None  # e.g., 'ComponentOf', 'Mediation', 'Characterization', etc.
    source_end: Optional[OntoUMLEnd] = None
    target_end: Optional[OntoUMLEnd] = None
    tags: Dict[str, Any] = field(default_factory=dict)
    # Common boolean tags: essential, inseparable, immutablePart, immutableWhole
    points: List[Tuple[float, float]] = field(default_factory=list)

    @property
    def is_essential(self) -> bool:
        return bool(self.tags.get("essential", False))

    @property
    def is_inseparable(self) -> bool:
        return bool(self.tags.get("inseparable", False))

    @property
    def is_immutable_part(self) -> bool:
        return bool(self.tags.get("immutablePart", False))

    @property
    def is_immutable_whole(self) -> bool:
        return bool(self.tags.get("immutableWhole", False))


@dataclass
class OntoUMLGeneralizationSet:
    id: str
    name: Optional[str] = None
    general_classifier: Optional[str] = None  # ID or Name of parent classifier
    is_disjoint: bool = False
    is_complete: bool = False  # also called isCovering in UML
    generalizations: List[str] = field(default_factory=list)  # IDs or names of specific classifiers


@dataclass
class OntoUMLClass:
    id: str
    name: str
    stereotype: Optional[str] = None  # 'Kind', 'SubKind', 'Phase', 'Role', etc.
    is_abstract: bool = False
    attributes: List[OntoUMLAttribute] = field(default_factory=list)
    generalizations: List[str] = field(default_factory=list)  # parent class ids or names
    generalization_set_ids: List[str] = field(default_factory=list)
    bounds: Optional[Tuple[float, float, float, float]] = None  # (x, y, width, height)
    uml_type: Optional[str] = None  # e.g., 'Class', 'DataType', 'PrimitiveType', 'Enumeration'

    def is_datatype(self) -> bool:
        st = (self.stereotype or "").strip().lower()
        ut = (self.uml_type or "").strip().lower()
        return st in ("datatype", "primitivetype", "enumeration") or ut in (
            "datatype", "uml:datatype",
            "primitivetype", "uml:primitivetype",
            "enumeration", "uml:enumeration",
        )

    def __hash__(self) -> int:
        return hash(self.id)

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, OntoUMLClass):
            return False
        return self.id == other.id


@dataclass
class OntoUMLNote:
    id: str
    text: str = ""
    bounds: Optional[Tuple[float, float, float, float]] = None  # (x, y, width, height)


@dataclass
class OntoUMLModel:
    id: str
    name: str = ""
    classes: List[OntoUMLClass] = field(default_factory=list)
    generalization_sets: List[OntoUMLGeneralizationSet] = field(default_factory=list)
    associations: List[OntoUMLAssociation] = field(default_factory=list)
    notes: List[OntoUMLNote] = field(default_factory=list)

    # Lookup caches
    _class_by_id: Dict[str, OntoUMLClass] = field(default_factory=dict, init=False, repr=False)
    _class_by_name: Dict[str, OntoUMLClass] = field(default_factory=dict, init=False, repr=False)

    def build_indexes(self) -> None:
        self._class_by_id = {cls.id: cls for cls in self.classes}
        self._class_by_name = {cls.name: cls for cls in self.classes}

    def get_class(self, identifier: str) -> Optional[OntoUMLClass]:
        if not identifier:
            return None
        if not self._class_by_id or len(self._class_by_id) != len(self.classes):
            self.build_indexes()
        return self._class_by_id.get(identifier) or self._class_by_name.get(identifier)

    def get_parents(self, cls: OntoUMLClass) -> List[OntoUMLClass]:
        parents = []
        for g in cls.generalizations:
            p = self.get_class(g)
            if p:
                parents.append(p)
        return parents

    def get_ancestors(self, cls: OntoUMLClass) -> Set[OntoUMLClass]:
        ancestors: Set[OntoUMLClass] = set()
        to_visit = list(self.get_parents(cls))
        while to_visit:
            curr = to_visit.pop(0)
            if curr not in ancestors:
                ancestors.add(curr)
                to_visit.extend(self.get_parents(curr))
        return ancestors

    def get_children(self, cls: OntoUMLClass) -> List[OntoUMLClass]:
        children = []
        for other in self.classes:
            for g in other.generalizations:
                if g == cls.id or g == cls.name:
                    children.append(other)
                    break
        return children

    def get_descendants(self, cls: OntoUMLClass) -> Set[OntoUMLClass]:
        descendants: Set[OntoUMLClass] = set()
        to_visit = list(self.get_children(cls))
        while to_visit:
            curr = to_visit.pop(0)
            if curr not in descendants:
                descendants.add(curr)
                to_visit.extend(self.get_children(curr))
        return descendants

    def get_associations_for_class(self, cls: OntoUMLClass) -> List[OntoUMLAssociation]:
        results = []
        for assoc in self.associations:
            s_match = assoc.source_end and (
                assoc.source_end.class_id == cls.id or assoc.source_end.class_name == cls.name
            )
            t_match = assoc.target_end and (
                assoc.target_end.class_id == cls.id or assoc.target_end.class_name == cls.name
            )
            if s_match or t_match:
                results.append(assoc)
        return results

    def get_other_end(self, assoc: OntoUMLAssociation, cls: OntoUMLClass) -> Optional[OntoUMLEnd]:
        if not assoc.source_end or not assoc.target_end:
            return None
        s_match = assoc.source_end.class_id == cls.id or assoc.source_end.class_name == cls.name
        t_match = assoc.target_end.class_id == cls.id or assoc.target_end.class_name == cls.name
        if s_match and not t_match:
            return assoc.target_end
        if t_match and not s_match:
            return assoc.source_end
        if s_match and t_match:
            # Reflexive association
            return assoc.target_end
        return None

    def get_disjoint_sets(self) -> List[OntoUMLGeneralizationSet]:
        """Return all GeneralizationSets marked as disjoint."""
        return [gs for gs in self.generalization_sets if gs.is_disjoint]

    def can_overlap(
        self,
        cls_a: Union[OntoUMLClass, str],
        cls_b: Union[OntoUMLClass, str],
    ) -> bool:
        """Return True if instances of cls_a and cls_b can ontologically overlap.

        Two types can overlap when:
        - They are the exact same class, OR
        - One is an ancestor of the other, OR
        - They are sortals sharing an identity provider (or common ancestor) without
          being separated by a {disjoint} GeneralizationSet, OR
        - One or both are non-sortals sharing sortal descendants or overlapping sortal
          descendants (or sharing a non-sortal ancestor without sortal children),
          without being separated by a {disjoint} GeneralizationSet.
        """
        ca = self.get_class(cls_a) if isinstance(cls_a, str) else cls_a
        cb = self.get_class(cls_b) if isinstance(cls_b, str) else cls_b
        if ca is None or cb is None:
            return False

        if ca.id == cb.id:
            return True

        anc_a = self.get_ancestors(ca)
        anc_b = self.get_ancestors(cb)

        if cb in anc_a or ca in anc_b:
            return True

        chain_a_ids = {ca.id} | {c.id for c in anc_a}
        chain_b_ids = {cb.id} | {c.id for c in anc_b}

        # Check whether any {disjoint} GeneralizationSet separates a node in ca's chain
        # from a distinct node in cb's chain.
        for gs in self.get_disjoint_sets():
            spec_ids: Set[str] = set()
            for spec_ref in gs.generalizations:
                resolved = self.get_class(spec_ref)
                spec_ids.add(resolved.id if resolved else spec_ref)
            in_a = spec_ids & chain_a_ids
            in_b = spec_ids & chain_b_ids
            if in_a and in_b and any(sa != sb for sa in in_a for sb in in_b):
                return False

        st_a = (ca.stereotype or "").strip().lower()
        st_b = (cb.stereotype or "").strip().lower()

        if st_a in _SORTAL_STEREOTYPES and st_b in _SORTAL_STEREOTYPES:
            prov_a = {
                c.id
                for c in ([ca] + list(anc_a))
                if (c.stereotype or "").strip().lower() in _IDENTITY_PROVIDER_STEREOTYPES
            }
            prov_b = {
                c.id
                for c in ([cb] + list(anc_b))
                if (c.stereotype or "").strip().lower() in _IDENTITY_PROVIDER_STEREOTYPES
            }
            if prov_a and prov_b:
                return bool(prov_a & prov_b)
            # Missing identity providers: overlap if they share a common ancestor
            return bool(chain_a_ids & chain_b_ids)

        if st_a in _NON_SORTAL_STEREOTYPES or st_b in _NON_SORTAL_STEREOTYPES:
            desc_a = {
                c
                for c in self.get_descendants(ca)
                if (c.stereotype or "").strip().lower() in _SORTAL_STEREOTYPES
            }
            desc_b = {
                c
                for c in self.get_descendants(cb)
                if (c.stereotype or "").strip().lower() in _SORTAL_STEREOTYPES
            }
            if st_a in _SORTAL_STEREOTYPES:
                desc_a.add(ca)
            if st_b in _SORTAL_STEREOTYPES:
                desc_b.add(cb)

            if desc_a and desc_b:
                if {c.id for c in desc_a} & {c.id for c in desc_b}:
                    return True
                for da in desc_a:
                    for db in desc_b:
                        if self.can_overlap(da, db):
                            return True
                return False

            # Non-sortals without sortal descendants: overlap if sharing a common ancestor
            return bool(chain_a_ids & chain_b_ids)

        # Untyped / DataType fallback
        return bool(chain_a_ids & chain_b_ids)
