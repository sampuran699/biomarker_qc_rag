
import pytest
from sqlalchemy import CheckConstraint, UniqueConstraint

from src.models import (
    Study,
    Subject,
    Sample,
    ImmunogenicityResult,
    PKResult,
)


def test_model_table_names():
    assert Study.__tablename__ == "studies"
    assert Subject.__tablename__ == "subjects"
    assert Sample.__tablename__ == "samples"
    assert ImmunogenicityResult.__tablename__ == "immunogenicity_results"
    assert PKResult.__tablename__ == "pk_results"


def test_primary_keys():
    assert list(Study.__table__.primary_key.columns.keys()) == ["study_id"]
    assert list(Subject.__table__.primary_key.columns.keys()) == ["subject_id"]
    assert list(Sample.__table__.primary_key.columns.keys()) == ["sample_id"]
    assert list(ImmunogenicityResult.__table__.primary_key.columns.keys()) == ["sample_id"]
    assert list(PKResult.__table__.primary_key.columns.keys()) == ["result_id"]


def test_subject_foreign_key():
    foreign_keys = Subject.__table__.c.study_id.foreign_keys

    assert len(foreign_keys) == 1
    assert "studies.study_id" in {
        fk.target_fullname for fk in foreign_keys
    }


def test_sample_foreign_key():
    foreign_keys = Sample.__table__.c.subject_id.foreign_keys

    assert "subjects.subject_id" in {
        fk.target_fullname for fk in foreign_keys
    }


def test_result_foreign_keys():
    assert "samples.sample_id" in {
        fk.target_fullname
        for fk in ImmunogenicityResult.__table__.c.sample_id.foreign_keys
    }

    assert "samples.sample_id" in {
        fk.target_fullname
        for fk in PKResult.__table__.c.sample_id.foreign_keys
    }


def test_relationships_are_configured():
    assert Study.subjects.property.back_populates == "study"
    assert Subject.study.property.back_populates == "subjects"
    assert Subject.samples.property.back_populates == "subject"
    assert Sample.subject.property.back_populates == "samples"
    assert Sample.immunogenicity_result.property.uselist is False
    assert Sample.pk_results.property.back_populates == "sample"


def test_subject_age_constraint():
    constraints = [
        str(constraint.sqltext)
        for constraint in Subject.__table__.constraints
        if isinstance(constraint, CheckConstraint)
    ]

    assert any("age >= 0" in constraint for constraint in constraints)


def test_sample_assay_type_constraint():
    constraints = [
        str(constraint.sqltext)
        for constraint in Sample.__table__.constraints
        if isinstance(constraint, CheckConstraint)
    ]

    assert any(
        all(assay in constraint for assay in ("ADA", "TAB", "NAB", "PK"))
        for constraint in constraints
    )


def test_pk_constraints():
    constraints = PKResult.__table__.constraints

    check_constraints = [
        str(constraint.sqltext)
        for constraint in constraints
        if isinstance(constraint, CheckConstraint)
    ]

    unique_constraints = [
        constraint
        for constraint in constraints
        if isinstance(constraint, UniqueConstraint)
    ]

    assert any("timepoint_hr >= 0" in check for check in check_constraints)
    assert any("blq_flag" in check for check in check_constraints)

    assert any(
        set(constraint.columns.keys()) == {"sample_id", "timepoint_hr"}
        for constraint in unique_constraints
    )


def test_model_instantiation():
    study = Study(
        study_id="STUDY001",
        study_name="Synthetic Study"
    )

    subject = Subject(
        subject_id="SUB001",
        study_id="STUDY001",
        age=35,
        sex="F"
    )

    sample = Sample(
        sample_id="SAMPLE001",
        subject_id="SUB001",
        assay_type="ADA"
    )

    result = ImmunogenicityResult(
        sample_id="SAMPLE001",
        screening="Positive",
        confirmatory="Negative",
        titer=100.0
    )

    pk_result = PKResult(
        result_id=1,
        sample_id="SAMPLE002",
        timepoint_hr=2.0,
        concentration=15.5,
        blq_flag="N"
    )

    assert study.study_id == "STUDY001"
    assert subject.age == 35
    assert sample.assay_type == "ADA"
    assert result.screening == "Positive"
    assert pk_result.timepoint_hr == 2.0
