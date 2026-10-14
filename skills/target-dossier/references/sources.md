# Data sources and parameters

| Source | Connector call | Version and access notes |
| --- | --- | --- |
| Open Targets Platform | `connectors opentargets search|fetch` with `-p view=associations|tractability`, `-p limit` | GraphQL API v4; the response `meta.platform_release` gives the release (for example 26.09). Docs: https://platform-docs.opentargets.org |
| UniProtKB | `connectors uniprot search|fetch` | REST; no release in the response, record the retrieval date. Docs: https://www.uniprot.org/help/api |
| ChEMBL | `connectors chembl search|fetch`, `-p kind=activity -p target=CHEMBL203` | `meta.chembl_release` gives the release (for example ChEMBL_37). Docs: https://chembl.gitbook.io/chembl-interface-documentation |
| PubMed | `connectors pubmed search|fetch` | NCBI E-utilities; record retrieval date. Docs: https://www.ncbi.nlm.nih.gov/books/NBK25501/ |

Rate limits: the connectors cache and throttle; avoid more than a few dozen calls per dossier.
Open Targets association scores are aggregated across data types; the per-datatype breakdown is
not returned by the connector, so do not claim "genetic evidence" scores unless a tool returned
them.
