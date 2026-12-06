import enum
import uuid
from datetime import date, time, datetime
from decimal import Decimal
from sqlalchemy import (Boolean, Date, DateTime,
                        Enum, ForeignKey,
                        Numeric, Time,
                        UniqueConstraint, CheckConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base, TimeStampMixin
from app.modules.patients.models import Patient
from app.modules.doctors.models import Doctor


class AppointmentStatus(str, enum.Enum):
    BOOKED = "booked"
    COMPLETED = "completed"


class Appointment(Base, TimeStampMixin):
    __tablename__ = "appointments"
    __table_args__ = (
        UniqueConstraint(
            "doctor_id", "appointment_date", "slot_start",
            name="doctor_slot_unique"
        ),
        UniqueConstraint(
            "patient_id", "doctor_id", "appointment_date",
            name="patient_doctor_day_unique"
        ),
        CheckConstraint("slot_end > slot_start", name="slot_end_after_start"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patients.id"), index=True
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("doctors.id"), index=True
    )
    appointment_date: Mapped[date] = mapped_column(Date, index=True)
    slot_start: Mapped[time] = mapped_column(Time)
    slot_end: Mapped[time] = mapped_column(Time)
    status: Mapped[AppointmentStatus] = mapped_column(
        Enum(
            AppointmentStatus,
            native_enum=False,
            length=20,
            values_callable=lambda e: [m.value for m in e]
        ),
        default=AppointmentStatus.BOOKED,
        server_default=AppointmentStatus.BOOKED.value,
        index=True
    )

    consultation_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    fee_paid: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    fee_paid_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    fee_collected_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )

    patient: Mapped[Patient] = relationship(lazy="joined")
    doctor: Mapped[Doctor] = relationship(lazy="joined")