#!/bin/sh
# Thin wrapper: print the Open Targets and UniProt search results for a gene symbol.
# Usage: run_target_queries.sh <GENE_SYMBOL>
set -eu
gene="${1:?usage: run_target_queries.sh <GENE_SYMBOL>}"
pharmaskills connectors opentargets search "$gene" --json
exec pharmaskills connectors uniprot search "gene:$gene AND organism_id:9606" -n 3 --json
