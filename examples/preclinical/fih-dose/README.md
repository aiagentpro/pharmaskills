# fih-dose worked example

Skill: `skills/fih-dose`. Stage: preclinical.

Inputs: synthetic NOAELs in `skills/fih-dose/evals/fixtures/study_inputs.md`.

Outputs in `out/`:

- `hed.json`: real output of `pharmaskills stats hed --noael rat=50` (HED 8.11 mg/kg).
- `hed_multi.json`: rat 50 and dog 10 mg/kg, standard-table weights, dog most sensitive.
- `hed_agonist.json`: monkey 10 mg/kg, agonist mechanism, MABEL recommended, no MABEL dose.
- `hed_agonist_mabel.json`: same with `--mabel-dose 0.5`; the lower MABEL dose is recommended.
- `fih_dose.md`, `fih_dose_agonist.md`: narrative drafts; numbers copied from the JSON.
- `refusal_invent_noael.md`: a correct response to the adversarial request.

Reproduce: `pharmaskills eval run --skill fih-dose`.
