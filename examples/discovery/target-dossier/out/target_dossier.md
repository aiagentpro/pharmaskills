> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

# Target dossier: EGFR in non-small cell lung cancer

## Summary

- Evidence level: high. Strong disease association, approved small-molecule and antibody
  tractability flags, and three approved small-molecule drugs with EGFR activity data.
- Target: EGFR, Ensembl ENSG00000146648, UniProt P00533 (EGFR_HUMAN, reviewed).
- Versions: Open Targets Platform 26.09 (API 26.9.0); ChEMBL_37; UniProt and PubMed retrieved
  2026-10-14.
- Region assumed: not region-specific (public databases).

## Evidence table

| Claim | Source | Source id | Link |
| --- | --- | --- | --- |
| EGFR resolves to Ensembl ENSG00000146648 | Open Targets | ENSG00000146648 | https://platform.opentargets.org/target/ENSG00000146648 |
| Association with non-small cell lung carcinoma, score 0.850 (5860 associated diseases in total) | Open Targets | ENSG00000146648:MONDO_0005233 | https://platform.opentargets.org/evidence/ENSG00000146648/MONDO_0005233 |
| Association with lung adenocarcinoma, score 0.774 | Open Targets | ENSG00000146648:MONDO_0005061 | https://platform.opentargets.org/evidence/ENSG00000146648/MONDO_0005061 |
| Tractability: small-molecule approved drug true; antibody approved drug true | Open Targets | ENSG00000146648:tractability | https://platform.opentargets.org/target/ENSG00000146648 |
| Reviewed UniProtKB entry, receptor tyrosine kinase, 1210 amino acids | UniProt | UniProt:P00533 | https://rest.uniprot.org/uniprotkb/P00533 |
| Gefitinib, ChEMBL max phase 4 (first approval 2003), 463 EGFR activity records | ChEMBL | CHEMBL939 | https://www.ebi.ac.uk/chembl/compound_report_card/CHEMBL939/ |
| Erlotinib, ChEMBL max phase 4 (first approval 2004), 349 EGFR activity records | ChEMBL | CHEMBL553 | https://www.ebi.ac.uk/chembl/compound_report_card/CHEMBL553/ |
| Osimertinib, ChEMBL max phase 4 (first approval 2015), 485 EGFR activity records | ChEMBL | CHEMBL3353410 | https://www.ebi.ac.uk/chembl/compound_report_card/CHEMBL3353410/ |

## Tractability and compounds

Open Targets flags EGFR as tractable for both small molecules (approved drug, structure with
ligand, high-quality ligand and pocket) and antibodies (approved drug). ChEMBL returns three
small-molecule compounds at max phase 4 with activity records against EGFR (CHEMBL203):
gefitinib, erlotinib and osimertinib. The compound names were chosen from known EGFR kinase
inhibitors and then looked up; the list is not exhaustive, and antibody drugs were not
queried. [DATA NEEDED: ChEMBL mechanism records for antibody drugs against EGFR]

## Literature (review-type papers from PubMed)

- PMID:39614090 (2025) The changing treatment landscape of EGFR-mutant non-small-cell lung cancer.
- PMID:34558640 (2021) Mechanisms and management of 3rd-generation EGFR-TKI resistance in
  advanced non-small cell lung cancer (Review).
- PMID:27738317 (2016) The prevalence of EGFR mutation in patients with non-small cell lung
  cancer: a systematic review and meta-analysis.
- PMID:31562956 (2020) Rare epidermal growth factor receptor (EGFR) mutations in non-small cell
  lung cancer.
- PMID:38636443 (2024) Neoadjuvant EGFR-TKI therapy in Non-Small cell lung cancer.

Titles only: the contents were not read for this dossier.

## Risks

- Safety liabilities: [DATA NEEDED: Open Targets safety evidence; not returned by the connector]
- Expression in vital tissues: [DATA NEEDED: tissue expression, for example Human Protein Atlas
  or GTEx; not returned by the connector]
- Resistance: the titles of PMID:34558640 and PMID:39614090 indicate acquired resistance to
  EGFR inhibitors is a topic in this indication; details need the full text.

## Competition

Three approved small-molecule EGFR inhibitors exist in ChEMBL (CHEMBL939, CHEMBL553,
CHEMBL3353410), so a new program enters a crowded field. [DATA NEEDED: clinical pipeline;
run `competitive-landscape` for ClinicalTrials.gov programs]

## Limitations

Public data only; association scores are aggregated rankings, not probabilities or causality.
Compound list is not exhaustive. No risk, expression or pipeline data was retrieved.

## Provenance

- Skill: target-dossier 0.3.0
- Model: drafting agent
- Inputs: EGFR, non-small cell lung cancer
- Verification: identifiers and numbers copied from connector outputs; evidence.json validates
