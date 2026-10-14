# evidence.json

Fields (JSON schema: `evals/schemas/evidence.schema.json`).

| Field | Meaning |
| --- | --- |
| `target` | `symbol`, `ensembl_id`, `uniprot`, `disease_query`, `disease_id` |
| `evidence_level` | `high`, `moderate` or `low` per workflow step 6 |
| `versions` | Open Targets platform release, ChEMBL release, UniProt and PubMed retrieval notes |
| `approved_drugs` | Compounds with ChEMBL max phase 4 and an activity link to the target |
| `approved_drug_count` | Integer count of `approved_drugs` |
| `claims` | Array; each has `claim`, `source` (Open Targets, UniProt, ChEMBL, PubMed), `source_id`, `url`, `retrieved_at` |
| `warnings` | Strings; low evidence uses the prefix "LOW EVIDENCE" |
| `data_needed` | Items the connectors do not return (safety, tissue expression, pipeline) |

Evidence levels are a project convention for triage, not an Open Targets category. The 0.5
association score cut-off is a convention of this skill; Open Targets scores are relative
rankings in the range 0 to 1, not probabilities.
