from typing import Annotated
from fastapi import Depends
from app.db.session import SessionDep
from app.modules.appointments.repositories import AppointmentRepository
from app.modules.appointments.services import AppointmentService
from app.modules.doctors.dependencies import DoctorRepositoryDep
from app.modules.patients.dependencies import PatientRepositoryDep


def get_appointment_repository(session: SessionDep) -> AppointmentRepository:
    return AppointmentRepository(session)

AppointmentRepositoryDep = Annotated[AppointmentRepository, Depends(get_appointment_repository)]


def get_appointment_service(
    repo: AppointmentRepositoryDep,
    doctor_repo: DoctorRepositoryDep,
    patient_repo: PatientRepositoryDep,
) -> AppointmentService:
    return AppointmentService(repo, doctor_repo, patient_repo)

AppointmentServiceDep = Annotated[AppointmentService, Depends(get_appointment_service)]