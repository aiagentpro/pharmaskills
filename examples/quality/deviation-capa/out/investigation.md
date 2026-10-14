> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Deviation investigation: DEV-SYN-0001 (synthetic)

## Summary

On 2026-02-10 at about 14:20 the blend for batch PSK-B-0001 (PSK-TAB-10 mg film-coated tablets, synthetic product) was found in intermediate bulk container IBC-07 after 52 hours. The approved blend hold time is 48 hours. The blend was quarantined. No tablets had been compressed from it.

Region assumed: US FDA with ICH; EU GMP chapters apply for EU sites.

## Timeline

| Date and time | Event | Source |
| --- | --- | --- |
| 2026-02-08 10:20 | Blending of PSK-B-0001 completed and blend discharged to IBC-07 (time inferred from the 52 hour finding) | [DATA NEEDED: batch record entry] |
| 2026-02-08 to 2026-02-10 | Press changeover on the compression line delayed the start of compression | Deviation report |
| 2026-02-10 14:20 | Operator finds hold time exceeded and stops | Deviation report |
| 2026-02-10 after 14:20 | Blend quarantined; QA informed | Deviation report |
| [DATA NEEDED: time] | Deviation raised in the quality system | [DATA NEEDED: system record] |

## Containment

- Blend in IBC-07 quarantined; no compression performed from it.
- [DATA NEEDED: check of preceding batch PSK-B-0000, which used blender BL-02 and IBC-07]

## Root cause analysis

Method: 5 whys supported by an Ishikawa (fishbone) analysis. This example is illustrative; the whys below need verification against batch records and interviews.

### 5 whys

| Level | Why | Answer | Evidence | Confirmed |
| --- | --- | --- | --- | --- |
| 1 | Why was the hold time exceeded? | Compression started later than the 48 hour limit | Deviation report | yes |
| 2 | Why did compression start late? | The press changeover took longer than planned | Deviation report | yes |
| 3 | Why was the delay not escalated? | No step in the schedule prompts a hold-time check before a changeover | [DATA NEEDED: SOP review] | to verify |
| 4 | Why is there no prompt? | Hold-time limits are in the validation report but not on the batch record or the shift handover form | [DATA NEEDED: document review] | to verify |
| 5 | Why were limits not transferred? | [DATA NEEDED: change history of the batch record template] | | to verify |

### Ishikawa

| Category | Candidate cause | Evidence | Status |
| --- | --- | --- | --- |
| Method | No hold-time prompt on batch record or handover | SOP review pending | to verify |
| Machine | Changeover duration longer than planned | Equipment log pending | to verify |
| Man | Shift handover did not mention the hold clock | Interview pending | to verify |
| Measurement | Hold start time not recorded where the next shift sees it | Batch record review pending | to verify |
| Material | None identified | Blend within limits at hold start | excluded |
| Mother nature | Room temperature controlled; not a factor | Environmental record pending | to verify |

Root cause conclusion: root cause not yet established. Most probable cause: hold-time limit not visible at the point of decision. Verification: [DATA NEEDED: SOP, batch record and handover form review].

## Product impact assessment

Scope: batch PSK-B-0001 only; the preceding batch PSK-B-0000 used the same blender and container and is to be checked for the same exposure [DATA NEEDED: confirmation].

Quality attributes at risk: blend uniformity, moisture, assay and degradation products. Blend uniformity and moisture were within limits at the start of the hold; values after the hold are [DATA NEEDED: moisture and assay of the blend after the hold].

Patient risk: no tablets were compressed, so no product has reached the patient; the risk is to the batch yield and quality.

Options for QA, listed neutrally: reject the blend; test the held blend against specification and assess against supporting hold-time data; take no action. QA disposition decision: [DATA NEEDED: QA disposition decision].

Notifications: whether any customer or regulator notification applies is for QA and regulatory affairs to decide.

## CAPA

See `capa.csv`. Each action has an owner, a due date and an effectiveness check.

## Approvals

[DATA NEEDED: author, reviewer and QA approver, names and dates]

## Provenance

- Skill: deviation-capa 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: deviation_report.md, batch_context.md
- Verification: quality check-capa passed
