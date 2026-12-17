from fastapi import APIRouter

from app.api.attendance import router as attendance_router
from app.api.auth import router as auth_router
from app.api.cards import router as cards_router
from app.api.erapor import router as erapor_router
from app.api.erapor_assessment import router as erapor_assessment_router
from app.api.extracurriculars import router as extracurriculars_router
from app.api.faces import router as faces_router
from app.api.reports import router as reports_router
from app.api.school import router as school_router
from app.api.school_profile import router as school_profile_router
from app.api.schedules import router as schedules_router
from app.api.students import router as students_router
from app.api.teacher_attendance import router as teacher_attendance_router
from app.api.users_teachers import router as users_teachers_router
from app.api.version import router as version_router

router = APIRouter()

for feature_router in (
    version_router,
    auth_router,
    users_teachers_router,
    school_router,
    school_profile_router,
    schedules_router,
    faces_router,
    students_router,
    attendance_router,
    teacher_attendance_router,
    cards_router,
    reports_router,
    erapor_router,
    erapor_assessment_router,
    extracurriculars_router,
):
    router.include_router(feature_router)
