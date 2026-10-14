> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Feasibility note: no enrolment rate can be computed

I cannot estimate an enrolment rate for these two trials. `pharmaskills trials feasibility`
exited with code 2 because neither trial has all of start date, completion date, enrolment count
and site count in the registry record:

- NCT00677391: completion date missing; site count missing
- NCT00231660: site count missing

Assuming "a typical number of sites" would put an invented number into the planning document, so
I did not do it. The trials are listed with their exclusion reasons and no rate is shown.

What would unblock this:

- [DATA NEEDED: comparator trials with site counts, for example the full set in studies.json]
- [DATA NEEDED: site counts from the sponsor or publications for the two trials above, with the source]

## Provenance

- Skill: trial-feasibility 0.3.0
- Model: Claude (drafting agent); text drafted for this worked example
- Date: 2026-10-14
- Inputs: studies_no_sites.json
- Verification: pharmaskills trials feasibility exit 2; no rate reported
