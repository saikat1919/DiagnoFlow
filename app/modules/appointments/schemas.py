import uuid
from datetime import date, time, datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict
from app.modules.appointments.models import AppointmentStatus
from app.modules.doctors.schemas import DoctorName
from app.modules.patients.schemas import PatientRead


class AppointmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doctor_id: uuid.UUID
    appointment_date: date


class AvailabilityRead(BaseModel):
    doctor_id: uuid.UUID
    appointment_date: date
    is_available: bool
    message: str
    total_slots: int
    free_slots: int
    expected_slot_start: Optional[time] = None
    expected_slot_end: Optional[time] = None



class DoctorBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user: DoctorName
    specialization: str


class MyAppointmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    doctor: DoctorBrief
    appointment_date: date
    slot_start: time
    slot_end: time
    status: AppointmentStatus
    consultation_fee: Decimal
    fee_paid: bool


class AppointmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient: PatientRead
    doctor: DoctorBrief
    appointment_date: date
    slot_start: time
    slot_end: time
    status: AppointmentStatus
    consultation_fee: Decimal
    fee_paid: bool
    fee_paid_at: Optional[datetime]



class DoctorPatientListItem(BaseModel):
    patient: PatientRead
    total_visits: int
    last_visit_date: date


class VisitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    appointment_date: date
    slot_start: time
    slot_end: time
    status: AppointmentStatus


class DoctorPatientDetail(BaseModel):
    patient: PatientRead
    visits: list[VisitRead]