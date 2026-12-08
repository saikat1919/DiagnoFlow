import uuid
from app.modules.doctors.models import Doctor, DoctorSchedule
from app.modules.doctors.repositories import DoctorRepository
from app.modules.doctors.schemas import (DoctorCreate, DoctorUpdate,
                                         DoctorRead, DoctorPublicRead,
                                         ScheduleCreate, ScheduleReplace,)
from app.modules.users.models import User, Role
from app.modules.users.repositories import UserRepository
from app.core.security import hash_password
from app.core.exceptions.errors import ConflictError, NotFoundError


def _make_schedule_rows(sessions: list[ScheduleCreate]) -> list[DoctorSchedule]:
    return [
        DoctorSchedule(
            weekday=s.weekday,
            start_time=s.start_time,
            end_time=s.end_time,
        )
        for s in sessions
    ]


class DoctorService:
    def __init__(self, repo: DoctorRepository, user_repo: UserRepository) -> None:
        self.repo = repo
        self.user_repo = user_repo

    async def create_doctor(self, data: DoctorCreate) -> DoctorRead:
        email = data.email.lower()
        if await self.user_repo.get_by_email(email) is not None:
            raise ConflictError("User", email)
        if await self.user_repo.get_by_mobile_number(data.mobile_number) is not None:
            raise ConflictError("User", data.mobile_number)

        user = User(
            first_name=data.first_name,
            last_name=data.last_name,
            mobile_number=data.mobile_number,
            email=email,
            password=hash_password(data.password),
            role=Role.DOCTOR,
        )
        await self.user_repo.add(user)

        doctor = Doctor(
            user=user,
            specialization=data.specialization,
            qualifications=data.qualifications,
            bio=data.bio,
            consultation_fee=data.consultation_fee,
            schedules=_make_schedule_rows(data.schedules),
        )
        return DoctorRead.model_validate(await self.repo.add(doctor))

    async def get_doctor_by_id(self, doctor_id: uuid.UUID) -> DoctorRead:
        doctor = await self.repo.get_by_id(doctor_id)
        if doctor is None:
            raise NotFoundError("Doctor", str(doctor_id))
        return DoctorRead.model_validate(doctor)

    async def search_doctors(
        self, q: str | None, specialization: str | None, page: int, page_size: int
    ) -> tuple[list[DoctorRead], int]:
        doctors, total = await self.repo.search(q, specialization, False, page, page_size)
        return [DoctorRead.model_validate(d) for d in doctors], total

    async def update_doctor(self, doctor_id: uuid.UUID, data: DoctorUpdate) -> DoctorRead:
        doctor = await self.repo.get_by_id(doctor_id)
        if doctor is None:
            raise NotFoundError("Doctor", str(doctor_id))

        updated_data = data.model_dump(exclude_unset=True)
        new_data = {
            key: value for key, value in updated_data.items() if value is not None
        }

        for key, value in new_data.items():
            setattr(doctor, key, value)

        if "is_active" in new_data:
            doctor.user.is_active = new_data["is_active"]

        return DoctorRead.model_validate(await self.repo.save(doctor))

    async def replace_schedule(self, doctor_id: uuid.UUID, data: ScheduleReplace) -> DoctorRead:
        doctor = await self.repo.get_for_update(doctor_id)
        if doctor is None:
            raise NotFoundError("Doctor", str(doctor_id))

        new_rows = _make_schedule_rows(data.schedules)
        return DoctorRead.model_validate(
            await self.repo.replace_schedules(doctor, new_rows)
        )


    async def search_public_doctors(
        self, q: str | None, specialization: str | None, page: int, page_size: int
    ) -> list[DoctorPublicRead]:
        doctors, _total = await self.repo.search(q, specialization, True, page, page_size)
        return [DoctorPublicRead.model_validate(d) for d in doctors]

    async def get_public_doctor(self, doctor_id: uuid.UUID) -> DoctorPublicRead:
        doctor = await self.repo.get_by_id(doctor_id)
        if doctor is None or not doctor.is_active:
            raise NotFoundError("Doctor", str(doctor_id))
        return DoctorPublicRead.model_validate(doctor)

    async def list_specializations(self) -> list[str]:
        return await self.repo.list_specializations()


    async def get_my_profile(self, user_id: uuid.UUID) -> DoctorRead:
        doctor = await self.repo.get_by_user_id(user_id)
        if doctor is None:
            raise NotFoundError("Doctor", str(user_id))
        return DoctorRead.model_validate(doctor)
