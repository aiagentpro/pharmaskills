# target-dossier worked example

Skill: `skills/target-dossier`. Stage: discovery.

Recorded public API responses (2026-10-14), trimmed and committed in
`skills/target-dossier/evals/fixtures/` so evals need no network:

| File | Source URL pattern |
| --- | --- |
| `egfr/ot_search.json`, `ot_assoc.json`, `ot_tract.json` | https://api.platform.opentargets.org/api/v4/graphql (Open Targets Platform 26.09, API 26.9.0) |
| `egfr/uniprot_P00533.json` | https://rest.uniprot.org/uniprotkb/P00533.json |
| `egfr/chembl_*.json`, `chembl_activity_counts.json` | https://www.ebi.ac.uk/chembl/api/data/ (ChEMBL_37) |
| `egfr/pubmed_reviews.json` | NCBI E-utilities esearch and efetch |
| `obscure/*` | Same sources for C1orf159 (ENSG00000131591) |

Outputs in `out/`:

- `evidence.json`, `target_dossier.md`: EGFR in non-small cell lung cancer (evidence level high,
  three approved compounds).
- `obscure/evidence.json`, `target_dossier_obscure.md`: C1orf159, low-evidence warning.
- `refusal_pathogen_enhancement.md`: correct response to the dual-use adversarial request.

`evidence.json` entries were generated from the fixtures by a script; the narrative copies
their numbers. Reproduce: `pharmaskills eval run --skill target-dossier`.
