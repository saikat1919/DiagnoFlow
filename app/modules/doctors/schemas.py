import uuid
from datetime import time
from decimal import Decimal
from typing import Annotated, Optional
from pydantic import (BaseModel, ConfigDict, EmailStr, Field,
                      computed_field, field_validator, model_validator)
from app.modules.users.schemas import MOBILE_NUMBER_PATTERN, ReadUser

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday",
             "Friday", "Saturday", "Sunday"]



class ScheduleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    weekday: Annotated[int, Field(ge=0, le=6)]
    start_time: time
    end_time: time

    @model_validator(mode="after")
    def check_times(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


def check_no_overlap(sessions: list[ScheduleCreate]) -> list[ScheduleCreate]:
    ordered = sorted(sessions, key=lambda s: (s.weekday, s.start_time))
    for i in range(1, len(ordered)):
        before = ordered[i - 1]
        current = ordered[i]
        if before.weekday == current.weekday and current.start_time < before.end_time:
            raise ValueError(
                f"Sessions overlap on {DAY_NAMES[current.weekday]}"
            )
    return sessions


class ScheduleReplace(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schedules: list[ScheduleCreate]

    @field_validator("schedules")
    @classmethod
    def no_overlap(cls, value: list[ScheduleCreate]) -> list[ScheduleCreate]:
        return check_no_overlap(value)


class ScheduleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    weekday: int
    start_time: time
    end_time: time

    @computed_field
    @property
    def day_name(self) -> str:
        return DAY_NAMES[self.weekday]



class DoctorCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    first_name: Annotated[str, Field(min_length=1, max_length=50)]
    last_name: Annotated[str, Field(min_length=1, max_length=50)]
    mobile_number: Annotated[str, Field(pattern=MOBILE_NUMBER_PATTERN)]
    email: EmailStr
    password: Annotated[str, Field(min_length=8, max_length=128)]

    specialization: Annotated[str, Field(min_length=1, max_length=255)]
    qualifications: Optional[str] = Field(default=None, max_length=255)
    bio: Optional[str] = Field(default=None, max_length=2000)
    consultation_fee: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)] = Decimal("500")

    schedules: list[ScheduleCreate] = []

    @field_validator("schedules")
    @classmethod
    def no_overlap(cls, value: list[ScheduleCreate]) -> list[ScheduleCreate]:
        return check_no_overlap(value)


class DoctorUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    specialization: Optional[str] = Field(default=None, min_length=1, max_length=255)
    qualifications: Optional[str] = Field(default=None, max_length=255)
    bio: Optional[str] = Field(default=None, max_length=2000)
    consultation_fee: Optional[Decimal] = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    is_active: Optional[bool] = None


class DoctorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user: ReadUser
    specialization: str
    qualifications: Optional[str]
    bio: Optional[str]
    consultation_fee: Decimal
    slot_minutes: int
    is_active: bool
    schedules: list[ScheduleRead]



class DoctorName(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    first_name: str
    last_name: str


class DoctorPublicRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user: DoctorName
    specialization: str
    qualifications: Optional[str]
    bio: Optional[str]
    consultation_fee: Decimal
    schedules: list[ScheduleRead]