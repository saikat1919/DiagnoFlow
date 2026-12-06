import uuid
from datetime import date
from fastapi import APIRouter, status
from app.modules.appointments.dependencies import AppointmentServiceDep
from app.modules.appointments.schemas import (AppointmentCreate, AppointmentRead,
                                              AvailabilityRead, MyAppointmentRead,
                                              DoctorPatientListItem, DoctorPatientDetail)
from app.modules.users.dependencies import (
    AdminOrReceptionistDep, DoctorDep, PatientDep,
)

appointment_router = APIRouter(prefix="/appointments", tags=["appointments"])
doctor_appointment_router = APIRouter(prefix="/doctor", tags=["doctor portal"])


@appointment_router.get("/availability", response_model=AvailabilityRead, status_code=status.HTTP_200_OK)
async def check_availability(
    doctor_id: uuid.UUID,
    appointment_date: date,
    service: AppointmentServiceDep,
) -> AvailabilityRead:
    return await service.get_availability(doctor_id, appointment_date)



@appointment_router.post("", response_model=MyAppointmentRead, status_code=status.HTTP_201_CREATED)
async def book_appointment(
    data: AppointmentCreate,
    service: AppointmentServiceDep,
    patient_user: PatientDep,
) -> MyAppointmentRead:
    return await service.book_appointment(patient_user.patient_id, data)

@appointment_router.get("/me", response_model=list[MyAppointmentRead], status_code=status.HTTP_200_OK)
async def my_appointments(
    service: AppointmentServiceDep,
    patient_user: PatientDep,
    page: int = 1,
    page_size: int = 20,
) -> list[MyAppointmentRead]:
    return await service.list_my_appointments(patient_user.patient_id, page, page_size)



@appointment_router.get("", response_model=list[AppointmentRead], status_code=status.HTTP_200_OK)
async def list_appointments(
    service: AppointmentServiceDep,
    staff: AdminOrReceptionistDep,
    appointment_date: date | None = None,
    doctor_id: uuid.UUID | None = None,
    fee_paid: bool | None = None,
    page: int = 1,
    page_size: int = 20,
) -> list[AppointmentRead]:
    return await service.search_appointments(
        appointment_date, doctor_id, fee_paid, page, page_size
    )

@appointment_router.patch("/{appointment_id}/fee-paid", response_model=AppointmentRead, status_code=status.HTTP_200_OK)
async def mark_fee_paid(
    appointment_id: uuid.UUID,
    service: AppointmentServiceDep,
    staff: AdminOrReceptionistDep,
) -> AppointmentRead:
    return await service.mark_fee_paid(appointment_id, collected_by=staff.id)


@doctor_appointment_router.get("/appointments", response_model=list[AppointmentRead], status_code=status.HTTP_200_OK)
async def doctor_appointments(
    service: AppointmentServiceDep,
    doctor_user: DoctorDep,
    appointment_date: date | None = None,
    page: int = 1,
    page_size: int = 50,
) -> list[AppointmentRead]:
    return await service.list_doctor_appointments(
        doctor_user.id, appointment_date, page, page_size
    )

@doctor_appointment_router.get("/patients", response_model=list[DoctorPatientListItem], status_code=status.HTTP_200_OK)
async def doctor_patients(
    service: AppointmentServiceDep,
    doctor_user: DoctorDep,
    q: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> list[DoctorPatientListItem]:
    return await service.list_doctor_patients(doctor_user.id, q, page, page_size)

@doctor_appointment_router.get("/patients/{patient_id}", response_model=DoctorPatientDetail, status_code=status.HTTP_200_OK)
async def doctor_patient_detail(
    patient_id: uuid.UUID,
    service: AppointmentServiceDep,
    doctor_user: DoctorDep,
) -> DoctorPatientDetail:
    return await service.get_doctor_patient(doctor_user.id, patient_id)