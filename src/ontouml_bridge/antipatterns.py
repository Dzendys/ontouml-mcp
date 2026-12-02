"""OntoUML Anti-Pattern & Static Rule Validation Engine.

Implements detection for all 20 OpenPonk OntoUML anti-patterns:
  1.  BinOver     - Binary Relation Between Overlapping Types
  2.  DecInt      - Decomposed Identity (Multiple Concrete Parents)
  3.  DepPhase    - Relationally Dependent Phase
  4.  FreeRole    - Free Role Specialization
  5.  GSRig       - Generalization Set with Mixed Rigidity
  6.  HetColl     - Heterogeneous Collective
  7.  HomoFunc    - Homogeneous Functional Complex
  8.  ImpAbs      - Imprecise Abstraction
  9.  MixIden     - Mixin with Same Identity Principle
  10. MixRig      - Mixin with Same Rigidity
  11. MultDep     - Multiple Relational Dependency
  12. PartOver    - Part Shared Across Overlapping Wholes
  13. RelComp     - Relation Composition
  14. RelOver     - Relator Mediating Overlapping Types
  15. RelRig      - Relator Mediating Rigid Types
  16. RelSpec     - Relation Specialization
  17. RepRel      - Repeatable Relator
  18. UndefFormal - Undefined Formal Relation
  19. UndefPhase  - Undefined Phase Partition
  20. WholeOver   - Whole with Overlapping Parts

And comprehensive ontological & mereological rule checks:
  - MereologicalCycle, MereologicalReflexivity
  - MissingPhasePartition, IncompletePhasePartition, SolitaryPhase, OrphanPhase
  - NoIdentityProvider, MultipleIdentityProviders, IdentityProviderSpecializesIdentityProvider
  - RigiditySpecializationViolation, NonSortalNotAbstract
  - SubCollectionOfNonCollective, SubQuantityOfNonQuantity, SubQuantityNotEssential, ContainmentWithoutQuantity
  - CharacterizationNonAspect, CharacterizationBearerMultiplicity
  - ModalMultiplicityViolation, RelatorInsufficientMediations
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from .model import (
    OntoUMLAssociation,
    OntoUMLClass,
    OntoUMLEnd,
    OntoUMLGeneralizationSet,
    OntoUMLModel,
)

ALL_ANTIPATTERN_CODES: Tuple[str, ...] = (
    "BinOver",
    "DecInt",
    "DepPhase",
    "FreeRole",
    "GSRig",
    "HetColl",
    "HomoFunc",
    "ImpAbs",
    "MixIden",
    "MixRig",
    "MultDep",
    "PartOver",
    "RelComp",
    "RelOver",
    "RelRig",
    "RelSpec",
    "RepRel",
    "UndefFormal",
    "UndefPhase",
    "WholeOver",
    "MereologicalCycle",
    "MereologicalReflexivity",
)

# Stereotype taxonomic sets
RIGID_SORTALS = {
    "kind", "subkind", "collective", "quantity", "relator", "quality", "mode"
}
RIGID_STEREOTYPES = RIGID_SORTALS | {"category"}
ANTI_RIGID_STEREOTYPES = {"phase", "role", "phasemixin", "rolemixin"}
SEMI_RIGID_STEREOTYPES = {"mixin"}

SORTAL_STEREOTYPES = RIGID_SORTALS | {"phase", "role"}
NON_SORTAL_STEREOTYPES = {"category", "phasemixin", "rolemixin", "mixin"}
IDENTITY_PROVIDERS = {"kind", "collective", "quantity", "relator", "quality", "mode"}

PART_WHOLE_STEREOTYPES = {"componentof", "memberof", "subcollectionof", "subquantityof"}
MEREOLOGICAL_STEREOTYPES = PART_WHOLE_STEREOTYPES | {"containment"}
RELATIONAL_DEPENDENCY_STEREOTYPES = {
    "mediation", "material", "componentof", "memberof", "subcollectionof"
}


@dataclass
class OntoUMLIssue:
    """Represents a diagnostic issue, warning, or rule violation."""

    severity: str  # 'ERROR', 'WARNING', 'INFO'
    code: str      # e.g., 'DepPhase', 'FreeRole', 'RigiditySpecializationViolation'
    title: str
    message: str
    affected_elements: List[str] = field(default_factory=list)
    suggestion: str = ""

    def to_comment(self) -> str:
        elems = f" [{', '.join(self.affected_elements)}]" if self.affected_elements else ""
        sug = f" | Fix: {self.suggestion}" if self.suggestion else ""
        return f"# [{self.severity} {self.code}]{elems}: {self.message}{sug}"


def format_issues_as_comments(issues: List[OntoUMLIssue]) -> str:
    """Formats diagnostic issues as readable comments for OUML DSL files."""
    if not issues:
        return "# Verification: 0 issues found. Model is ontologically sound.\n"
    lines = [
        "# ----------------------------------------------------------------",
        f"# Verification Report: {len(issues)} issue(s) detected",
        "# ----------------------------------------------------------------",
    ]
    for iss in issues:
        lines.append(iss.to_comment())
    lines.append("# ----------------------------------------------------------------\n")
    return "\n".join(lines)


def _norm(stereo: Optional[str]) -> str:
    return (stereo or "").strip().lower()


def _upper_as_float(end: OntoUMLEnd) -> float:
    return float("inf") if end.upper == -1 else float(end.upper)


def _assoc_label(assoc: OntoUMLAssociation) -> str:
    if assoc.name:
        return assoc.name
    s_name = assoc.source_end.class_name or assoc.source_end.class_id if assoc.source_end else "?"
    t_name = assoc.target_end.class_name or assoc.target_end.class_id if assoc.target_end else "?"
    return f"{s_name}->{t_name}" if (assoc.source_end and assoc.target_end) else assoc.id


class OntoUMLValidator:
    """Static rule & anti-pattern verification engine for OntoUML models."""

    def __init__(self, model: OntoUMLModel):
        self.model = model
        self.model.build_indexes()
        self.issues: List[OntoUMLIssue] = []

    def validate(self) -> List[OntoUMLIssue]:
        self.issues.clear()

        # 1. All 20 OntoUML Anti-Patterns
        self.check_bin_over()
        self.check_dec_int()
        self.check_dep_phase()
        self.check_free_role()
        self.check_gs_rig()
        self.check_het_coll()
        self.check_homo_func()
        self.check_imp_abs()
        self.check_mix_iden()
        self.check_mix_rig()
        self.check_mult_dep()
        self.check_part_over()
        self.check_rel_comp()
        self.check_rel_over()
        self.check_rel_rig()
        self.check_rel_spec()
        self.check_rep_rel()
        self.check_undef_formal()
        self.check_undef_phase()
        self.check_whole_over()

        # 2. Ontological Axioms, Mereological & Structural Rules
        self.check_phase_partitions()
        self.check_sortal_identity_backbone()
        self.check_rigidity_rules()
        self.check_non_sortal_abstraction()
        self.check_mereological_constraints()
        self.check_mereological_cycles()
        self.check_characterization_rules()
        self.check_modal_tags()
        self.check_relator_mediations()

        return self.issues

    # -------------------------------------------------------------------------
    # Shared Helpers
    # -------------------------------------------------------------------------

    def _resolve_end_class(self, end: Optional[OntoUMLEnd]) -> Optional[OntoUMLClass]:
        if not end:
            return None
        return self.model.get_class(end.class_id or end.class_name or "")

    def _ancestors_and_self(self, cls: OntoUMLClass) -> Set[OntoUMLClass]:
        return {cls} | self.model.get_ancestors(cls)

    def _get_identity_providers(self, cls: OntoUMLClass) -> Set[OntoUMLClass]:
        return {c for c in self._ancestors_and_self(cls) if _norm(c.stereotype) in IDENTITY_PROVIDERS}

    def _get_whole_and_part_ends(
        self, assoc: OntoUMLAssociation
    ) -> Optional[Tuple[OntoUMLEnd, OntoUMLEnd, OntoUMLClass, OntoUMLClass]]:
        """Return (whole_end, part_end, whole_cls, part_cls) for a mereological association."""
        if not assoc.source_end or not assoc.target_end:
            return None
        s_cls = self._resolve_end_class(assoc.source_end)
        t_cls = self._resolve_end_class(assoc.target_end)
        if not s_cls or not t_cls:
            return None

        s_agg = assoc.source_end.aggregation or "none"
        t_agg = assoc.target_end.aggregation or "none"
        st = _norm(assoc.stereotype)
        s_st = _norm(s_cls.stereotype)
        t_st = _norm(t_cls.stereotype)

        # In OpenPonk UML, aggregation='composite'/'shared' is placed on the part end.
        if s_agg in ("composite", "shared") and t_agg not in ("composite", "shared"):
            return assoc.target_end, assoc.source_end, t_cls, s_cls
        if t_agg in ("composite", "shared") and s_agg not in ("composite", "shared"):
            return assoc.source_end, assoc.target_end, s_cls, t_cls

        if st == "memberof":
            if s_st == "collective" and t_st != "collective":
                return assoc.source_end, assoc.target_end, s_cls, t_cls
            if t_st == "collective" and s_st != "collective":
                return assoc.target_end, assoc.source_end, t_cls, s_cls

        if st == "containment":
            if s_st == "quantity" and t_st != "quantity":
                return assoc.target_end, assoc.source_end, t_cls, s_cls
            if t_st == "quantity" and s_st != "quantity":
                return assoc.source_end, assoc.target_end, s_cls, t_cls

        # Default OpenPonk OntoUMLModelQuery convention: source = whole, target = part
        return assoc.source_end, assoc.target_end, s_cls, t_cls

    def _has_characterized_aspect(
        self,
        cls: OntoUMLClass,
        aspect_stereotypes: Tuple[str, ...],
        include_ancestors: bool = True,
    ) -> bool:
        scope = self._ancestors_and_self(cls) if include_ancestors else {cls}
        scope_ids = {c.id for c in scope}
        for assoc in self.model.associations:
            if _norm(assoc.stereotype) != "characterization":
                continue
            s_cls = self._resolve_end_class(assoc.source_end)
            t_cls = self._resolve_end_class(assoc.target_end)
            if not s_cls or not t_cls:
                continue
            if s_cls.id in scope_ids and _norm(t_cls.stereotype) in aspect_stereotypes:
                return True
            if t_cls.id in scope_ids and _norm(s_cls.stereotype) in aspect_stereotypes:
                return True
        return False

    def _has_attribute_or_aspect(
        self,
        cls: OntoUMLClass,
        aspect_stereotypes: Tuple[str, ...] = ("quality", "mode"),
        include_ancestors: bool = True,
    ) -> bool:
        scope = self._ancestors_and_self(cls) if include_ancestors else {cls}
        if any(len(c.attributes) > 0 for c in scope):
            return True
        return self._has_characterized_aspect(cls, aspect_stereotypes, include_ancestors=include_ancestors)

    def _has_overlapping_pair(self, classes: List[OntoUMLClass]) -> bool:
        for i in range(len(classes)):
            for j in range(i + 1, len(classes)):
                if self.model.can_overlap(classes[i], classes[j]):
                    return True
        return False

    def _mediations_for_relator(
        self, relator: OntoUMLClass, include_ancestors: bool = False
    ) -> List[Tuple[OntoUMLAssociation, OntoUMLEnd, OntoUMLEnd, OntoUMLClass]]:
        """Return [(assoc, relator_end, mediated_end, mediated_cls)] for a relator."""
        rel_scope = self._ancestors_and_self(relator) if include_ancestors else {relator}
        rel_ids = {c.id for c in rel_scope}
        results: List[Tuple[OntoUMLAssociation, OntoUMLEnd, OntoUMLEnd, OntoUMLClass]] = []
        for assoc in self.model.associations:
            if _norm(assoc.stereotype) != "mediation":
                continue
            if not assoc.source_end or not assoc.target_end:
                continue
            s_cls = self._resolve_end_class(assoc.source_end)
            t_cls = self._resolve_end_class(assoc.target_end)
            if not s_cls or not t_cls:
                continue
            if s_cls.id in rel_ids:
                results.append((assoc, assoc.source_end, assoc.target_end, t_cls))
            elif t_cls.id in rel_ids:
                results.append((assoc, assoc.target_end, assoc.source_end, s_cls))
        return results

    def _has_mandatory_relation(self, classes: Set[OntoUMLClass], allow_any_relator_mediation: bool = False) -> bool:
        cls_ids = {c.id for c in classes}
        for assoc in self.model.associations:
            if not assoc.source_end or not assoc.target_end:
                continue
            s_cls = self._resolve_end_class(assoc.source_end)
            t_cls = self._resolve_end_class(assoc.target_end)
            if not s_cls or not t_cls:
                continue
            if s_cls.id not in cls_ids and t_cls.id not in cls_ids:
                continue
            ast = _norm(assoc.stereotype)
            if ast in RELATIONAL_DEPENDENCY_STEREOTYPES:
                if assoc.source_end.lower >= 1 and assoc.target_end.lower >= 1:
                    return True
                if allow_any_relator_mediation and ast == "mediation":
                    if _norm(s_cls.stereotype) == "relator" or _norm(t_cls.stereotype) == "relator":
                        return True
            elif allow_any_relator_mediation and (_norm(s_cls.stereotype) == "relator" or _norm(t_cls.stereotype) == "relator"):
                return True
        return False

    def _gs_specifics(self, gs: OntoUMLGeneralizationSet) -> List[OntoUMLClass]:
        specs: List[OntoUMLClass] = []
        for ref in gs.generalizations:
            c = self.model.get_class(ref)
            if c:
                specs.append(c)
        return specs

    def _gs_general(self, gs: OntoUMLGeneralizationSet) -> Optional[OntoUMLClass]:
        if gs.general_classifier:
            return self.model.get_class(gs.general_classifier)
        specs = self._gs_specifics(gs)
        if specs and specs[0].generalizations:
            return self.model.get_class(specs[0].generalizations[0])
        return None

    # -------------------------------------------------------------------------
    # All 20 OntoUML Anti-Patterns
    # -------------------------------------------------------------------------

    def check_bin_over(self) -> None:
        """1. BinOver: Binary Relation Between Overlapping Types."""
        for assoc in self.model.associations:
            ast = _norm(assoc.stereotype)
            if ast in MEREOLOGICAL_STEREOTYPES or ast == "derivation":
                continue
            s_cls = self._resolve_end_class(assoc.source_end)
            t_cls = self._resolve_end_class(assoc.target_end)
            if not s_cls or not t_cls:
                continue

            if s_cls.id == t_cls.id:
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="BinOver",
                    title="Binary Relation Between Overlapping Types (Reflexive)",
                    message=(
                        f"Association '{_assoc_label(assoc)}' is reflexive on '{s_cls.name}'. "
                        f"Risk of self-reference without an explicit anti-reflexive constraint."
                    ),
                    affected_elements=[s_cls.name],
                    suggestion=(
                        "Introduce distinct roles (e.g. 'Parent' and 'Child') or add an OCL "
                        "anti-reflexivity invariant ('inv: self.target <> self')."
                    ),
                ))
            elif self.model.can_overlap(s_cls, t_cls):
                is_hier = t_cls in self.model.get_ancestors(s_cls) or s_cls in self.model.get_ancestors(t_cls)
                title = (
                    "Binary Relation Between Hierarchically Overlapping Types"
                    if is_hier
                    else "Binary Relation Between Overlapping Types"
                )
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="BinOver",
                    title=title,
                    message=(
                        f"Association '{_assoc_label(assoc)}' connects '{s_cls.name}' and '{t_cls.name}', "
                        f"whose instances can overlap (same individual on both ends)."
                    ),
                    affected_elements=[s_cls.name, t_cls.name],
                    suggestion=(
                        "Add a {disjoint} GeneralizationSet separating the ends or add an "
                        "anti-reflexivity OCL constraint."
                    ),
                ))

    def check_dec_int(self) -> None:
        """2. DecInt: Decomposed Identity (Multiple Concrete Parents)."""
        checked = {"subkind", "phase", "mode", "role", "relator"}
        covering_parents: Set[str] = set()
        for gs in self.model.generalization_sets:
            if gs.is_complete:
                g_cls = self._gs_general(gs)
                if g_cls:
                    covering_parents.add(g_cls.id)

        for cls in self.model.classes:
            if _norm(cls.stereotype) not in checked:
                continue
            concrete_parents = [
                p
                for p in self.model.get_parents(cls)
                if _norm(p.stereotype) not in NON_SORTAL_STEREOTYPES and p.id not in covering_parents
            ]
            if len(concrete_parents) > 1:
                p_names = [p.name for p in concrete_parents]
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="DecInt",
                    title="Decomposed Identity (Multiple Concrete Parents)",
                    message=(
                        f"Element '{cls.name}' specializes multiple non-abstract/concrete parents: "
                        f"{', '.join(p_names)}."
                    ),
                    affected_elements=[cls.name] + p_names,
                    suggestion=(
                        "Check whether multiple inheritance represents disjoint/covering facets, "
                        "a non-sortal abstraction (Category/RoleMixin/Mixin), or a modeling error."
                    ),
                ))

    def check_dep_phase(self) -> None:
        """3. DepPhase: Relationally Dependent Phase."""
        for cls in self.model.classes:
            if _norm(cls.stereotype) != "phase":
                continue
            for assoc in self.model.get_associations_for_class(cls):
                other_end = self.model.get_other_end(assoc, cls)
                other_cls = self._resolve_end_class(other_end)
                if not other_cls:
                    continue
                is_relator = _norm(other_cls.stereotype) == "relator"
                is_mediation = _norm(assoc.stereotype) == "mediation"
                if is_relator and (is_mediation or not assoc.stereotype):
                    self.issues.append(OntoUMLIssue(
                        severity="WARNING",
                        code="DepPhase",
                        title="Relationally Dependent Phase",
                        message=(
                            f"Phase '{cls.name}' is mediated by Relator '{other_cls.name}'. "
                            f"Phases depend on intrinsic state changes, not external relationships."
                        ),
                        affected_elements=[cls.name, other_cls.name],
                        suggestion=f"Change stereotype of '{cls.name}' from 'Phase' to 'Role'.",
                    ))

    def check_free_role(self) -> None:
        """4. FreeRole: Free Role Specialization.

        Flags BOTH:
          - Unbound Roles lacking any relational dependency at all, AND
          - Sub-roles specializing an ancestor Role without their own direct mandatory
            relation (matching BI-KOM + OpenPonk's OPOntoUMLFreeRoleAntipatternRule).
        """
        for cls in self.model.classes:
            if _norm(cls.stereotype) != "role":
                continue

            ancestors = self.model.get_ancestors(cls)
            role_mixin_scope = {cls} | {a for a in ancestors if _norm(a.stereotype) == "rolemixin"}

            # Direct mandatory relation on the role itself OR inherited from a RoleMixin
            if self._has_mandatory_relation(role_mixin_scope, allow_any_relator_mediation=True):
                continue

            role_ancestors = {a for a in ancestors if _norm(a.stereotype) == "role"}
            if role_ancestors and self._has_mandatory_relation(role_ancestors, allow_any_relator_mediation=True):
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="FreeRole",
                    title="Free Role Specialization",
                    message=(
                        f"Sub-role '{cls.name}' specializes another Role without defining its own "
                        f"direct mandatory relational dependency."
                    ),
                    affected_elements=[cls.name],
                    suggestion=(
                        f"Connect '{cls.name}' directly to a Relator/Material relation, or change "
                        f"its stereotype to 'SubKind' or 'Phase' if no new external relation applies."
                    ),
                ))
            else:
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="FreeRole",
                    title="Free Role Specialization",
                    message=(
                        f"Role '{cls.name}' has no relational dependency (not mediated by any Relator)."
                    ),
                    affected_elements=[cls.name],
                    suggestion=(
                        f"Connect '{cls.name}' to a Relator via a Mediation association, "
                        f"or change stereotype to 'Phase' (if intrinsic) or 'SubKind' (if rigid)."
                    ),
                ))

    def check_gs_rig(self) -> None:
        """5. GSRig: Generalization Set with Mixed Rigidity."""
        for gs in self.model.generalization_sets:
            parent = self._gs_general(gs)
            if not parent or _norm(parent.stereotype) not in RIGID_STEREOTYPES:
                continue
            specs = self._gs_specifics(gs)
            has_rigid = any(_norm(s.stereotype) in RIGID_STEREOTYPES for s in specs)
            has_anti_rigid = any(_norm(s.stereotype) in ANTI_RIGID_STEREOTYPES for s in specs)
            if has_rigid and has_anti_rigid:
                spec_names = [s.name for s in specs]
                affected = ([gs.name] if gs.name else []) + [parent.name] + spec_names
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="GSRig",
                    title="Generalization Set with Mixed Rigidity",
                    message=(
                        f"Generalization Set '{gs.name or 'unnamed'}' on rigid '{parent.name}' mixes "
                        f"both rigid and anti-rigid subtypes ({', '.join(spec_names)})."
                    ),
                    affected_elements=affected,
                    suggestion=(
                        "Split rigid (SubKind) and anti-rigid (Phase/Role) specializations into "
                        "separate Generalization Sets."
                    ),
                ))

    def check_het_coll(self) -> None:
        """6. HetColl: Heterogeneous Collective."""
        for cls in self.model.classes:
            st = _norm(cls.stereotype)
            is_collective_line = st == "collective" or (
                st in ("subkind", "phase", "role")
                and any(_norm(a.stereotype) == "collective" for a in self.model.get_ancestors(cls))
            )
            if not is_collective_line:
                continue

            whole_ids = {c.id for c in self._ancestors_and_self(cls)}
            member_classes: List[OntoUMLClass] = []
            member_assocs_count = 0

            for assoc in self.model.associations:
                if _norm(assoc.stereotype) != "memberof":
                    continue
                wp = self._get_whole_and_part_ends(assoc)
                if not wp:
                    continue
                _, _, whole_cls, part_cls = wp
                if whole_cls.id in whole_ids:
                    member_assocs_count += 1
                    member_classes.append(part_cls)

            if member_assocs_count > 1:
                distinct_kinds: Set[str] = set()
                for mem in member_classes:
                    kinds = self._get_identity_providers(mem)
                    if kinds:
                        distinct_kinds.update(k.name for k in kinds)
                    else:
                        distinct_kinds.add(mem.name)
                if len(distinct_kinds) > 1 or len({m.id for m in member_classes}) > 1:
                    names = [m.name for m in member_classes]
                    self.issues.append(OntoUMLIssue(
                        severity="WARNING",
                        code="HetColl",
                        title="Heterogeneous Collective",
                        message=(
                            f"Collective '{cls.name}' has memberOf relations from multiple distinct types: "
                            f"{', '.join(names)}. Collectives must be homogeneous."
                        ),
                        affected_elements=[cls.name] + names,
                        suggestion=(
                            f"Refactor '{cls.name}' into a functional complex using 'ComponentOf', "
                            f"or decompose into homogeneous sub-collectives via 'SubCollectionOf'."
                        ),
                    ))

    def check_homo_func(self) -> None:
        """7. HomoFunc: Homogeneous Functional Complex."""

        def is_functional_complex(c: OntoUMLClass) -> bool:
            cst = _norm(c.stereotype)
            if cst == "kind":
                return True
            if cst in ("subkind", "role", "phase"):
                return any(_norm(a.stereotype) == "kind" for a in self.model.get_ancestors(c))
            if cst in NON_SORTAL_STEREOTYPES:
                desc = self.model.get_descendants(c)
                return bool(desc) and all(is_functional_complex(d) for d in desc)
            return False

        comp_assocs = [a for a in self.model.associations if _norm(a.stereotype) == "componentof"]
        for assoc in comp_assocs:
            wp = self._get_whole_and_part_ends(assoc)
            if not wp:
                continue
            _, part_end, whole_cls, part_cls = wp
            if part_end.lower < 2:
                continue
            if not is_functional_complex(whole_cls):
                continue

            whole_scope_ids = {whole_cls.id} | {a.id for a in self.model.get_ancestors(whole_cls)} | {
                d.id for d in self.model.get_descendants(whole_cls) if _norm(d.stereotype) in SORTAL_STEREOTYPES
            }
            has_other_part_type = False
            for other_a in comp_assocs:
                other_wp = self._get_whole_and_part_ends(other_a)
                if not other_wp:
                    continue
                _, _, ow_cls, op_cls = other_wp
                if ow_cls.id in whole_scope_ids and op_cls.id != part_cls.id:
                    has_other_part_type = True
                    break

            if not has_other_part_type:
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="HomoFunc",
                    title="Homogeneous Functional Complex",
                    message=(
                        f"Functional complex '{whole_cls.name}' is composed solely of {part_end.multiplicity_str()} "
                        f"homogeneous parts of type '{part_cls.name}'."
                    ),
                    affected_elements=[whole_cls.name, part_cls.name],
                    suggestion=(
                        f"Consider changing '{whole_cls.name}' to «Collective» with «MemberOf», "
                        f"or add distinct functional component types."
                    ),
                ))

    def check_imp_abs(self) -> None:
        """8. ImpAbs: Imprecise Abstraction."""
        for assoc in self.model.associations:
            if not assoc.source_end or not assoc.target_end:
                continue
            for end in (assoc.source_end, assoc.target_end):
                end_cls = self._resolve_end_class(end)
                if not end_cls:
                    continue
                upper_ge_2 = end.upper == -1 or end.upper >= 2
                children = self.model.get_children(end_cls)
                if upper_ge_2 and len(children) >= 2:
                    self.issues.append(OntoUMLIssue(
                        severity="WARNING",
                        code="ImpAbs",
                        title="Imprecise Abstraction",
                        message=(
                            f"Association '{_assoc_label(assoc)}' connects with multiplicity "
                            f"'{end.multiplicity_str()}' to '{end_cls.name}', which has {len(children)} subtypes."
                        ),
                        affected_elements=[end_cls.name] + [c.name for c in children],
                        suggestion=(
                            f"Check if the multiplicity constraints apply differently to specific subtypes "
                            f"of '{end_cls.name}' (e.g. via subsetting/redefinition or specialized relations)."
                        ),
                    ))
                    break

    def check_mix_iden(self) -> None:
        """9. MixIden: Mixin with Same Identity Principle."""
        for cls in self.model.classes:
            if _norm(cls.stereotype) not in NON_SORTAL_STEREOTYPES:
                continue
            subtypes = self.model.get_children(cls)
            if not subtypes:
                continue
            if not all(_norm(s.stereotype) in SORTAL_STEREOTYPES for s in subtypes):
                continue
            provider_sets = [self._get_identity_providers(s) for s in subtypes]
            if any(len(ps) == 0 for ps in provider_sets):
                continue
            all_provider_ids = {p.id for ps in provider_sets for p in ps}
            if len(all_provider_ids) == 1:
                provider_name = next(iter(next(iter(provider_sets)))).name
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="MixIden",
                    title="Mixin with Same Identity Principle",
                    message=(
                        f"Non-sortal '{cls.name}' ({cls.stereotype}) only generalizes sortals sharing "
                        f"the same identity provider '{provider_name}'."
                    ),
                    affected_elements=[cls.name, provider_name] + [s.name for s in subtypes],
                    suggestion=(
                        f"Replace non-sortal '{cls.name}' with a sortal stereotype (SubKind, Role, or Phase) "
                        f"specializing '{provider_name}'."
                    ),
                ))

    def check_mix_rig(self) -> None:
        """10. MixRig: Mixin with Same Rigidity."""

        def collect_mixin_descendants(mixin_cls: OntoUMLClass, acc: Set[OntoUMLClass]) -> None:
            for ch in self.model.get_children(mixin_cls):
                if ch not in acc:
                    acc.add(ch)
                    if _norm(ch.stereotype) == "mixin":
                        collect_mixin_descendants(ch, acc)

        for cls in self.model.classes:
            if _norm(cls.stereotype) != "mixin":
                continue
            descendants_set: Set[OntoUMLClass] = set()
            collect_mixin_descendants(cls, descendants_set)
            descendants = list(descendants_set)
            if not descendants:
                continue

            rigid_desc = [d for d in descendants if _norm(d.stereotype) in RIGID_STEREOTYPES]
            anti_rigid_desc = [d for d in descendants if _norm(d.stereotype) in ANTI_RIGID_STEREOTYPES]

            if not anti_rigid_desc:
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="MixRig",
                    title="Mixin with Same Rigidity (All Rigid)",
                    message=(
                        f"Mixin '{cls.name}' has only rigid subtypes ({', '.join(d.name for d in descendants)}). "
                        f"Mixins must be semi-rigid."
                    ),
                    affected_elements=[cls.name] + [d.name for d in descendants],
                    suggestion=f"Change stereotype of '{cls.name}' to 'Category'.",
                ))
            elif not rigid_desc:
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="MixRig",
                    title="Mixin with Same Rigidity (All Anti-Rigid)",
                    message=(
                        f"Mixin '{cls.name}' has only anti-rigid subtypes ({', '.join(d.name for d in descendants)}). "
                        f"Mixins must be semi-rigid."
                    ),
                    affected_elements=[cls.name] + [d.name for d in descendants],
                    suggestion=f"Change stereotype of '{cls.name}' to 'RoleMixin' or 'PhaseMixin'.",
                ))

    def check_mult_dep(self) -> None:
        """11. MultDep: Multiple Relational Dependency."""
        checked = {"kind", "quantity", "collective", "role", "phase", "subkind"}
        for cls in self.model.classes:
            if _norm(cls.stereotype) not in checked:
                continue
            relators: List[OntoUMLClass] = []
            for assoc in self.model.get_associations_for_class(cls):
                if _norm(assoc.stereotype) == "mediation" or not assoc.stereotype:
                    other_cls = self._resolve_end_class(self.model.get_other_end(assoc, cls))
                    if other_cls and _norm(other_cls.stereotype) == "relator":
                        if other_cls not in relators:
                            relators.append(other_cls)

            independent_relators: List[OntoUMLClass] = []
            for r in relators:
                ancestors = self.model.get_ancestors(r)
                if not any(other in ancestors for other in relators if other != r):
                    independent_relators.append(r)

            if len(independent_relators) > 1:
                names = [r.name for r in independent_relators]
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="MultDep",
                    title="Multiple Relational Dependency",
                    message=(
                        f"{cls.stereotype or 'Class'} '{cls.name}' is mediated by multiple independent "
                        f"relators: {', '.join(names)}."
                    ),
                    affected_elements=[cls.name] + names,
                    suggestion=f"Split '{cls.name}' into separate roles, one for each relator.",
                ))

    def check_part_over(self) -> None:
        """12. PartOver: Part Shared Across Overlapping Wholes."""
        checked = RIGID_SORTALS | {"phase", "role", "category", "mixin", "rolemixin"}
        for cls in self.model.classes:
            if _norm(cls.stereotype) not in checked:
                continue
            whole_ends: List[OntoUMLEnd] = []
            whole_classes: List[OntoUMLClass] = []
            for assoc in self.model.associations:
                if _norm(assoc.stereotype) not in PART_WHOLE_STEREOTYPES:
                    continue
                wp = self._get_whole_and_part_ends(assoc)
                if not wp:
                    continue
                whole_end, _, whole_cls, part_cls = wp
                if part_cls.id == cls.id:
                    whole_ends.append(whole_end)
                    whole_classes.append(whole_cls)

            if len(whole_classes) < 2:
                continue
            total_upper = sum(_upper_as_float(we) for we in whole_ends)
            if total_upper >= 2 and self._has_overlapping_pair(whole_classes):
                w_names = [w.name for w in whole_classes]
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="PartOver",
                    title="Part Shared Across Overlapping Wholes",
                    message=(
                        f"'{cls.name}' is part of multiple wholes with possible overlap ({', '.join(w_names)})."
                    ),
                    affected_elements=[cls.name] + w_names,
                    suggestion="Verify exclusive ownership or add {disjoint} constraints across the wholes.",
                ))

    def check_rel_comp(self) -> None:
        """13. RelComp: Relation Composition."""
        for assoc_a in self.model.associations:
            if not assoc_a.source_end or not assoc_a.target_end:
                continue
            if not (assoc_a.target_end.lower > 0 and (assoc_a.target_end.upper == -1 or assoc_a.target_end.upper > 1)):
                continue
            s_a = self._resolve_end_class(assoc_a.source_end)
            t_a = self._resolve_end_class(assoc_a.target_end)
            if not s_a or not t_a:
                continue

            for assoc_b in self.model.associations:
                if assoc_b.id == assoc_a.id:
                    continue
                s_b = self._resolve_end_class(assoc_b.source_end)
                t_b = self._resolve_end_class(assoc_b.target_end)
                if not s_b or not t_b:
                    continue
                sb_anc = self._ancestors_and_self(s_b)
                tb_anc = self._ancestors_and_self(t_b)
                if (t_a in sb_anc and t_a in tb_anc) or (s_a in sb_anc and s_a in tb_anc):
                    self.issues.append(OntoUMLIssue(
                        severity="WARNING",
                        code="RelComp",
                        title="Relation Composition",
                        message=(
                            f"Association '{_assoc_label(assoc_a)}' forms a RelComp anti-pattern with "
                            f"'{_assoc_label(assoc_b)}'."
                        ),
                        affected_elements=[_assoc_label(assoc_a), _assoc_label(assoc_b)],
                        suggestion=(
                            "Verify whether instances related via the first association can/must also "
                            "participate in the second relation (transitivity/existential constraint)."
                        ),
                    ))
                    break

    def check_rel_over(self) -> None:
        """14. RelOver: Relator Mediating Overlapping Types."""
        for cls in self.model.classes:
            if _norm(cls.stereotype) != "relator":
                continue
            meds = self._mediations_for_relator(cls)
            if len(meds) < 2:
                continue
            mediated_ends = [m[2] for m in meds]
            mediated_classes = [m[3] for m in meds]
            total_upper = sum(_upper_as_float(me) for me in mediated_ends)
            if total_upper > 2 and self._has_overlapping_pair(mediated_classes):
                m_names = [mc.name for mc in mediated_classes]
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="RelOver",
                    title="Relator Mediating Overlapping Types",
                    message=(
                        f"Relator '{cls.name}' mediates multiple types with possible overlap: "
                        f"{', '.join(m_names)}."
                    ),
                    affected_elements=[cls.name] + m_names,
                    suggestion=(
                        "Add a {disjoint} constraint between mediated roles or an OCL constraint "
                        "preventing the same individual from playing both roles in one relator instance."
                    ),
                ))

    def check_rel_rig(self) -> None:
        """15. RelRig: Relator Mediating Rigid Types."""
        for cls in self.model.classes:
            if _norm(cls.stereotype) != "relator":
                continue
            for assoc in self.model.get_associations_for_class(cls):
                if _norm(assoc.stereotype) != "mediation" and assoc.stereotype:
                    continue
                other_end = self.model.get_other_end(assoc, cls)
                other_cls = self._resolve_end_class(other_end)
                if not other_end or not other_cls:
                    continue
                if _norm(other_cls.stereotype) in RIGID_SORTALS:
                    if other_end.lower == 0 or not other_end.is_read_only:
                        mult = other_end.multiplicity_str()
                        self.issues.append(OntoUMLIssue(
                            severity="WARNING",
                            code="RelRig",
                            title="Relator Mediating Rigid Type",
                            message=(
                                f"Relator '{cls.name}' directly mediates rigid type '{other_cls.name}' "
                                f"(multiplicity {mult}, isReadOnly={other_end.is_read_only})."
                            ),
                            affected_elements=[cls.name, other_cls.name],
                            suggestion=(
                                f"Introduce a specialized 'Role' under '{other_cls.name}' to capture "
                                f"contingent relational participation, or mark the rigid end isReadOnly."
                            ),
                        ))

    def check_rel_spec(self) -> None:
        """16. RelSpec: Relation Specialization."""
        seen_pairs: Set[Tuple[str, str]] = set()
        for assoc_a in self.model.associations:
            s_a = self._resolve_end_class(assoc_a.source_end)
            t_a = self._resolve_end_class(assoc_a.target_end)
            if not s_a or not t_a:
                continue
            for assoc_b in self.model.associations:
                if assoc_b.id == assoc_a.id:
                    continue
                pair_key = (min(assoc_a.id, assoc_b.id), max(assoc_a.id, assoc_b.id))
                if pair_key in seen_pairs:
                    continue
                s_b = self._resolve_end_class(assoc_b.source_end)
                t_b = self._resolve_end_class(assoc_b.target_end)
                if not s_b or not t_b:
                    continue
                sb_anc = self._ancestors_and_self(s_b)
                tb_anc = self._ancestors_and_self(t_b)
                sa_anc = self._ancestors_and_self(s_a)
                ta_anc = self._ancestors_and_self(t_a)

                matches_ab = (s_a in sb_anc and t_a in tb_anc) or (t_a in sb_anc and s_a in tb_anc)
                matches_ba = (s_b in sa_anc and t_b in ta_anc) or (t_b in sa_anc and s_b in ta_anc)
                if matches_ab or matches_ba:
                    seen_pairs.add(pair_key)
                    self.issues.append(OntoUMLIssue(
                        severity="WARNING",
                        code="RelSpec",
                        title="Relation Specialization",
                        message=(
                            f"Association '{_assoc_label(assoc_a)}' is in a RelSpec anti-pattern with "
                            f"'{_assoc_label(assoc_b)}' (overlapping generalized/specialized endpoints)."
                        ),
                        affected_elements=[_assoc_label(assoc_a), _assoc_label(assoc_b)],
                        suggestion=(
                            "Clarify whether one association subsets, redefines, or is disjoint from "
                            "the other using OCL or UML association specialization."
                        ),
                    ))

    def check_rep_rel(self) -> None:
        """17. RepRel: Repeatable Relator."""
        for cls in self.model.classes:
            if _norm(cls.stereotype) != "relator":
                continue
            meds = self._mediations_for_relator(cls, include_ancestors=True)
            if not meds:
                continue
            if all(rel_end.upper == -1 or rel_end.upper > 1 for _, rel_end, _, _ in meds):
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="RepRel",
                    title="Repeatable Relator",
                    message=(
                        f"Relator '{cls.name}' has upper multiplicity > 1 on all mediations, meaning "
                        f"identical relator instances may coexist between the exact same participants."
                    ),
                    affected_elements=[cls.name],
                    suggestion=(
                        "Check if the relator needs historical/temporal constraints, an upper bound of 1 "
                        "on at least one mediation, or an OCL uniqueness constraint."
                    ),
                ))

    def check_undef_formal(self) -> None:
        """18. UndefFormal: Undefined Formal Relation."""
        for assoc in self.model.associations:
            if _norm(assoc.stereotype) not in ("domainformal", "formal"):
                continue
            s_cls = self._resolve_end_class(assoc.source_end)
            t_cls = self._resolve_end_class(assoc.target_end)
            if not s_cls or not t_cls:
                continue
            s_defined = self._has_attribute_or_aspect(s_cls, aspect_stereotypes=("quality",))
            t_defined = self._has_attribute_or_aspect(t_cls, aspect_stereotypes=("quality",))
            if not (s_defined and t_defined):
                missing = [c.name for c, ok in ((s_cls, s_defined), (t_cls, t_defined)) if not ok]
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="UndefFormal",
                    title="Undefined Formal Relation",
                    message=(
                        f"DomainFormal association '{_assoc_label(assoc)}' connects elements lacking "
                        f"intrinsic attributes or qualities ({', '.join(missing)}) to ground comparison."
                    ),
                    affected_elements=[_assoc_label(assoc)] + missing,
                    suggestion=(
                        "Add intrinsic attributes or characterized Qualities on both endpoints, or "
                        "change the relation to a Material relation with a Relator."
                    ),
                ))

    def check_undef_phase(self) -> None:
        """19. UndefPhase: Undefined Phase Partition."""
        reported_parents: Set[str] = set()

        # Check phase GeneralizationSets first (matching OpenPonk OPOntoUMLUndefPhaseAntipatternRule)
        for gs in self.model.generalization_sets:
            specs = self._gs_specifics(gs)
            if not specs or not all(_norm(s.stereotype) == "phase" for s in specs):
                continue
            parent = self._gs_general(gs)
            if not parent or _norm(parent.stereotype) in NON_SORTAL_STEREOTYPES:
                continue
            parent_ok = self._has_attribute_or_aspect(parent, ("quality", "mode"), include_ancestors=True)
            phases_without_disc = [
                p for p in specs
                if not self._has_attribute_or_aspect(p, ("quality", "mode"), include_ancestors=False)
            ]
            phases_ok = len(specs) > 1 and len(phases_without_disc) <= 1
            if not parent_ok and not phases_ok:
                reported_parents.add(parent.id)
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="UndefPhase",
                    title="Undefined Phase Partition",
                    message=(
                        f"Classifier '{parent.name}' is partitioned into phases "
                        f"({', '.join(p.name for p in specs)}) in GeneralizationSet '{gs.name or 'GS'}' "
                        f"but lacks any discriminator attribute or characterized Quality/Mode."
                    ),
                    affected_elements=[parent.name] + [p.name for p in specs],
                    suggestion=(
                        f"Add a state attribute (e.g. 'status') or a characterized Quality/Mode to '{parent.name}' "
                        f"to define phase transition criteria."
                    ),
                ))

        # Also catch parent classifiers with Phase children even before a GS is created
        for cls in self.model.classes:
            if cls.id in reported_parents:
                continue
            phases = [c for c in self.model.get_children(cls) if _norm(c.stereotype) == "phase"]
            if not phases:
                continue
            if not self._has_attribute_or_aspect(cls, ("quality", "mode"), include_ancestors=True):
                reported_parents.add(cls.id)
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="UndefPhase",
                    title="Undefined Phase Partition",
                    message=(
                        f"Classifier '{cls.name}' is partitioned into phases "
                        f"({', '.join(p.name for p in phases)}) but lacks any discriminator attribute "
                        f"or characterized Quality/Mode."
                    ),
                    affected_elements=[cls.name] + [p.name for p in phases],
                    suggestion=(
                        f"Add a state attribute (e.g. 'status') or a characterized Quality to '{cls.name}' "
                        f"to define transition criteria."
                    ),
                ))

    def check_whole_over(self) -> None:
        """20. WholeOver: Whole with Overlapping Parts."""
        checked = RIGID_SORTALS | {"phase", "role", "category", "mixin", "rolemixin"}
        for cls in self.model.classes:
            if _norm(cls.stereotype) not in checked:
                continue
            part_ends: List[OntoUMLEnd] = []
            part_classes: List[OntoUMLClass] = []
            for assoc in self.model.associations:
                if _norm(assoc.stereotype) not in PART_WHOLE_STEREOTYPES:
                    continue
                wp = self._get_whole_and_part_ends(assoc)
                if not wp:
                    continue
                _, part_end, whole_cls, part_cls = wp
                if whole_cls.id == cls.id:
                    part_ends.append(part_end)
                    part_classes.append(part_cls)

            if len(part_classes) < 2:
                continue
            total_upper = sum(_upper_as_float(pe) for pe in part_ends)
            if total_upper >= 2 and self._has_overlapping_pair(part_classes):
                p_names = [p.name for p in part_classes]
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="WholeOver",
                    title="Whole with Overlapping Parts",
                    message=(
                        f"Whole '{cls.name}' has multiple parts with possible overlap ({', '.join(p_names)})."
                    ),
                    affected_elements=[cls.name] + p_names,
                    suggestion="Ensure part types are separated by a {disjoint} GeneralizationSet or distinct Kinds.",
                ))

    # -------------------------------------------------------------------------
    # Ontological Axioms, Mereological & Structural Rules
    # -------------------------------------------------------------------------

    def check_phase_partitions(self) -> None:
        """Verify Phase partitioning rules (OrphanPhase, MissingPhasePartition, IncompletePhasePartition, SolitaryPhase)."""
        phases_by_parent: Dict[str, List[OntoUMLClass]] = {}

        for cls in self.model.classes:
            if _norm(cls.stereotype) != "phase":
                continue
            parents = self.model.get_parents(cls)
            if not parents:
                self.issues.append(OntoUMLIssue(
                    severity="ERROR",
                    code="OrphanPhase",
                    title="Phase Without Parent Classifier",
                    message=f"Phase '{cls.name}' does not specialize any classifier. Phases must specialize an identity provider.",
                    affected_elements=[cls.name],
                    suggestion=f"Make '{cls.name}' extend a Kind or SubKind (e.g. extends 'ParentName').",
                ))
                continue

            for p in parents:
                phases_by_parent.setdefault(p.name or p.id, []).append(cls)

        for p_key, phase_list in phases_by_parent.items():
            parent_cls = self.model.get_class(p_key)
            parent_name = parent_cls.name if parent_cls else p_key

            matching_gsets = [
                gs
                for gs in self.model.generalization_sets
                if gs.general_classifier
                and (gs.general_classifier == parent_name or (parent_cls and gs.general_classifier == parent_cls.id))
            ]

            phases_without_gs = [
                ph
                for ph in phase_list
                if not any(ph.name in gs.generalizations or ph.id in gs.generalizations for gs in matching_gsets)
            ]
            if phases_without_gs:
                p_names = [ph.name for ph in phases_without_gs]
                self.issues.append(OntoUMLIssue(
                    severity="ERROR",
                    code="MissingPhasePartition",
                    title="Missing Phase Partition (Generalization Set)",
                    message=(
                        f"Phases ({', '.join(p_names)}) under '{parent_name}' do not belong to a Generalization Set. "
                        f"In OntoUML, Phases MUST form a partition with {{disjoint, complete}}."
                    ),
                    affected_elements=[parent_name] + p_names,
                    suggestion=(
                        f"Create a GeneralizationSet '{parent_name}Phases' on '{parent_name}' with "
                        f"disjoint: true, complete: true, generalizations: {p_names}."
                    ),
                ))

            for gs in matching_gsets:
                gs_phases = [ph for ph in phase_list if ph.name in gs.generalizations or ph.id in gs.generalizations]
                if not gs_phases:
                    continue

                if not gs.is_disjoint or not gs.is_complete:
                    self.issues.append(OntoUMLIssue(
                        severity="ERROR",
                        code="IncompletePhasePartition",
                        title="Phase Partition Must Be Disjoint & Complete",
                        message=(
                            f"Generalization Set '{gs.name or 'GS'}' covering phases "
                            f"({', '.join(ph.name for ph in gs_phases)}) under '{parent_name}' is not marked "
                            f"{{disjoint, complete}} (is_disjoint={gs.is_disjoint}, is_complete={gs.is_complete})."
                        ),
                        affected_elements=[parent_name] + [ph.name for ph in gs_phases],
                        suggestion="Set disjoint: true and complete: true on this Generalization Set.",
                    ))

                if len(gs_phases) < 2:
                    self.issues.append(OntoUMLIssue(
                        severity="WARNING",
                        code="SolitaryPhase",
                        title="Solitary Phase Detected",
                        message=(
                            f"Phase '{gs_phases[0].name}' is the only phase under '{parent_name}'. "
                            f"A phase partition requires at least two mutually exclusive states."
                        ),
                        affected_elements=[parent_name, gs_phases[0].name],
                        suggestion=f"Add complementary phase(s) to '{parent_name}'.",
                    ))

    def check_sortal_identity_backbone(self) -> None:
        """Every sortal must trace to exactly one identity provider."""
        for cls in self.model.classes:
            st = _norm(cls.stereotype)
            if st not in SORTAL_STEREOTYPES:
                continue

            providers = self._get_identity_providers(cls)

            if st in ("subkind", "phase", "role"):
                if len(providers) == 0:
                    self.issues.append(OntoUMLIssue(
                        severity="ERROR",
                        code="NoIdentityProvider",
                        title="Missing Identity Provider",
                        message=(
                            f"Sortal '{cls.name}' ({cls.stereotype}) does not inherit identity from any "
                            f"identity provider (Kind, Collective, Quantity, Relator, Quality, Mode)."
                        ),
                        affected_elements=[cls.name],
                        suggestion=f"Make '{cls.name}' specialize a Kind, Collective, Quantity, or Relator.",
                    ))
                elif len(providers) > 1:
                    names = [p.name for p in providers]
                    self.issues.append(OntoUMLIssue(
                        severity="ERROR",
                        code="MultipleIdentityProviders",
                        title="Multiple Identity Providers Conflict",
                        message=(
                            f"Sortal '{cls.name}' inherits conflicting identity principles from multiple "
                            f"identity providers: {', '.join(names)}. An individual must have exactly one identity provider."
                        ),
                        affected_elements=[cls.name] + names,
                        suggestion=(
                            "Refactor hierarchy so common properties are generalized into a 'Category' or 'Mixin'."
                        ),
                    ))

            if st in IDENTITY_PROVIDERS:
                ancestor_providers = [
                    p for p in self.model.get_ancestors(cls) if _norm(p.stereotype) in IDENTITY_PROVIDERS
                ]
                if ancestor_providers:
                    names = [p.name for p in ancestor_providers]
                    self.issues.append(OntoUMLIssue(
                        severity="ERROR",
                        code="IdentityProviderSpecializesIdentityProvider",
                        title="Identity Provider Specialization",
                        message=(
                            f"Identity provider '{cls.name}' ({cls.stereotype}) cannot specialize another "
                            f"identity provider ({', '.join(names)})."
                        ),
                        affected_elements=[cls.name] + names,
                        suggestion=f"Change '{cls.name}' to 'SubKind' or specialize a 'Category'.",
                    ))

    def check_rigidity_rules(self) -> None:
        """Rigid type cannot specialize an anti-rigid type."""
        for cls in self.model.classes:
            if _norm(cls.stereotype) not in RIGID_STEREOTYPES:
                continue
            for parent in self.model.get_parents(cls):
                if _norm(parent.stereotype) in ANTI_RIGID_STEREOTYPES:
                    self.issues.append(OntoUMLIssue(
                        severity="ERROR",
                        code="RigiditySpecializationViolation",
                        title="Rigid Specializing Anti-Rigid Violation",
                        message=(
                            f"Rigid type '{cls.name}' ({cls.stereotype}) cannot specialize "
                            f"anti-rigid type '{parent.name}' ({parent.stereotype})."
                        ),
                        affected_elements=[cls.name, parent.name],
                        suggestion=f"Remove generalization or change '{cls.name}' to Phase/Role.",
                    ))

    def check_non_sortal_abstraction(self) -> None:
        """Non-sortals (Category, Mixin, RoleMixin, PhaseMixin) must be abstract."""
        for cls in self.model.classes:
            if _norm(cls.stereotype) in NON_SORTAL_STEREOTYPES and not cls.is_abstract:
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="NonSortalNotAbstract",
                    title="Non-Sortal Must Be Abstract",
                    message=(
                        f"Non-sortal '{cls.name}' ({cls.stereotype}) must be abstract because it does not "
                        f"provide an identity principle and cannot have direct instances."
                    ),
                    affected_elements=[cls.name],
                    suggestion=f"Mark '{cls.name}' as abstract (is_abstract = True).",
                ))

    def check_mereological_constraints(self) -> None:
        """Check SubCollectionOf, SubQuantityOf, and Containment stereotype rules."""
        for assoc in self.model.associations:
            st = _norm(assoc.stereotype)
            if st not in MEREOLOGICAL_STEREOTYPES:
                continue
            s_cls = self._resolve_end_class(assoc.source_end)
            t_cls = self._resolve_end_class(assoc.target_end)
            if not s_cls or not t_cls:
                continue
            s_st, t_st = _norm(s_cls.stereotype), _norm(t_cls.stereotype)

            if st == "subcollectionof" and (s_st != "collective" or t_st != "collective"):
                self.issues.append(OntoUMLIssue(
                    severity="ERROR",
                    code="SubCollectionOfNonCollective",
                    title="Invalid subCollectionOf Stereotypes",
                    message=(
                        f"subCollectionOf association '{assoc.name or assoc.id}' must connect two Collectives, "
                        f"but connects '{s_cls.name}' ({s_cls.stereotype}) and '{t_cls.name}' ({t_cls.stereotype})."
                    ),
                    affected_elements=[s_cls.name, t_cls.name],
                    suggestion="Ensure both classes are stereotyped as 'Collective'.",
                ))
            elif st == "subquantityof":
                if s_st != "quantity" or t_st != "quantity":
                    self.issues.append(OntoUMLIssue(
                        severity="ERROR",
                        code="SubQuantityOfNonQuantity",
                        title="Invalid subQuantityOf Stereotypes",
                        message=(
                            f"subQuantityOf association '{assoc.name or assoc.id}' must connect two Quantities, "
                            f"but connects '{s_cls.name}' ({s_cls.stereotype}) and '{t_cls.name}' ({t_cls.stereotype})."
                        ),
                        affected_elements=[s_cls.name, t_cls.name],
                        suggestion="Ensure both classes are stereotyped as 'Quantity'.",
                    ))
                if not assoc.is_essential:
                    self.issues.append(OntoUMLIssue(
                        severity="WARNING",
                        code="SubQuantityNotEssential",
                        title="subQuantityOf Must Be Essential",
                        message=(
                            f"subQuantityOf association between '{s_cls.name}' and '{t_cls.name}' represents "
                            f"continuous matter and must be marked with tag {{essential}}."
                        ),
                        affected_elements=[assoc.name or assoc.id, s_cls.name, t_cls.name],
                        suggestion="Set tag 'essential = True' on this subQuantityOf association.",
                    ))
            elif st == "containment" and "quantity" not in (s_st, t_st):
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="ContainmentWithoutQuantity",
                    title="Containment Without Quantity",
                    message=(
                        f"Containment association connects '{s_cls.name}' and '{t_cls.name}'. "
                        f"Containment models continuous substances ('Quantity') in containers ('Kind')."
                    ),
                    affected_elements=[s_cls.name, t_cls.name],
                    suggestion="Ensure one end is a Quantity (e.g. Wine, Water, Fuel).",
                ))

    def check_mereological_cycles(self) -> None:
        """Mereological Irreflexivity & Cycle Detection."""
        edges: List[Tuple[str, str, str]] = []

        for assoc in self.model.associations:
            if _norm(assoc.stereotype) not in MEREOLOGICAL_STEREOTYPES:
                continue
            wp = self._get_whole_and_part_ends(assoc)
            if not wp:
                continue
            _, _, whole_cls, part_cls = wp
            if part_cls.id == whole_cls.id or part_cls.name == whole_cls.name:
                self.issues.append(OntoUMLIssue(
                    severity="ERROR",
                    code="MereologicalReflexivity",
                    title="Mereological Irreflexivity Violation",
                    message=(
                        f"Class '{part_cls.name}' is defined as a part of itself via mereological relation "
                        f"'{assoc.name or assoc.id}' («{assoc.stereotype}»). Part-whole relations are strictly irreflexive."
                    ),
                    affected_elements=[part_cls.name],
                    suggestion=f"Remove the reflexive part-whole relation on '{part_cls.name}'.",
                ))
            else:
                edges.append((part_cls.name, whole_cls.name, assoc.name or assoc.id))

        adj: Dict[str, List[str]] = {}
        for p, w, _ in edges:
            adj.setdefault(p, []).append(w)

        visited: Dict[str, int] = {}
        cycle_keys: Set[str] = set()

        def dfs(node: str, path: List[str]) -> None:
            visited[node] = 1
            for nxt in adj.get(node, []):
                if visited.get(nxt) == 1:
                    cycle_idx = path.index(nxt) if nxt in path else 0
                    full_cycle = path[cycle_idx:] + [nxt]
                    cycle_key = "->".join(sorted(full_cycle))
                    if cycle_key not in cycle_keys:
                        cycle_keys.add(cycle_key)
                        cycle_repr = " -> ".join(full_cycle)
                        self.issues.append(OntoUMLIssue(
                            severity="ERROR",
                            code="MereologicalCycle",
                            title="Mereological Part-Whole Cycle",
                            message=(
                                f"Part-whole cycle detected: {cycle_repr}. Mereological relations are asymmetric "
                                f"and an entity cannot directly or indirectly contain itself as a part."
                            ),
                            affected_elements=full_cycle,
                            suggestion=f"Break the part-whole cycle by removing one of the relations in {cycle_repr}.",
                        ))
                elif visited.get(nxt, 0) == 0:
                    dfs(nxt, path + [nxt])
            visited[node] = 2

        for node in list(adj.keys()):
            if visited.get(node, 0) == 0:
                dfs(node, [node])

    def check_characterization_rules(self) -> None:
        """Characterization must connect Quality/Mode to a bearer with 1..1 bearer multiplicity."""
        for assoc in self.model.associations:
            if _norm(assoc.stereotype) != "characterization":
                continue
            s_cls = self._resolve_end_class(assoc.source_end)
            t_cls = self._resolve_end_class(assoc.target_end)
            if not s_cls or not t_cls or not assoc.source_end or not assoc.target_end:
                continue

            s_is_aspect = _norm(s_cls.stereotype) in ("quality", "mode")
            t_is_aspect = _norm(t_cls.stereotype) in ("quality", "mode")

            if not s_is_aspect and not t_is_aspect:
                self.issues.append(OntoUMLIssue(
                    severity="ERROR",
                    code="CharacterizationNonAspect",
                    title="Invalid Characterization Stereotypes",
                    message=(
                        f"Characterization '{assoc.name or assoc.id}' must connect an intrinsic aspect "
                        f"(Quality or Mode) to a bearer, but connects '{s_cls.name}' ({s_cls.stereotype}) "
                        f"and '{t_cls.name}' ({t_cls.stereotype})."
                    ),
                    affected_elements=[s_cls.name, t_cls.name],
                    suggestion="Ensure one end is stereotyped as 'Quality' or 'Mode'.",
                ))
                continue

            if s_is_aspect and not t_is_aspect:
                bearer_cls, bearer_end = t_cls, assoc.target_end
            elif t_is_aspect and not s_is_aspect:
                bearer_cls, bearer_end = s_cls, assoc.source_end
            else:
                bearer_cls, bearer_end = t_cls, assoc.target_end

            if bearer_end.lower != 1 or bearer_end.upper != 1:
                self.issues.append(OntoUMLIssue(
                    severity="WARNING",
                    code="CharacterizationBearerMultiplicity",
                    title="Characterization Bearer Multiplicity Violation",
                    message=(
                        f"Bearer end '{bearer_cls.name}' of Characterization '{assoc.name or assoc.id}' "
                        f"has multiplicity {bearer_end.multiplicity_str()}. An aspect must inhere in exactly one bearer (1..1)."
                    ),
                    affected_elements=[assoc.name or assoc.id, bearer_cls.name],
                    suggestion=f"Set multiplicity on bearer '{bearer_cls.name}' to '1' or '1..1'.",
                ))

    def check_modal_tags(self) -> None:
        """Modal tags (essential, inseparable, immutablePart, immutableWhole) require lower >= 1."""
        for assoc in self.model.associations:
            if not assoc.source_end or not assoc.target_end:
                continue
            wp = self._get_whole_and_part_ends(assoc)
            whole_end = wp[0] if wp else assoc.target_end
            part_end = wp[1] if wp else assoc.source_end

            checks = [
                (assoc.is_essential, part_end, "Essential Part Multiplicity Violation", "essential", "part"),
                (assoc.is_inseparable, whole_end, "Inseparable Whole Multiplicity Violation", "inseparable", "whole"),
                (assoc.is_immutable_part, part_end, "Immutable Part Multiplicity Violation", "immutablePart", "part"),
                (assoc.is_immutable_whole, whole_end, "Immutable Whole Multiplicity Violation", "immutableWhole", "whole"),
            ]
            for enabled, end, title, tag_name, role_label in checks:
                if enabled and end.lower == 0:
                    self.issues.append(OntoUMLIssue(
                        severity="ERROR",
                        code="ModalMultiplicityViolation",
                        title=title,
                        message=(
                            f"Association '{assoc.name or assoc.id}' is marked {{{tag_name}}}, but {role_label} end "
                            f"'{end.class_name or end.class_id}' has minimum multiplicity 0 ({end.multiplicity_str()})."
                        ),
                        affected_elements=[assoc.name or assoc.id],
                        suggestion=f"Increase {role_label} end minimum multiplicity to at least 1.",
                    ))

    def check_relator_mediations(self) -> None:
        """Every Relator must have >= 1 mediation and total mediated lower multiplicity >= 2."""
        for cls in self.model.classes:
            if _norm(cls.stereotype) != "relator":
                continue
            meds = self._mediations_for_relator(cls)
            if not meds:
                self.issues.append(OntoUMLIssue(
                    severity="ERROR",
                    code="RelatorInsufficientMediations",
                    title="Relator Has No Mediations",
                    message=f"Relator '{cls.name}' is not connected to any Mediation association.",
                    affected_elements=[cls.name],
                    suggestion=f"Connect '{cls.name}' to at least two mediated Roles via Mediation associations.",
                ))
                continue

            total_lower = sum(max(0, med_end.lower) for _, _, med_end, _ in meds)
            if total_lower < 2:
                self.issues.append(OntoUMLIssue(
                    severity="ERROR",
                    code="RelatorInsufficientMediations",
                    title="Relator Insufficient Mediated Multiplicity",
                    message=(
                        f"Relator '{cls.name}' has total mediated minimum multiplicity {total_lower} (< 2). "
                        f"A Relator must mediate at least two distinct participants."
                    ),
                    affected_elements=[cls.name],
                    suggestion=(
                        f"Ensure '{cls.name}' has mediations whose mediated ends have total minimum multiplicity >= 2."
                    ),
                ))


def check_model(model: OntoUMLModel) -> List[OntoUMLIssue]:
    """Runs all anti-pattern and ontological rule checks on the model."""
    validator = OntoUMLValidator(model)
    return validator.validate()


validate_model = check_model
