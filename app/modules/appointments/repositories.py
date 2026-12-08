import uuid
from datetime import date, time
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.modules.appointments.models import Appointment
from app.modules.patients.models import Patient
from sqlalchemy.exc import IntegrityError


class AppointmentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.db_session = session

    async def add(self, appointment: Appointment) -> Appointment:
        self.db_session.add(appointment)
        return await self.save(appointment)

    async def save(self, appointment: Appointment) -> Appointment:
        await self.db_session.flush()
        await self.db_session.refresh(appointment)
        return appointment

    async def try_add(self, appointment: Appointment) -> Appointment | None:
        try:
            async with self.db_session.begin_nested():
                self.db_session.add(appointment)
        except IntegrityError:
            return None
        return await self.save(appointment)

    async def get_by_id(self, appointment_id: uuid.UUID) -> Appointment | None:
        return await self.db_session.get(Appointment, appointment_id)


    async def get_booked_slots(
        self, doctor_id: uuid.UUID, appointment_date: date
    ) -> list[tuple[time, time]]:
        stmt = select(Appointment.slot_start, Appointment.slot_end).where(
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date == appointment_date,
        )
        rows = await self.db_session.execute(stmt)
        return [(start, end) for start, end in rows]

    async def patient_has_booking(
        self, patient_id: uuid.UUID, doctor_id: uuid.UUID, appointment_date: date
    ) -> bool:
        stmt = select(Appointment.id).where(
            Appointment.patient_id == patient_id,
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date == appointment_date,
        )
        return await self.db_session.scalar(stmt) is not None


    async def list_for_patient(
        self, patient_id: uuid.UUID, page: int, page_size: int
    ) -> list[Appointment]:
        stmt = (
            select(Appointment)
            .where(Appointment.patient_id == patient_id)
            .order_by(Appointment.appointment_date.desc(), Appointment.slot_start.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list((await self.db_session.scalars(stmt)).all())


    async def search(
        self,
        appointment_date: date | None,
        doctor_id: uuid.UUID | None,
        fee_paid: bool | None,
        page: int,
        page_size: int,
    ) -> list[Appointment]:
        stmt = select(Appointment)
        if appointment_date is not None:
            stmt = stmt.where(Appointment.appointment_date == appointment_date)
        if doctor_id is not None:
            stmt = stmt.where(Appointment.doctor_id == doctor_id)
        if fee_paid is not None:
            stmt = stmt.where(Appointment.fee_paid.is_(fee_paid))
        stmt = (
            stmt.order_by(Appointment.appointment_date, Appointment.slot_start)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list((await self.db_session.scalars(stmt)).all())


    async def list_for_doctor(
        self,
        doctor_id: uuid.UUID,
        appointment_date: date | None,
        page: int,
        page_size: int,
    ) -> list[Appointment]:
        stmt = select(Appointment).where(Appointment.doctor_id == doctor_id)
        if appointment_date is not None:
            stmt = stmt.where(Appointment.appointment_date == appointment_date)
        stmt = (
            stmt.order_by(Appointment.appointment_date, Appointment.slot_start)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list((await self.db_session.scalars(stmt)).all())

    async def list_patients_of_doctor(
        self, doctor_id: uuid.UUID, q: str | None, page: int, page_size: int
    ) -> list[tuple[Patient, int, date]]:
        stmt = (
            select(
                Patient,
                func.count(Appointment.id),
                func.max(Appointment.appointment_date),
            )
            .join(Appointment, Appointment.patient_id == Patient.id)
            .where(Appointment.doctor_id == doctor_id)
        )
        if q:
            pattern = f"%{q}%"
            stmt = stmt.where(
                or_(
                    func.concat(Patient.patient_first_name, " ", Patient.patient_last_name).ilike(pattern),
                    Patient.phone_number.ilike(pattern),
                    Patient.patient_no.ilike(pattern),
                )
            )
        stmt = (
            stmt.group_by(Patient.id)
            .order_by(func.max(Appointment.appointment_date).desc(), Patient.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self.db_session.execute(stmt)).all()
        return [(row[0], row[1], row[2]) for row in rows]

    async def list_visits(
        self, doctor_id: uuid.UUID, patient_id: uuid.UUID
    ) -> list[Appointment]:
        stmt = (
            select(Appointment)
            .where(
                Appointment.doctor_id == doctor_id,
                Appointment.patient_id == patient_id,
            )
            .order_by(Appointment.appointment_date.desc(), Appointment.slot_start.desc())
        )
        return list((await self.db_session.scalars(stmt)).all())
