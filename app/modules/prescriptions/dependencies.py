from typing import Annotated
from fastapi import Depends
from app.db.session import SessionDep
from app.modules.prescriptions.repositories import PrescriptionRepository
from app.modules.prescriptions.services import PrescriptionService
from app.modules.patients.dependencies import PatientRepositoryDep
from app.modules.patients.repositories import PatientRepository
from app.modules.medicines.dependencies import MedicineRepositoryDep
from app.modules.medicines.repositories import MedicineRepository
from app.modules.doctors.dependencies import DoctorRepositoryDep
from app.modules.appointments.dependencies import AppointmentRepositoryDep
from app.modules.diagnostic_test_catalogue.dependencies import TestCatalogueRepositoryDep
from app.modules.diagnostic_orders.dependencies import DiagnosticOrderServiceDep

def get_prescription_repository(session: SessionDep) -> PrescriptionRepository:
    return PrescriptionRepository(session)

PrescriptionRepositoryDep = Annotated[PrescriptionRepository, Depends(get_prescription_repository)]

def get_prescription_service(
    repo: PrescriptionRepositoryDep,
    patient_repo: PatientRepositoryDep,
    medicine_repo: MedicineRepositoryDep,
    doctor_repo: DoctorRepositoryDep,
    appointment_repo: AppointmentRepositoryDep,
    test_repo: TestCatalogueRepositoryDep,
    order_service: DiagnosticOrderServiceDep,
) -> PrescriptionService:
    return PrescriptionService(
        repo, patient_repo, medicine_repo,
        doctor_repo, appointment_repo, test_repo, order_service,
    )

PrescriptionServiceDep = Annotated[PrescriptionService, Depends(get_prescription_service)]