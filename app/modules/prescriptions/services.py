import uuid
from datetime import date, datetime
from app.modules.prescriptions.models import (Prescription, PrescriptionItem,
                                              PrescriptionStatus, DispenseStatus,
                                              PrescriptionTest)
from app.modules.prescriptions.schemas import (PrescriptionCreate, PrescriptionItemMatch,
                                               PrescriptionItemRead,PrescriptionRead,
                                               MyPrescriptionRead, DoctorPrescriptionCreate,
                                               PrescriptionPharmacyRead)
from app.modules.prescriptions.repositories import PrescriptionRepository
from app.modules.patients.repositories import PatientRepository
from app.modules.medicines.repositories import MedicineRepository
from app.core.exceptions.errors import ForbiddenError, NotFoundError
from app.modules.appointments.models import AppointmentStatus
from app.modules.appointments.repositories import AppointmentRepository
from app.modules.appointments.services import DHAKA
from app.modules.doctors.repositories import DoctorRepository
from app.modules.diagnostic_test_catalogue.repositories import TestCatalogueRepository
from app.modules.diagnostic_orders.services import DiagnosticOrderService
from app.modules.diagnostic_orders.schemas import OrderCreate, OrderItemCreate, OrderRead


def _derive_item_status(delivered: int, prescribed: int) -> DispenseStatus:
    if delivered == 0:
        return DispenseStatus.PENDING
    if delivered < prescribed:
        return DispenseStatus.PARTIALLY_DISPENSED
    return DispenseStatus.DISPENSED


class PrescriptionService:
    def __init__(
        self,
        repo: PrescriptionRepository,
        patient_repo: PatientRepository,
        medicine_repo: MedicineRepository,
        doctor_repo: DoctorRepository,
        appointment_repo: AppointmentRepository,
        test_repo: TestCatalogueRepository,
        order_service: DiagnosticOrderService
    ) -> None:
        self.repo = repo
        self.patient_repo = patient_repo
        self.medicine_repo = medicine_repo
        self.doctor_repo = doctor_repo
        self.appointment_repo = appointment_repo
        self.test_repo = test_repo
        self.order_service = order_service

    async def _recompute_status(self, prescription: Prescription) -> None:
        if prescription.status == PrescriptionStatus.CANCELLED:
            return
        items = prescription.items
        if items and all(item.dispense_status == DispenseStatus.DISPENSED for item in items):
            prescription.status = PrescriptionStatus.DISPENSED
        elif any(item.dispense_status in (DispenseStatus.PARTIALLY_DISPENSED, DispenseStatus.DISPENSED) for item in items):
            prescription.status = PrescriptionStatus.PARTIALLY_DISPENSED
        else:
            prescription.status = PrescriptionStatus.PENDING

    async def create_prescription(self, data: PrescriptionCreate, recorded_by: uuid.UUID) -> PrescriptionRead:
        if await self.patient_repo.get_by_id(data.patient_id) is None:
            raise NotFoundError("Patient", str(data.patient_id))

        prescription = Prescription(
            patient_id=data.patient_id,
            prescriber_name=data.prescriber_name,
            recorded_by=recorded_by,
            prescription_date=data.prescription_date,
            notes=data.notes,
            items=[
                PrescriptionItem(
                    medicine_name=item.medicine_name,
                    strength=item.strength,
                    instructions=item.instructions,
                    quantity_prescribed=item.quantity_prescribed,
                )
                for item in data.items
            ],
        )

        return PrescriptionRead.model_validate(await self.repo.add(prescription))

    async def create_doctor_prescription(
            self,
            doctor_user_id: uuid.UUID,
            appointment_id: uuid.UUID,
            data: DoctorPrescriptionCreate,
    ) -> PrescriptionRead:
        doctor = await self.doctor_repo.get_by_user_id(doctor_user_id)
        if doctor is None:
            raise NotFoundError("Doctor", str(doctor_user_id))

        appointment = await self.appointment_repo.get_by_id(appointment_id)
        if appointment is None:
            raise NotFoundError("Appointment", str(appointment_id))
        if appointment.doctor_id != doctor.id:
            raise ForbiddenError("This appointment belongs to another doctor")
        if (appointment.status == AppointmentStatus.COMPLETED
                or await self.repo.get_by_appointment_id(appointment_id) is not None):
            raise ForbiddenError("A prescription was already submitted for this appointment")

        if data.test_codes:
            tests = await self.test_repo.get_by_codes(data.test_codes)
            found = {test.test_code: test for test in tests}
            for code in data.test_codes:
                if code not in found:
                    raise NotFoundError("Test", code)
                if not found[code].is_active:
                    raise ForbiddenError(f"Test {code} is not active")

        prescription = Prescription(
            patient_id=appointment.patient_id,
            prescriber_name=f"Dr. {doctor.user.first_name} {doctor.user.last_name}",
            recorded_by=doctor_user_id,
            prescription_date=datetime.now(DHAKA).date(),
            notes=data.notes,
            diagnosis=data.diagnosis,
            doctor_id=doctor.id,
            appointment_id=appointment.id,
            items=[
                PrescriptionItem(
                    medicine_name=item.medicine_name,
                    strength=item.strength,
                    instructions=item.instructions,
                    quantity_prescribed=item.quantity_prescribed,
                )
                for item in data.items
            ],
            tests=[PrescriptionTest(test_code=code) for code in data.test_codes],
        )
        saved = await self.repo.add(prescription)

        appointment.status = AppointmentStatus.COMPLETED
        await self.appointment_repo.save(appointment)

        return PrescriptionRead.model_validate(saved)

    async def create_order_from_prescription(self, prescription_id: uuid.UUID, created_by: uuid.UUID) -> OrderRead:
        prescription = await self.repo.get_for_update(prescription_id)
        if prescription is None:
            raise NotFoundError("Prescription", str(prescription_id))
        if prescription.status == PrescriptionStatus.CANCELLED:
            raise ForbiddenError("This prescription is cancelled")
        if not prescription.tests:
            raise ForbiddenError("This prescription has no tests")
        if prescription.diagnostic_order_id is not None:
            raise ForbiddenError("An order was already created for this prescription")

        order_data = OrderCreate(
            patient_id=prescription.patient_id,
            items=[OrderItemCreate(test_code=t.test_code) for t in prescription.tests],
        )
        order = await self.order_service.create_order(order_data, created_by)

        prescription.diagnostic_order_id = order.id
        await self.repo.save(prescription)

        return order

    async def get_prescription_by_id(self, prescription_id: uuid.UUID) -> PrescriptionRead:
        prescription = await self.repo.get_by_id(prescription_id)
        if prescription is None:
            raise NotFoundError("Prescription", str(prescription_id))

        return PrescriptionRead.model_validate(prescription)

    async def search_prescriptions(self, q: str | None, patient_id: uuid.UUID | None, status: PrescriptionStatus | None, date_from: date | None, date_to: date | None, page: int, page_size: int, has_pending_tests: bool | None = None) -> tuple[list[PrescriptionRead], int]:
        prescriptions, total = await self.repo.search(q, patient_id, status, date_from, date_to, page, page_size, has_pending_tests)
        return [PrescriptionRead.model_validate(p) for p in prescriptions], total

    async def search_prescriptions_for_pharmacy(
            self, q: str | None,
            status: PrescriptionStatus | None,
            page: int, page_size: int
    ) -> list[PrescriptionPharmacyRead]:
        prescriptions, _total = await self.repo.search(q, None, status, None, None, page, page_size)
        return [PrescriptionPharmacyRead.model_validate(p) for p in prescriptions]

    async def list_my_prescriptions(self, patient_id: uuid.UUID, page: int, page_size: int) -> list[MyPrescriptionRead]:
        prescriptions, _total = await self.repo.search(None, patient_id, None, None, None, page, page_size)
        return [MyPrescriptionRead.model_validate(p) for p in prescriptions]

    async def get_my_prescription_by_id(self, prescription_id: uuid.UUID, patient_id: uuid.UUID) -> MyPrescriptionRead:
        prescription = await self.repo.get_for_patient(prescription_id, patient_id)
        if prescription is None:
            raise NotFoundError("Prescription", str(prescription_id))

        return MyPrescriptionRead.model_validate(prescription)

    async def match_item(self, item_id: uuid.UUID, data: PrescriptionItemMatch) -> PrescriptionItemRead:
        item = await self.repo.get_item_by_id(item_id)
        if item is None:
            raise NotFoundError("PrescriptionItem", str(item_id))
        if item.quantity_delivered > 0:
            raise ForbiddenError("Cannot change the medicine of an item that has already been dispensed")
        medicine = await self.medicine_repo.get_by_id(data.medicine_id)
        if medicine is None:
            raise NotFoundError("Medicine", str(data.medicine_id))
        if not medicine.is_active:
            raise ForbiddenError("Medicine is not active")

        item.medicine_id = data.medicine_id

        return PrescriptionItemRead.model_validate(await self.repo.save_item(item))

    async def mark_item_not_available(self, item_id: uuid.UUID) -> PrescriptionItemRead:
        item = await self.repo.get_item_by_id(item_id)
        if item is None:
            raise NotFoundError("PrescriptionItem", str(item_id))
        if item.quantity_delivered > 0:
            raise ForbiddenError("Cannot mark an item not available after part of it was dispensed")

        item.dispense_status = DispenseStatus.NOT_AVAILABLE

        return PrescriptionItemRead.model_validate(await self.repo.save_item(item))

    async def record_item_delivery(self, item_id: uuid.UUID, quantity: int) -> PrescriptionItemRead:
        item = await self.repo.get_item_by_id(item_id)
        if item is None:
            raise NotFoundError("PrescriptionItem", str(item_id))
        if quantity <= 0:
            raise ForbiddenError("Delivered quantity must be more than zero")
        if item.dispense_status == DispenseStatus.NOT_AVAILABLE:
            raise ForbiddenError("This item was marked not available")
        if item.quantity_delivered + quantity > item.quantity_prescribed:
            raise ForbiddenError("Delivered quantity exceeds the prescribed quantity")

        item.quantity_delivered += quantity
        item.dispense_status = _derive_item_status(item.quantity_delivered, item.quantity_prescribed)

        prescription = await self.repo.get_by_id(item.prescription_id)
        if prescription is not None:
            await self._recompute_status(prescription)

        return PrescriptionItemRead.model_validate(await self.repo.save_item(item))

    async def cancel_prescription(self, prescription_id: uuid.UUID) -> PrescriptionRead:
        prescription = await self.repo.get_for_update(prescription_id)
        if prescription is None:
            raise NotFoundError("Prescription", str(prescription_id))
        if prescription.status == PrescriptionStatus.DISPENSED:
            raise ForbiddenError("A fully dispensed prescription cannot be cancelled")

        prescription.status = PrescriptionStatus.CANCELLED

        return PrescriptionRead.model_validate(await self.repo.save(prescription))