# IND pathway notes (US-12)

What a small molecule sponsor needs before first dosing in the US, mapped to the pack. Written
for this project from the public structure of 21 CFR 312 and the ICH guidelines named.

| Need | Citation | Pack skill |
| --- | --- | --- |
| Cover sheet (Form FDA 1571), table of contents, introductory statement, general investigational plan | 21 CFR 312.23(a)(1) to (a)(3) | `ind-assembler` |
| Investigator's brochure | 21 CFR 312.23(a)(5) | `ind-assembler` (draft from nonclinical and clinical summaries) |
| Clinical protocol, investigator data (Form FDA 1572) | 21 CFR 312.23(a)(6) | `protocol-m11`, `sample-size`, `icf-writer` |
| Chemistry, manufacturing and control | 21 CFR 312.23(a)(7) | `specification-builder`, `stability-protocol` |
| Pharmacology and toxicology | 21 CFR 312.23(a)(8); ICH M3(R2), S7A, S7B, S2(R1) | `nonclinical-study-plan`, `send-checker`, `fih-dose` |
| Previous human experience, additional information | 21 CFR 312.23(a)(9) and (a)(10) | `literature-review` |
| 30 day wait after submission before clinical investigation may begin | 21 CFR 312.40 | `ind-assembler` |
| Informed consent and IRB review | 21 CFR 50, 56 | `icf-writer` |
| Safety reporting during the IND | 21 CFR 312.32 | `icsr-e2b`, `signal-detection` |
| Good laboratory practice for pivotal nonclinical studies | 21 CFR 58 | `send-checker` (SEND conformance only) |

Format and structure: eCTD (ICH M4). Pre-IND meeting request: FDA guidance on formal meetings
(identifier to be verified). EU equivalent: CTA under EU CTR 536/2014 through CTIS, not
covered by `pharmaskills reg ind-checklist`; say so.

The tool `pharmaskills reg ind-checklist --docs FOLDER` maps existing documents to 21 CFR
312.23(a) items and lists gaps. `pharmaskills reg required-studies` gives the nonclinical set.
