import uuid
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.modules.doctors.models import Doctor, DoctorSchedule
from app.modules.users.models import User


class DoctorRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.db_session = session

    async def add(self, doctor: Doctor) -> Doctor:
        self.db_session.add(doctor)
        return await self.save(doctor)

    async def save(self, doctor: Doctor) -> Doctor:
        await self.db_session.flush()
        await self.db_session.refresh(doctor)
        return doctor

    async def get_by_id(self, doctor_id: uuid.UUID) -> Doctor | None:
        return await self.db_session.get(Doctor, doctor_id)

    async def get_for_update(self, doctor_id: uuid.UUID) -> Doctor | None:
        stmt = select(Doctor).where(Doctor.id == doctor_id).with_for_update(of=Doctor)
        return await self.db_session.scalar(stmt)

    async def get_by_user_id(self, user_id: uuid.UUID) -> Doctor | None:
        stmt = select(Doctor).where(Doctor.user_id == user_id)
        return await self.db_session.scalar(stmt)

    async def replace_schedules(
        self, doctor: Doctor, new_schedules: list[DoctorSchedule]
    ) -> Doctor:
        doctor.schedules.clear()
        await self.db_session.flush()

        doctor.schedules.extend(new_schedules)
        return await self.save(doctor)

    async def search(
        self,
        q: str | None,
        specialization: str | None,
        only_active: bool,
        page: int,
        page_size: int,
    ) -> tuple[list[Doctor], int]:
        base = select(Doctor).join(User, Doctor.user_id == User.id)

        if only_active:
            base = base.where(Doctor.is_active.is_(True), User.is_active.is_(True))

        if q:
            pattern = f"%{q}%"
            base = base.where(
                or_(
                    func.concat(User.first_name, " ", User.last_name).ilike(pattern),
                    Doctor.specialization.ilike(pattern),
                )
            )
        if specialization:
            base = base.where(Doctor.specialization.ilike(f"%{specialization}%"))

        total = await self.db_session.scalar(
            select(func.count()).select_from(base.subquery())
        )
        stmt = (
            base.order_by(User.first_name, User.last_name, Doctor.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = (await self.db_session.scalars(stmt)).all()
        return list(items), total or 0

    async def list_specializations(self) -> list[str]:
        stmt = (
            select(Doctor.specialization)
            .where(Doctor.is_active.is_(True))
            .distinct()
            .order_by(Doctor.specialization)
        )
        return list((await self.db_session.scalars(stmt)).all())
