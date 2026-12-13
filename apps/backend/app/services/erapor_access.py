"""Scoped e-Rapor access for teachers.

Admins keep full access. A teacher's grade-entry scope is derived from three
existing data sources:

* ``rombels.homeroom_teacher_id`` -> all subjects in the homeroom.
* ``teacher_subjects`` -> subjects the teacher is assigned to.
* ``schedule_events`` (KBM) -> the classes where the teacher teaches a subject.

A subject assigned to a teacher but not scheduled at all in an academic year
falls back to every rombel of that year, so grade entry remains usable while
the schedule is still being completed.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session, selectinload

from app.models import (
    AcademicYear,
    Role,
    Rombel,
    ScheduleEvent,
    ScheduleEventType,
    Teacher,
    User,
)


@dataclass(frozen=True)
class ErapoScope:
    role: Role
    teacher_id: UUID | None = None
    homeroom_pairs: frozenset[tuple[UUID, UUID]] = frozenset()
    homeroom_rombel_ids: frozenset[UUID] = frozenset()
    assigned_subject_ids: frozenset[UUID] = frozenset()
    subject_names: tuple[str, ...] = ()
    teacher_pairs_by_year: dict[UUID, frozenset[tuple[UUID, UUID]]] = field(
        default_factory=dict
    )
    global_scheduled_subjects_by_year: dict[UUID, frozenset[UUID]] = field(
        default_factory=dict
    )

    @property
    def is_admin(self) -> bool:
        return self.role == Role.ADMIN

    @property
    def is_homeroom_teacher(self) -> bool:
        return bool(self.homeroom_rombel_ids)

    @property
    def is_subject_teacher(self) -> bool:
        return bool(self.assigned_subject_ids)

    def can_access_rombel(self, academic_year_id: UUID, rombel_id: UUID) -> bool:
        if self.is_admin:
            return True
        if (academic_year_id, rombel_id) in self.homeroom_pairs:
            return True
        pairs = self.teacher_pairs_by_year.get(academic_year_id, frozenset())
        if any(rid == rombel_id for rid, _ in pairs):
            return True
        globally_scheduled = self.global_scheduled_subjects_by_year.get(
            academic_year_id, frozenset()
        )
        # A subject that is assigned but not scheduled at all in this academic
        # year opens every rombel for that subject.
        return any(
            subject_id not in globally_scheduled
            for subject_id in self.assigned_subject_ids
        )

    def allowed_subject_ids(
        self,
        academic_year_id: UUID,
        rombel_id: UUID,
        available_subject_ids: set[UUID],
    ) -> set[UUID]:
        if self.is_admin:
            return set(available_subject_ids)
        if (academic_year_id, rombel_id) in self.homeroom_pairs:
            return set(available_subject_ids)
        pairs = self.teacher_pairs_by_year.get(academic_year_id, frozenset())
        globally_scheduled = self.global_scheduled_subjects_by_year.get(
            academic_year_id, frozenset()
        )
        allowed: set[UUID] = set()
        for subject_id in self.assigned_subject_ids & available_subject_ids:
            if (rombel_id, subject_id) in pairs or subject_id not in globally_scheduled:
                allowed.add(subject_id)
        return allowed

    def can_grade(
        self, academic_year_id: UUID, rombel_id: UUID, subject_id: UUID
    ) -> bool:
        if not self.can_access_rombel(academic_year_id, rombel_id):
            return False
        if self.is_admin or (academic_year_id, rombel_id) in self.homeroom_pairs:
            return True
        if subject_id not in self.assigned_subject_ids:
            return False
        pairs = self.teacher_pairs_by_year.get(academic_year_id, frozenset())
        if (rombel_id, subject_id) in pairs:
            return True
        globally_scheduled = self.global_scheduled_subjects_by_year.get(
            academic_year_id, frozenset()
        )
        return subject_id not in globally_scheduled


def _global_scheduled_subjects(db: Session) -> dict[UUID, frozenset[UUID]]:
    rows = (
        db.query(ScheduleEvent.academic_year_id, ScheduleEvent.subject_id)
        .filter(ScheduleEvent.event_type == ScheduleEventType.KBM)
        .distinct()
        .all()
    )
    by_year: dict[UUID, set[UUID]] = defaultdict(set)
    for academic_year_id, subject_id in rows:
        by_year[academic_year_id].add(subject_id)
    return {key: frozenset(value) for key, value in by_year.items()}


def resolve_erapor_scope(db: Session, user: User) -> ErapoScope:
    if user.role == Role.ADMIN:
        return ErapoScope(role=Role.ADMIN)

    teacher = (
        db.query(Teacher)
        .options(selectinload(Teacher.subjects))
        .filter(Teacher.user_id == user.id, Teacher.is_active.is_(True))
        .first()
    )
    if teacher is None:
        return ErapoScope(role=Role.GURU)

    assigned_subject_ids = frozenset(subject.id for subject in teacher.subjects)
    homeroom_rombels = (
        db.query(Rombel)
        .filter(Rombel.homeroom_teacher_id == user.id)
        .all()
    )
    homeroom_pairs = frozenset(
        (rombel.academic_year_id, rombel.id)
        for rombel in homeroom_rombels
        if rombel.academic_year_id is not None
    )

    events = (
        db.query(ScheduleEvent)
        .options(selectinload(ScheduleEvent.additional_rombels))
        .filter(
            ScheduleEvent.teacher_id == teacher.id,
            ScheduleEvent.event_type == ScheduleEventType.KBM,
        )
        .all()
    )
    pairs_by_year: dict[UUID, set[tuple[UUID, UUID]]] = defaultdict(set)
    for event in events:
        if event.subject_id not in assigned_subject_ids:
            continue
        for rombel_id in event.rombel_ids:
            pairs_by_year[event.academic_year_id].add((rombel_id, event.subject_id))

    return ErapoScope(
        role=Role.GURU,
        teacher_id=teacher.id,
        homeroom_pairs=homeroom_pairs,
        homeroom_rombel_ids=frozenset(
            rombel.id for rombel in homeroom_rombels if rombel.id is not None
        ),
        assigned_subject_ids=assigned_subject_ids,
        subject_names=tuple(sorted(subject.name for subject in teacher.subjects)),
        teacher_pairs_by_year={
            key: frozenset(value) for key, value in pairs_by_year.items()
        },
        global_scheduled_subjects_by_year=_global_scheduled_subjects(db),
    )


def context_years_and_rombels(
    db: Session, scope: ErapoScope
) -> tuple[list[AcademicYear], list[Rombel]]:
    years = (
        db.query(AcademicYear)
        .order_by(AcademicYear.year_name.desc(), AcademicYear.id)
        .all()
    )
    rombels = db.query(Rombel).order_by(Rombel.name, Rombel.id).all()
    if scope.is_admin:
        return years, rombels
    allowed_rombels = [
        rombel
        for rombel in rombels
        if rombel.academic_year_id is not None
        and scope.can_access_rombel(rombel.academic_year_id, rombel.id)
    ]
    allowed_year_ids = {rombel.academic_year_id for rombel in allowed_rombels}
    return [year for year in years if year.id in allowed_year_ids], allowed_rombels


def require_rombel_access(
    scope: ErapoScope, academic_year_id: UUID, rombel_id: UUID
) -> None:
    if not scope.can_access_rombel(academic_year_id, rombel_id):
        raise HTTPException(
            status_code=403,
            detail="Anda tidak memiliki akses ke kelas ini untuk e-Rapor",
        )


def require_subject_access(
    scope: ErapoScope,
    academic_year_id: UUID,
    rombel_id: UUID,
    subject_id: UUID,
) -> None:
    if not scope.can_grade(academic_year_id, rombel_id, subject_id):
        raise HTTPException(
            status_code=403,
            detail=(
                "Anda tidak memiliki akses nilai untuk mata pelajaran ini "
                "di kelas tersebut"
            ),
        )
