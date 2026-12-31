
# Biomarker Data Quality Rules

## 1. Overview

This document describes the technical data quality checks
implemented in the Biomarker Data Engineering Platform.

The checks validate structural integrity, data completeness,
referential integrity and logical consistency.

These checks are technical validation rules and do not
establish clinical validity.

## 2. Missing Assay Results

Severity: ERROR

Description:
Checks whether every sample has a corresponding assay result.

Expected behaviour:
- ADA, TAB and NAB samples should have corresponding
  immunogenicity results.
- PK samples should have corresponding PK results.

A missing result indicates incomplete assay data.

## 3. Invalid Subject References

Severity: ERROR

Description:
Checks whether every sample references an existing subject.

Expected behaviour:
Every sample.subject_id must exist in the subjects table.

## 4. Invalid Study References

Severity: ERROR

Description:
Checks whether every subject references an existing study.

Expected behaviour:
Every subject.study_id must exist in the studies table.

## 5. Duplicate Sample IDs

Severity: ERROR

Description:
Checks for duplicate sample identifiers.

Expected behaviour:
Every sample_id must uniquely identify a sample.

## 6. Invalid Immunogenicity Values

Severity: ERROR

Description:
Checks the validity of ADA, TAB and NAB result values.

Expected behaviour:
- Screening values must be Positive or Negative.
- Confirmatory values must be Positive or Negative when applicable.
- Titer values must be numeric and positive when applicable.
- NAB inhibition percentage must be between 0 and 100.

## 7. Invalid PK Values

Severity: ERROR

Description:
Checks the validity of pharmacokinetic result values.

Expected behaviour:
- Timepoint must be greater than or equal to zero.
- Concentration must be greater than or equal to zero when populated.
- BLQ flag must be Y or N.

## 8. Missing Metadata

Severity: WARNING

Description:
Identifies missing metadata in study, subject and sample records.

Missing metadata may affect downstream analysis and
interpretation but does not necessarily invalidate the record.

## 9. Repeated PK Subject/Visit/Timepoint Combinations

Severity: WARNING

Description:
Identifies multiple PK records associated with the same
subject, visit and timepoint.

Possible explanations:
- Replicate measurements.
- Repeated sample collection.
- Duplicate records.
- Other study-specific data collection patterns.

Important:
A repeated combination is not automatically a data error.
Additional metadata, such as a replicate identifier, may
be necessary to determine whether records are legitimate.

## 10. Immunogenicity Logical Consistency

Severity: ERROR

Description:
Checks the logical relationships between screening,
confirmatory and titer values.

Expected behaviour:
- Negative screening results should not have confirmatory
  results or titers.
- Positive screening results should have valid confirmatory
  results.
- Positive confirmatory results should have valid positive titers.
- Negative confirmatory results should not have titers.

## 11. Severity Definitions

ERROR:
A finding violates a required technical data validation rule.
An error-level finding causes the SQL QC gate to fail.

WARNING:
A finding requires investigation but does not automatically
fail the pipeline.

PASSED:
No findings were detected for the relevant check.

## 12. Limitations

These checks validate technical data consistency.
They do not establish:
- Clinical correctness.
- Biological plausibility.
- Assay performance.
- Regulatory compliance.
