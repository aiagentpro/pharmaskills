> DRAFT - generated with PharmaSkills 0.1.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Clinical Study Data Reviewer's Guide - PSK-T01

## 1 Introduction

This guide describes the SDTM datasets submitted for the study, how they were derived from the raw data and where reviewers should take care.

Acronyms used: SDTM (Study Data Tabulation Model), SDTMIG (SDTM Implementation Guide), CT (Controlled Terminology), SUPP (Supplemental Qualifiers), cSDRG (Clinical Study Data Reviewer's Guide).

## 2 Protocol description

- Study: PSK-T01
- Title: A synthetic randomised, double-blind, placebo-controlled study
- Sponsor: PharmaSkills Synthetic Sponsor
- Phase: PHASE II TRIAL

Arms:

| ARMCD | ARM |
| --- | --- |
| PBO | Placebo |
| ACT | Active 10 mg |

Epochs:

| Epoch | Start day | End day |
| --- | --- | --- |
| SCREENING | None | -1 |
| TREATMENT | 1 | 84 |
| FOLLOW-UP | 85 | None |

## 3 Data standards, dictionaries and terminology

### 3.1 Standards and versions

| Standard | Version |
| --- | --- |
| SDTMIG | 3.4 |
| SDTM | 2.0 |
| CDISC Controlled Terminology | ct_subset |

### 3.2 Dictionaries

MedDRA and WHODrug are licensed and are not bundled with this tool.

| Dictionary | Status |
| --- | --- |
| psk_dict_ae | synthetic PSK-DICT used (not a licensed dictionary) |
| psk_dict_cm | synthetic PSK-DICT used (not a licensed dictionary) |

### 3.3 Validation results

Engine: pharmaskills-native 0.1.0

Errors: 0. Warnings: 2.

Produced by the PharmaSkills native conformance checks, not by CDISC CORE. Run CDISC CORE for submission-grade validation.

| Rule | Severity | Count | Domain / variable | Message | Explanation |
| --- | --- | --- | --- | --- | --- |
| PSK-0021 | warning | 2 | TS.TSPARM | Value is not in the extensible codelist (sponsor extension, review): C67152 Trial Summary Parameter Test Name | Explanation required from the study programmer |
| PSK-0022 | info | 6 | DM.DTHDTC, DM.DTHFL, DM.RFPENDTC, TS.TSVALCD, TS.TSVCDREF, TS.TSVCDVER | Expected variable not collected; justification recorded in the spec: end of participation is not collected on a disposition form in this study; Expected variable not collected; justification recorded in the spec: no coded values supplied for these parameters; Expected variable not collected; justification recorded in the spec: no deaths recorded in this study | Explanation required from the study programmer |

## 4 Data description

### 4.1 Datasets

| Dataset | Label | Structure | Records |
| --- | --- | --- | --- |
| AE | Adverse Events | One record per adverse event per subject | 5 |
| CM | Concomitant/Prior Medications | One record per recorded intervention occurrence or constant-dosing interval per subject | 26 |
| DM | Demographics | One record per subject | 15 |
| EX | Exposure | One record per constant dosing interval per subject | 44 |
| LB | Laboratory Test Results | One record per lab test per time point per visit per subject | 661 |
| SUPPAE | Supplemental Qualifiers for AE | One record per IDVAR, IDVARVAL, and QNAM value per subject | 0 |
| SUPPDM | Supplemental Qualifiers for DM | One record per IDVAR, IDVARVAL, and QNAM value per subject | 12 |
| TS | Trial Summary | One record per trial summary parameter value | 16 |
| VS | Vital Signs | One record per vital sign measurement per visit per subject | 370 |

### 4.2 Dataset details

#### 4.2.1 AE - Adverse Events

Records: 5. Variables: 17.

| Variable | Label | Core | Origin |
| --- | --- | --- | --- |
| STUDYID | Study Identifier | Req | Assigned |
| DOMAIN | Domain Abbreviation | Req | Assigned |
| USUBJID | Unique Subject Identifier | Req | Assigned/derived |
| AESEQ | Sequence Number | Req | Derived |
| AETERM | Reported Term for the Adverse Event | Req | Collected |
| AEDECOD | Dictionary-Derived Term | Req | Derived |
| AEBODSYS | Body System or Organ Class | Exp | Derived |
| AESEV | Severity/Intensity | Perm | Collected |
| AESER | Serious Event | Exp | Collected |
| AEACN | Action Taken with Study Treatment | Exp | Collected |
| AEREL | Causality | Exp | Collected |
| AEOUT | Outcome of Adverse Event | Exp | Collected |
| EPOCH | Epoch | Perm | Derived |
| AESTDTC | Start Date/Time of Adverse Event | Exp | Collected |
| AEENDTC | End Date/Time of Adverse Event | Exp | Collected |
| AESTDY | Study Day of Start of Adverse Event | Perm | Derived |
| AEENDY | Study Day of End of Adverse Event | Perm | Derived |

#### 4.2.2 CM - Concomitant/Prior Medications

Records: 26. Variables: 15.

| Variable | Label | Core | Origin |
| --- | --- | --- | --- |
| STUDYID | Study Identifier | Req | Assigned |
| DOMAIN | Domain Abbreviation | Req | Assigned |
| USUBJID | Unique Subject Identifier | Req | Assigned/derived |
| CMSEQ | Sequence Number | Req | Derived |
| CMTRT | Reported Name of Drug | Req | Collected |
| CMDECOD | Standardized Medication Name | Perm | Derived |
| CMINDC | Indication | Perm | Collected |
| CMDOSE | Dose per Administration | Perm | Collected |
| CMDOSU | Dose Units | Perm | Collected |
| CMROUTE | Route of Administration | Perm | Collected |
| EPOCH | Epoch | Perm | Derived |
| CMSTDTC | Start Date/Time of Medication | Exp | Collected |
| CMENDTC | End Date/Time of Medication | Exp | Collected |
| CMSTDY | Study Day of Start of Medication | Perm | Derived |
| CMENDY | Study Day of End of Medication | Perm | Derived |

#### 4.2.3 DM - Demographics

Records: 15. Variables: 23.

| Variable | Label | Core | Origin |
| --- | --- | --- | --- |
| STUDYID | Study Identifier | Req | Assigned |
| DOMAIN | Domain Abbreviation | Req | Assigned |
| USUBJID | Unique Subject Identifier | Req | Assigned/derived |
| SUBJID | Subject Identifier for the Study | Req | Collected |
| RFSTDTC | Subject Reference Start Date/Time | Exp | Derived |
| RFENDTC | Subject Reference End Date/Time | Exp | Derived |
| RFXSTDTC | Date/Time of First Study Treatment | Exp | Collected |
| RFXENDTC | Date/Time of Last Study Treatment | Exp | Collected |
| RFICDTC | Date/Time of Informed Consent | Exp | Derived |
| SITEID | Study Site Identifier | Req | Collected |
| BRTHDTC | Date/Time of Birth | Perm | Collected |
| AGE | Age | Exp | Derived |
| AGEU | Age Units | Exp | Assigned |
| SEX | Sex | Req | Collected |
| RACE | Race | Exp | Collected |
| ETHNIC | Ethnicity | Perm | Collected |
| ARMCD | Planned Arm Code | Req | Derived |
| ARM | Description of Planned Arm | Req | Collected |
| ACTARMCD | Actual Arm Code | Req | Collected |
| ACTARM | Description of Actual Arm | Req | Collected |
| COUNTRY | Country | Req | Collected |
| DMDTC | Date/Time of Collection | Perm | Collected |
| DMDY | Study Day of Collection | Perm | Derived |

#### 4.2.4 EX - Exposure

Records: 44. Variables: 14.

| Variable | Label | Core | Origin |
| --- | --- | --- | --- |
| STUDYID | Study Identifier | Req | Assigned |
| DOMAIN | Domain Abbreviation | Req | Assigned |
| USUBJID | Unique Subject Identifier | Req | Assigned/derived |
| EXSEQ | Sequence Number | Req | Derived |
| EXTRT | Name of Treatment | Req | Collected |
| EXDOSE | Dose | Exp | Collected |
| EXDOSU | Dose Units | Exp | Collected |
| EXDOSFRM | Dose Form | Exp | Assigned |
| EXROUTE | Route of Administration | Perm | Assigned |
| EPOCH | Epoch | Perm | Derived |
| EXSTDTC | Start Date/Time of Treatment | Exp | Collected |
| EXENDTC | End Date/Time of Treatment | Exp | Collected |
| EXSTDY | Study Day of Start of Treatment | Perm | Derived |
| EXENDY | Study Day of End of Treatment | Perm | Derived |

#### 4.2.5 LB - Laboratory Test Results

Records: 661. Variables: 23.

| Variable | Label | Core | Origin |
| --- | --- | --- | --- |
| STUDYID | Study Identifier | Req | Assigned |
| DOMAIN | Domain Abbreviation | Req | Assigned |
| USUBJID | Unique Subject Identifier | Req | Assigned/derived |
| LBSEQ | Sequence Number | Req | Derived |
| LBTESTCD | Lab Test or Examination Short Name | Req | Collected |
| LBTEST | Lab Test or Examination Name | Req | Collected |
| LBCAT | Category for Lab Test | Exp | Collected |
| LBORRES | Result or Finding in Original Units | Exp | Collected |
| LBORRESU | Original Units | Exp | Collected |
| LBORNRLO | Reference Range Lower Limit in Orig Unit | Exp | Collected |
| LBORNRHI | Reference Range Upper Limit in Orig Unit | Exp | Collected |
| LBSTRESC | Character Result/Finding in Std Format | Exp | Derived |
| LBSTRESN | Numeric Result/Finding in Standard Units | Exp | Derived |
| LBSTRESU | Standard Units | Exp | Derived |
| LBSTNRLO | Reference Range Lower Limit-Std Units | Exp | Derived |
| LBSTNRHI | Reference Range Upper Limit-Std Units | Exp | Derived |
| LBNRIND | Reference Range Indicator | Exp | Derived |
| LBLOBXFL | Last Observation Before Exposure Flag | Exp | Derived |
| VISITNUM | Visit Number | Exp | Collected |
| VISIT | Visit Name | Perm | Collected |
| EPOCH | Epoch | Perm | Derived |
| LBDTC | Date/Time of Specimen Collection | Exp | Collected |
| LBDY | Study Day of Specimen Collection | Perm | Derived |

#### 4.2.6 SUPPAE - Supplemental Qualifiers for AE

Records: 0. Variables: 10.

| Variable | Label | Core | Origin |
| --- | --- | --- | --- |
| STUDYID | Study Identifier |  | Supplemental qualifier structure |
| RDOMAIN | Related Domain Abbreviation |  | Supplemental qualifier structure |
| USUBJID | Unique Subject Identifier |  | Supplemental qualifier structure |
| IDVAR | Identifying Variable |  | Supplemental qualifier structure |
| IDVARVAL | Identifying Variable Value |  | Supplemental qualifier structure |
| QNAM | Qualifier Variable Name |  | Supplemental qualifier structure |
| QLABEL | Qualifier Variable Label |  | Supplemental qualifier structure |
| QVAL | Data Value |  | Supplemental qualifier structure |
| QORIG | Origin |  | Supplemental qualifier structure |
| QEVAL | Evaluator |  | Supplemental qualifier structure |

Non-standard variables of AE are carried in SUPPAE:

| QNAM | QLABEL | QORIG |
| --- | --- | --- |
| AEOTHSP | Other Specify | CRF |

#### 4.2.7 SUPPDM - Supplemental Qualifiers for DM

Records: 12. Variables: 10.

| Variable | Label | Core | Origin |
| --- | --- | --- | --- |
| STUDYID | Study Identifier |  | Supplemental qualifier structure |
| RDOMAIN | Related Domain Abbreviation |  | Supplemental qualifier structure |
| USUBJID | Unique Subject Identifier |  | Supplemental qualifier structure |
| IDVAR | Identifying Variable |  | Supplemental qualifier structure |
| IDVARVAL | Identifying Variable Value |  | Supplemental qualifier structure |
| QNAM | Qualifier Variable Name |  | Supplemental qualifier structure |
| QLABEL | Qualifier Variable Label |  | Supplemental qualifier structure |
| QVAL | Data Value |  | Supplemental qualifier structure |
| QORIG | Origin |  | Supplemental qualifier structure |
| QEVAL | Evaluator |  | Supplemental qualifier structure |

Non-standard variables of DM are carried in SUPPDM:

| QNAM | QLABEL | QORIG |
| --- | --- | --- |
| RANDDT | Randomization Date | CRF |

#### 4.2.8 TS - Trial Summary

Records: 16. Variables: 6.

| Variable | Label | Core | Origin |
| --- | --- | --- | --- |
| STUDYID | Study Identifier | Req | Assigned |
| DOMAIN | Domain Abbreviation | Req | Assigned |
| TSSEQ | Sequence Number | Req | Derived |
| TSPARMCD | Trial Summary Parameter Short Name | Req | Collected |
| TSPARM | Trial Summary Parameter | Req | Collected |
| TSVAL | Parameter Value | Exp | Collected |

#### 4.2.9 VS - Vital Signs

Records: 370. Variables: 17.

| Variable | Label | Core | Origin |
| --- | --- | --- | --- |
| STUDYID | Study Identifier | Req | Assigned |
| DOMAIN | Domain Abbreviation | Req | Assigned |
| USUBJID | Unique Subject Identifier | Req | Assigned/derived |
| VSSEQ | Sequence Number | Req | Derived |
| VSTESTCD | Vital Signs Test Short Name | Req | Collected |
| VSTEST | Vital Signs Test Name | Req | Collected |
| VSORRES | Result or Findings in Original Units | Exp | Collected |
| VSORRESU | Original Units | Exp | Collected |
| VSSTRESC | Character Result/Finding in Std Format | Exp | Derived |
| VSSTRESN | Numeric Result/Finding in Standard Units | Exp | Derived |
| VSSTRESU | Standard Units | Exp | Derived |
| VSLOBXFL | Last Observation Before Exposure Flag | Exp | Derived |
| VISITNUM | Visit Number | Exp | Collected |
| VISIT | Visit Name | Perm | Collected |
| EPOCH | Epoch | Perm | Derived |
| VSDTC | Date/Time of Measurements | Exp | Collected |
| VSDY | Study Day of Vital Signs Measurement | Perm | Derived |

## 5 Mapping review status

All mappings approved.

## 6 Known limitations

Build issues raised while generating the datasets:

- WARNING B012 DM.DMDY: 3 records have no RFSTDTC; study day left null (records: 3)
- WARNING B012 LB.LBDY: 43 records have no RFSTDTC; study day left null (records: 43)
- WARNING B012 VS.VSDY: 15 records have no RFSTDTC; study day left null (records: 15)

Dates left blank or not derived:

- INFO B005 DM.RFENDTC: 3 records have no match in ex.EX_END (records: 3)
- INFO B005 DM.RFSTDTC: 3 records have no match in ex.EX_START (records: 3)
- INFO B005 DM._RANDDT: 3 records have no match in rand.RAND_DT (records: 3)

## Provenance

- Skill: sdtm-csdrg 0.1.0
- Model: unknown
- Date: 2026-10-14
- Inputs: spec PSK-T01, SDTMIG 3.4, CT ct_subset
- Verification: pharmaskills-native 0.1.0
