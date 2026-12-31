from datetime import date, time
from sqlalchemy import (
    String,
    Integer,
    Date,
    Time,
    Numeric,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base


class Study(Base):
    __tablename__ = "studies"

    study_id: Mapped[str] = mapped_column(
        String(50), primary_key=True
    )
    study_name: Mapped[str | None] = mapped_column(
        String(200), nullable=True
    )

    subjects: Mapped[list["Subject"]] = relationship(
        back_populates="study"
    )


class Subject(Base):
    __tablename__ = "subjects"

    subject_id: Mapped[str] = mapped_column(
        String(50), primary_key=True
    )
    study_id: Mapped[str] = mapped_column(
        ForeignKey("studies.study_id"), nullable=False
    )
    age: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    sex: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )

    study: Mapped["Study"] = relationship(
        back_populates="subjects"
    )
    samples: Mapped[list["Sample"]] = relationship(
        back_populates="subject"
    )

    __table_args__ = (
        CheckConstraint("age IS NULL OR age >= 0"),
    )


class Sample(Base):
    __tablename__ = "samples"

    sample_id: Mapped[str] = mapped_column(
        String(50), primary_key=True
    )
    subject_id: Mapped[str] = mapped_column(
        ForeignKey("subjects.subject_id"), nullable=False
    )
    assay_type: Mapped[str] = mapped_column(
        String(10), nullable=False
    )
    visit: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )
    date_drawn: Mapped[date | None] = mapped_column(
    Date, nullable=True
    )
    time_drawn: Mapped[time | None] = mapped_column(
    Time, nullable=True
    )

    subject: Mapped["Subject"] = relationship(
        back_populates="samples"
    )
    immunogenicity_result: Mapped[
        "ImmunogenicityResult | None"
    ] = relationship(
        back_populates="sample",
        uselist=False
    )
    pk_results: Mapped[list["PKResult"]] = relationship(
        back_populates="sample"
    )

    __table_args__ = (
        CheckConstraint(
            "assay_type IN ('ADA', 'TAB', 'NAB', 'PK')"
        ),
    )


class ImmunogenicityResult(Base):
    __tablename__ = "immunogenicity_results"

    sample_id: Mapped[str] = mapped_column(
        ForeignKey("samples.sample_id"),
        primary_key=True
    )
    screening: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )
    confirmatory: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )
    titer: Mapped[float | None] = mapped_column(
        Numeric(12, 4), nullable=True
    )
    inhibition_percent: Mapped[float | None] = mapped_column(
        Numeric(8, 4), nullable=True
    )
    comments: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    sample: Mapped["Sample"] = relationship(
        back_populates="immunogenicity_result"
    )


class PKResult(Base):
    __tablename__ = "pk_results"

    result_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True
    )
    sample_id: Mapped[str] = mapped_column(
        ForeignKey("samples.sample_id"), nullable=False
    )
    timepoint_hr: Mapped[float] = mapped_column(
        Numeric(10, 3), nullable=False
    )
    concentration: Mapped[float | None] = mapped_column(
        Numeric(14, 6), nullable=True
    )
    blq_flag: Mapped[str | None] = mapped_column(
        String(1), nullable=True
    )
    comments: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    sample: Mapped["Sample"] = relationship(
        back_populates="pk_results"
    )

    __table_args__ = (
        UniqueConstraint(
            "sample_id",
            "timepoint_hr",
            name="uq_pk_sample_timepoint"
        ),
        CheckConstraint("timepoint_hr >= 0"),
        CheckConstraint(
            "blq_flag IS NULL OR blq_flag IN ('Y', 'N')"
        ),
    )
