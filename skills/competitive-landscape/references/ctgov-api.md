# ClinicalTrials.gov API v2 notes

Written for this project. Official documentation: https://clinicaltrials.gov/data-api/api and
the data element definitions at https://clinicaltrials.gov/data-api/about-api/study-data-structure.

## Fields used

| Tool field | API v2 path | Notes |
| --- | --- | --- |
| `nct_id` | `protocolSection.identificationModule.nctId` | `NCT` plus 8 digits |
| `sponsor` | `protocolSection.sponsorCollaboratorsModule.leadSponsor.name` | lead sponsor only |
| `status_code` | `protocolSection.statusModule.overallStatus` | enumeration, see below |
| `phases` | `protocolSection.designModule.phases` | list, may be empty or `NA` |
| `enrollment` | `protocolSection.designModule.enrollmentInfo.count` | actual or estimated |
| `start_date`, `completion_date` | `statusModule.startDateStruct.date`, `completionDateStruct.date` | `YYYY-MM` or `YYYY-MM-DD` |
| `interventions` | `protocolSection.armsInterventionsModule.interventions` | names are sponsor-entered |

## Status values

`NOT_YET_RECRUITING`, `RECRUITING`, `ENROLLING_BY_INVITATION`, `ACTIVE_NOT_RECRUITING`,
`COMPLETED`, `SUSPENDED`, `TERMINATED`, `WITHDRAWN`, `UNKNOWN`. A `WITHDRAWN` study was stopped
before enrolling its first participant (enrolment 0).

## Limits to state in the document

- Registration is required for most interventional trials under US law (42 CFR Part 11 and
  FDAAA 801) and by ICMJE journal policy, but compliance and update timeliness vary.
- Dates are sponsor-entered; a past completion date with an active status often means a stale
  record, not a finished trial.
- Search is text based: synonyms and brand names must be searched explicitly.
