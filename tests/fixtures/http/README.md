# HTTP fixtures for connector tests

Small, trimmed samples of real public API responses, used with `httpx.MockTransport` so the tests
need no network. Retrieved on 2026-10-14 with plain `curl`. Large free-text fields, locations,
affiliations and report bodies were removed or truncated. No personal data is included.

| File | Source URL |
| --- | --- |
| clinicaltrials_search_page1.json | https://clinicaltrials.gov/api/v2/studies?query.cond=asthma&filter.overallStatus=RECRUITING&pageSize=2&countTotal=true |
| clinicaltrials_search_page2.json | same query, `pageToken` from page 1, pageSize=1 |
| clinicaltrials_NCT00000620.json | https://clinicaltrials.gov/api/v2/studies/NCT00000620 |
| pubmed_esearch.json | https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term=aspirin&retmax=2&retmode=json |
| pubmed_efetch.xml | https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id=31452104,31452105&retmode=xml (affiliations removed) |
| openfda_event_counts.json | https://api.fda.gov/drug/event.json?search=patient.drug.openfda.generic_name:aspirin&count=patient.reaction.reactionmeddrapt.exact&limit=3 |
| openfda_total_*.json | https://api.fda.gov/drug/event.json with limit=1; only `meta` kept (drug, event, drug AND event, no filter) |
| openfda_label.json | https://api.fda.gov/drug/label.json?search=openfda.generic_name:aspirin&limit=2 (text truncated) |
| openfda_enforcement.json | https://api.fda.gov/drug/enforcement.json?search=product_description:aspirin&limit=2 (trimmed) |
| dailymed_spls.json | https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?drug_name=aspirin&pagesize=2 |
| dailymed_spl.xml | https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/03774690-662b-1c30-e063-6294a90a3488.xml (two sections kept, text truncated) |
| opentargets_search.json, opentargets_associations.json, opentargets_tractability.json, opentargets_disease.json | POST https://api.platform.opentargets.org/api/v4/graphql (queries as built in `pharmaskills.connectors.opentargets`) |
| uniprot_search.json | https://rest.uniprot.org/uniprotkb/search?query=gene_exact:EGFR+AND+reviewed:true&size=1&format=json (trimmed) |
| uniprot_P00533.json | https://rest.uniprot.org/uniprotkb/P00533.json (trimmed) |
| chembl_molecule_search.json | https://www.ebi.ac.uk/chembl/api/data/molecule/search.json?q=aspirin&limit=2 (trimmed) |
| chembl_molecule_CHEMBL25.json | https://www.ebi.ac.uk/chembl/api/data/molecule/CHEMBL25.json (trimmed) |
| chembl_activity.json | https://www.ebi.ac.uk/chembl/api/data/activity.json?molecule_chembl_id=CHEMBL25&limit=2 (trimmed) |
| chembl_status.json | https://www.ebi.ac.uk/chembl/api/data/status.json |
| cdisc_library_search.json | SYNTHETIC. The CDISC Library needs a key that was not available; the shape is an assumption. |

Open Targets, ChEMBL and UniProt data are licensed CC0 or CC BY 4.0; openFDA and ClinicalTrials.gov
and PubMed/DailyMed records are US government works. Samples are included for testing only.
