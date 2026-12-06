import uuid
from datetime import date
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from app.modules.prescriptions.models import Prescription, PrescriptionItem, PrescriptionStatus
from app.modules.patients.models import Patient

class PrescriptionRepository:
    def __init__(self, session: AsyncSession):
        self.db_session = session

    async def add(self, prescription: Prescription) -> Prescription:
        self.db_session.add(prescription)
        return await self.save(prescription)

    async def save(self, prescription: Prescription) -> Prescription:
        await self.db_session.flush()
        await self.db_session.refresh(prescription)
        return prescription

    async def get_by_id(self, prescription_id: uuid.UUID) -> Prescription | None:
        return await self.db_session.get(Prescription, prescription_id)

    async def get_by_appointment_id(self, appointment_id: uuid.UUID) -> Prescription | None:
        stmt = select(Prescription).where(Prescription.appointment_id == appointment_id)
        return await self.db_session.scalar(stmt)

    async def get_for_update(self, prescription_id: uuid.UUID) -> Prescription | None:
        stmt = (
            select(Prescription).where(Prescription.id == prescription_id)
            .with_for_update(of=Prescription)
        )
        return await self.db_session.scalar(stmt)

    async def get_for_patient(self, prescription_id: uuid.UUID, patient_id: uuid.UUID) -> Prescription | None:
        stmt = select(Prescription).where(Prescription.id == prescription_id, Prescription.patient_id == patient_id)
        return await self.db_session.scalar(stmt)

    async def get_item_by_id(self, item_id: uuid.UUID) -> PrescriptionItem | None:
        return await self.db_session.get(PrescriptionItem, item_id)

    async def save_item(self, item: PrescriptionItem) -> PrescriptionItem:
        await self.db_session.flush()
        await self.db_session.refresh(item)
        return item

    async def search(
            self,
            q: str | None,
            patient_id: uuid.UUID | None,
            status: PrescriptionStatus | None,
            date_from: date | None,
            date_to: date | None,
            page: int,
            page_size: int,
            has_pending_tests: bool | None = None
    ) -> tuple[list[Prescription], int]:
        base = select(Prescription).join(Patient, Patient.id == Prescription.patient_id)
        if q:
            pattern = f"%{q}%"
            base = base.where(
                or_(
                    Prescription.prescriber_name.ilike(pattern),
                    Patient.phone_number.ilike(pattern),
                    Patient.patient_no.ilike(pattern),
                    func.concat(Patient.patient_first_name, " ", Patient.patient_last_name).ilike(pattern),
                )
            )
        if patient_id is not None:
            base = base.where(Prescription.patient_id == patient_id)
        if status is not None:
            base = base.where(Prescription.status == status)
        if date_from is not None:
            base = base.where(Prescription.prescription_date >= date_from)
        if date_to is not None:
            base = base.where(Prescription.prescription_date <= date_to)
        if has_pending_tests:
            base = base.where(
                Prescription.tests.any(),
                Prescription.diagnostic_order_id.is_(None),
                Prescription.status != PrescriptionStatus.CANCELLED,
            )

        total = await self.db_session.scalar(
            select(func.count()).select_from(base.subquery())
        )

        stmt = (
            base.order_by(
                Prescription.prescription_date.desc(),
                Prescription.created_at.desc(),
                Prescription.id
            ).offset((page - 1) * page_size).limit(page_size)
        )
        items = (await self.db_session.scalars(stmt)).all()
        return list(items), total or 0