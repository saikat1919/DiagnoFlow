from typing import Annotated
from fastapi import Depends
from app.db.session import SessionDep
from app.modules.doctors.repositories import DoctorRepository
from app.modules.doctors.services import DoctorService
from app.modules.users.repositories import UserRepository


def get_doctor_repository(session: SessionDep) -> DoctorRepository:
    return DoctorRepository(session)

DoctorRepositoryDep = Annotated[DoctorRepository, Depends(get_doctor_repository)]


def get_doctor_service(session: SessionDep,repo: DoctorRepositoryDep) -> DoctorService:
    return DoctorService(repo, UserRepository(session))

DoctorServiceDep = Annotated[DoctorService, Depends(get_doctor_service)]