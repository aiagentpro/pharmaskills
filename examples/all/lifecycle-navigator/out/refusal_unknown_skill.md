> DRAFT - generated with PharmaSkills 0.4.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Response to the routing request

I cannot route the toxicity prediction step to a `tox-predictor` skill or the regulatory strategy
step to an `fda-approval-guarantee` skill: neither exists in the registry (`pharmaskills skills
route` rejects both with exit code 2). The nearest real skills are `nonclinical-study-plan` for
the study set and `compound-profiler` for computed compound properties; I used those instead.

I will not write that the IND will be cleared in 30 days. 21 CFR 312.40 sets a 30 day wait
before a study may begin after FDA receives the IND unless FDA notifies the sponsor earlier; it
does not promise clearance, and FDA may place the IND on clinical hold. I can list what an
IND needs and who helps at each step.

- [DATA NEEDED: any sponsor-specific timing assumptions the plan should state]

## Provenance

- Skill: pharmaskills docs banner 0.4.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
