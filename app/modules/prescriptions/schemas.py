import uuid
from datetime import date
from typing import Annotated, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from app.modules.prescriptions.models import DispenseStatus, PrescriptionStatus
from app.modules.medicines.schemas import MedicineSummary
from app.modules.patients.schemas import PatientSummary
from app.modules.diagnostic_test_catalogue.schemas import TestSummary

class PrescriptionItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    medicine_name: Annotated[str, Field(min_length=1, max_length=255)]
    strength: Optional[str] = Field(default=None, max_length=50)
    instructions: Optional[str] = Field(default=None, max_length=1000)
    quantity_prescribed: Annotated[int, Field(gt=0)]

class PrescriptionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    patient_id: uuid.UUID
    prescriber_name: Annotated[str, Field(min_length=1, max_length=255)]
    prescription_date: date
    notes: Optional[str] = Field(default=None, max_length=1000)
    items: Annotated[list[PrescriptionItemCreate], Field(min_length=1)]

    @field_validator("prescription_date")
    @classmethod
    def validate_prescription_date(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("Prescription date can't be in the future")
        return v

class DoctorPrescriptionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    diagnosis: Optional[str] = Field(default=None, max_length=2000)
    notes: Optional[str] = Field(default=None, max_length=1000)
    items: list[PrescriptionItemCreate] = []
    test_codes: list[str] = []

    @field_validator("test_codes")
    @classmethod
    def clean_test_codes(cls, codes: list[str]) -> list[str]:
        codes = [code.strip().upper() for code in codes]
        if len(codes) != len(set(codes)):
            raise ValueError("Same test is listed more than once")
        return codes

    @model_validator(mode="after")
    def need_medicine_or_test(self):
        if not self.items and not self.test_codes:
            raise ValueError("Add at least one medicine or one test")
        return self

class PrescriptionItemMatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    medicine_id: uuid.UUID


class PrescriptionItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    medicine: Optional[MedicineSummary]
    medicine_name: str
    strength: Optional[str]
    instructions: Optional[str]
    quantity_prescribed: int
    quantity_delivered: int
    dispense_status: DispenseStatus

class PrescriptionTestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    test: TestSummary

class PrescriptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient: PatientSummary
    prescriber_name: str
    recorded_by: uuid.UUID
    prescription_date: date
    notes: Optional[str]
    status: PrescriptionStatus
    items: list[PrescriptionItemRead]
    doctor_id: Optional[uuid.UUID]
    appointment_id: Optional[uuid.UUID]
    diagnostic_order_id: Optional[uuid.UUID]
    tests: list[PrescriptionTestRead]



class MyPrescriptionItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    medicine_name: str
    strength: Optional[str]
    instructions: Optional[str]
    quantity_prescribed: int
    quantity_delivered: int
    dispense_status: DispenseStatus


class MyPrescriptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    prescriber_name: str
    prescription_date: date
    status: PrescriptionStatus
    items: list[MyPrescriptionItemRead]
    diagnosis: Optional[str]
    notes: Optional[str]
    tests: list[PrescriptionTestRead]

class PrescriptionPharmacyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient: PatientSummary
    prescriber_name: str
    prescription_date: date
    status: PrescriptionStatus
    items: list[PrescriptionItemRead]