import uuid
from datetime import date, datetime, time, timedelta, timezone
from app.modules.appointments.models import Appointment
from app.modules.appointments.repositories import AppointmentRepository
from app.modules.appointments.schemas import (AppointmentCreate, AppointmentRead,
                                              AvailabilityRead, MyAppointmentRead,
                                              DoctorPatientListItem, DoctorPatientDetail,
                                              VisitRead)
from app.modules.doctors.models import Doctor
from app.modules.doctors.repositories import DoctorRepository
from app.modules.doctors.schemas import DAY_NAMES
from app.modules.patients.repositories import PatientRepository
from app.modules.patients.schemas import PatientRead
from app.core.exceptions.errors import ForbiddenError, NotFoundError, ValidationError

DHAKA = timezone(timedelta(hours=6))
MAX_DAYS_AHEAD = 7
NO_SLOT_MESSAGE = "This date has no free slot, please select another day."


def _now() -> datetime:
    return datetime.now(DHAKA)


def _check_date(appointment_date: date) -> None:
    today = _now().date()
    if appointment_date < today:
        raise ValidationError("You cannot book a date in the past.")
    if appointment_date > today + timedelta(days=MAX_DAYS_AHEAD):
        raise ValidationError(f"You can book only up to {MAX_DAYS_AHEAD} days ahead.")


def _make_slots(doctor: Doctor, appointment_date: date) -> list[tuple[time, time]]:
    weekday = appointment_date.weekday()
    sessions = [s for s in doctor.schedules if s.weekday == weekday]
    sessions.sort(key=lambda s: s.start_time)

    step = timedelta(minutes=doctor.slot_minutes)
    slots = []
    for session in sessions:
        current = datetime.combine(appointment_date, session.start_time)
        end = datetime.combine(appointment_date, session.end_time)
        while current + step <= end:
            slots.append((current.time(), (current + step).time()))
            current += step
    return slots


def _doctor_name(doctor: Doctor) -> str:
    return f"Dr. {doctor.user.first_name} {doctor.user.last_name}"


class AppointmentService:
    def __init__(
        self,
        repo: AppointmentRepository,
        doctor_repo: DoctorRepository,
        patient_repo: PatientRepository,
    ) -> None:
        self.repo = repo
        self.doctor_repo = doctor_repo
        self.patient_repo = patient_repo

    async def _get_bookable_doctor(
        self, doctor_id: uuid.UUID, *, for_update: bool = False
    ) -> Doctor:
        if for_update:
            doctor = await self.doctor_repo.get_for_update(doctor_id)
        else:
            doctor = await self.doctor_repo.get_by_id(doctor_id)
        if doctor is None or not doctor.is_active:
            raise NotFoundError("Doctor", str(doctor_id))
        return doctor

    async def _find_slots(
        self, doctor: Doctor, appointment_date: date
    ) -> tuple[list[tuple[time, time]], list[tuple[time, time]]]:
        all_slots = _make_slots(doctor, appointment_date)
        booked_slots = await self.repo.get_booked_slots(doctor.id, appointment_date)
        free_slots = [
            (start, end)
            for start, end in all_slots
            if not any(
                start < booked_end and booked_start < end
                for booked_start, booked_end in booked_slots
            )
        ]

        now = _now()
        if appointment_date == now.date():
            free_slots = [slot for slot in free_slots if slot[0] > now.time()]

        return all_slots, free_slots


    async def get_availability(
        self, doctor_id: uuid.UUID, appointment_date: date
    ) -> AvailabilityRead:
        doctor = await self._get_bookable_doctor(doctor_id)
        _check_date(appointment_date)
        all_slots, free_slots = await self._find_slots(doctor, appointment_date)

        if not all_slots:
            day = DAY_NAMES[appointment_date.weekday()]
            return AvailabilityRead(
                doctor_id=doctor.id,
                appointment_date=appointment_date,
                is_available=False,
                message=f"{_doctor_name(doctor)} does not work on {day}. Please select another day.",
                total_slots=0,
                free_slots=0,
            )

        if not free_slots:
            return AvailabilityRead(
                doctor_id=doctor.id,
                appointment_date=appointment_date,
                is_available=False,
                message=NO_SLOT_MESSAGE,
                total_slots=len(all_slots),
                free_slots=0,
            )

        first_start, first_end = free_slots[0]
        return AvailabilityRead(
            doctor_id=doctor.id,
            appointment_date=appointment_date,
            is_available=True,
            message=f"Your expected time is {first_start:%I:%M %p}.",
            total_slots=len(all_slots),
            free_slots=len(free_slots),
            expected_slot_start=first_start,
            expected_slot_end=first_end,
        )

    async def book_appointment(
        self, patient_id: uuid.UUID, data: AppointmentCreate
    ) -> MyAppointmentRead:
        # Bookings and schedule replacements share this lock until commit.
        doctor = await self._get_bookable_doctor(data.doctor_id, for_update=True)
        _check_date(data.appointment_date)


        for _ in range(3):
            if await self.repo.patient_has_booking(
                patient_id, doctor.id, data.appointment_date
            ):
                raise ValidationError(
                    "You already have an appointment with this doctor on this date."
                )

            all_slots, free_slots = await self._find_slots(doctor, data.appointment_date)
            if not all_slots:
                day = DAY_NAMES[data.appointment_date.weekday()]
                raise ValidationError(
                    f"{_doctor_name(doctor)} does not work on {day}. Please select another day."
                )
            if not free_slots:
                raise ValidationError(NO_SLOT_MESSAGE)

            slot_start, slot_end = free_slots[0]
            appointment = Appointment(
                patient_id=patient_id,
                doctor_id=doctor.id,
                appointment_date=data.appointment_date,
                slot_start=slot_start,
                slot_end=slot_end,
                consultation_fee=doctor.consultation_fee,
            )
            saved = await self.repo.try_add(appointment)
            if saved is not None:
                return MyAppointmentRead.model_validate(saved)

        raise ValidationError("Could not book the appointment. Please try again.")

    async def list_my_appointments(
        self, patient_id: uuid.UUID, page: int, page_size: int
    ) -> list[MyAppointmentRead]:
        appointments = await self.repo.list_for_patient(patient_id, page, page_size)
        return [MyAppointmentRead.model_validate(a) for a in appointments]


    async def search_appointments(
        self,
        appointment_date: date | None,
        doctor_id: uuid.UUID | None,
        fee_paid: bool | None,
        page: int,
        page_size: int,
    ) -> list[AppointmentRead]:
        appointments = await self.repo.search(
            appointment_date, doctor_id, fee_paid, page, page_size
        )
        return [AppointmentRead.model_validate(a) for a in appointments]

    async def mark_fee_paid(
        self, appointment_id: uuid.UUID, collected_by: uuid.UUID
    ) -> AppointmentRead:
        appointment = await self.repo.get_by_id(appointment_id)
        if appointment is None:
            raise NotFoundError("Appointment", str(appointment_id))

        if not appointment.fee_paid:
            appointment.fee_paid = True
            appointment.fee_paid_at = _now()
            appointment.fee_collected_by = collected_by
            await self.repo.save(appointment)

        return AppointmentRead.model_validate(appointment)


    async def _get_doctor_of_user(self, user_id: uuid.UUID) -> Doctor:
        doctor = await self.doctor_repo.get_by_user_id(user_id)
        if doctor is None:
            raise NotFoundError("Doctor", str(user_id))
        return doctor

    async def list_doctor_appointments(
        self, user_id: uuid.UUID, appointment_date: date | None, page: int, page_size: int
    ) -> list[AppointmentRead]:
        doctor = await self._get_doctor_of_user(user_id)
        appointments = await self.repo.list_for_doctor(
            doctor.id, appointment_date, page, page_size
        )
        return [AppointmentRead.model_validate(a) for a in appointments]

    async def list_doctor_patients(
        self, user_id: uuid.UUID, q: str | None, page: int, page_size: int
    ) -> list[DoctorPatientListItem]:
        doctor = await self._get_doctor_of_user(user_id)
        rows = await self.repo.list_patients_of_doctor(doctor.id, q, page, page_size)
        return [
            DoctorPatientListItem(
                patient=PatientRead.model_validate(patient),
                total_visits=total_visits,
                last_visit_date=last_visit_date,
            )
            for patient, total_visits, last_visit_date in rows
        ]

    async def get_doctor_patient(
        self, user_id: uuid.UUID, patient_id: uuid.UUID
    ) -> DoctorPatientDetail:
        doctor = await self._get_doctor_of_user(user_id)

        visits = await self.repo.list_visits(doctor.id, patient_id)
        if not visits:
            raise ForbiddenError("This patient has no appointment with you")

        patient = await self.patient_repo.get_by_id(patient_id)
        if patient is None:
            raise NotFoundError("Patient", str(patient_id))

        return DoctorPatientDetail(
            patient=PatientRead.model_validate(patient),
            visits=[VisitRead.model_validate(v) for v in visits],
        )
