# Modality to guidance map

| Modality | Core guidance to name in the plan |
| --- | --- |
| Small molecule | ICH M3(R2), S7A, S7B, S2(R1), S5(R3), Q1A(R2), Q3A, Q3B, Q6A, Q8 to Q11 |
| Biologic (protein, antibody) | ICH S6(R1), Q5A to Q5E, Q6B (specifications), M3(R2) for general toxicology timing, S5(R3) |
| Oncology (advanced cancer) | ICH S9 relaxations in addition to the modality set; S9 Q&A |
| Cell or gene therapy | no ICH nonclinical guideline of the S6 or M3 kind applies fully; cite relevant FDA and EMA guidances by title and verify; flag as `[DATA NEEDED: confirm guidance set with regulator]` |

Rules: a biologic plan always names ICH Q6B for specifications and ICH S6(R1) for nonclinical
safety. An unknown modality is asked about once; if no answer, assume small molecule and say so
at the top of the plan and in `open_questions`.
