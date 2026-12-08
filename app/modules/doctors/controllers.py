import uuid
from fastapi import APIRouter, status
from app.modules.doctors.dependencies import DoctorServiceDep
from app.modules.doctors.schemas import (
    DoctorCreate, DoctorUpdate, DoctorRead, DoctorPublicRead, ScheduleReplace,
)
from app.modules.users.dependencies import AdminDep, DoctorDep

doctor_public_router = APIRouter(prefix="/doctors", tags=["doctors"])
doctor_admin_router = APIRouter(prefix="/admin/doctors", tags=["admin doctors"])
doctor_portal_router = APIRouter(prefix="/doctor", tags=["doctor portal"])


@doctor_public_router.get("", response_model=list[DoctorPublicRead], status_code=status.HTTP_200_OK)
async def list_doctors(
    service: DoctorServiceDep,
    q: str | None = None,
    specialization: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> list[DoctorPublicRead]:
    return await service.search_public_doctors(q, specialization, page, page_size)


@doctor_public_router.get("/specializations", response_model=list[str], status_code=status.HTTP_200_OK)
async def list_specializations(service: DoctorServiceDep) -> list[str]:
    return await service.list_specializations()

@doctor_public_router.get("/{doctor_id}", response_model=DoctorPublicRead, status_code=status.HTTP_200_OK)
async def get_doctor(doctor_id: uuid.UUID, service: DoctorServiceDep) -> DoctorPublicRead:
    return await service.get_public_doctor(doctor_id)



@doctor_admin_router.post("", response_model=DoctorRead, status_code=status.HTTP_201_CREATED)
async def create_doctor(data: DoctorCreate, service: DoctorServiceDep, admin: AdminDep) -> DoctorRead:
    return await service.create_doctor(data)

@doctor_admin_router.get("", response_model=list[DoctorRead], status_code=status.HTTP_200_OK)
async def admin_list_doctors(
    service: DoctorServiceDep,
    admin: AdminDep,
    q: str | None = None,
    specialization: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> list[DoctorRead]:
    doctors, _total = await service.search_doctors(q, specialization, page, page_size)
    return doctors

@doctor_admin_router.get("/{doctor_id}", response_model=DoctorRead, status_code=status.HTTP_200_OK)
async def admin_get_doctor(doctor_id: uuid.UUID, service: DoctorServiceDep, admin: AdminDep) -> DoctorRead:
    return await service.get_doctor_by_id(doctor_id)

@doctor_admin_router.patch("/{doctor_id}", response_model=DoctorRead, status_code=status.HTTP_200_OK)
async def update_doctor(doctor_id: uuid.UUID, data: DoctorUpdate, service: DoctorServiceDep, admin: AdminDep) -> DoctorRead:
    return await service.update_doctor(doctor_id, data)

@doctor_admin_router.put("/{doctor_id}/schedule", response_model=DoctorRead, status_code=status.HTTP_200_OK)
async def replace_doctor_schedule(doctor_id: uuid.UUID, data: ScheduleReplace, service: DoctorServiceDep, admin: AdminDep) -> DoctorRead:
    return await service.replace_schedule(doctor_id, data)



@doctor_portal_router.get("/me", response_model=DoctorRead, status_code=status.HTTP_200_OK)
async def my_doctor_profile(service: DoctorServiceDep, doctor_user: DoctorDep) -> DoctorRead:
    return await service.get_my_profile(doctor_user.id)