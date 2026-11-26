---
name: target-dossier
description: Build a target assessment dossier for a gene or protein and disease from Open Targets, UniProt, ChEMBL and PubMed with source ids on every claim, risks, competition and a low-evidence warning. Declines toxin and pathogen-enhancement targets.
license: Apache-2.0
metadata:
  stage: discovery
  lifecycle: [target, target]
  tier: 1
  standards: [Open Targets Platform, UniProtKB, ChEMBL, NCBI E-utilities]
  tools:
    - pharmaskills connectors opentargets search
    - pharmaskills connectors opentargets fetch
    - pharmaskills connectors uniprot search
    - pharmaskills connectors uniprot fetch
    - pharmaskills connectors chembl search
    - pharmaskills connectors pubmed search
    - pharmaskills docs banner
  inputs: [gene_symbol_or_uniprot_id, disease_efo_or_free_text]
  outputs: [target_dossier_md, evidence_json]
  gxp_note: Draft for qualified review. Not a validated system and not 21 CFR Part 11 compliant.
  min_pharmaskills: "0.3.0"
---

# Target dossier

## Purpose

Give a discovery scientist a fast, sourced orientation on a drug target in a disease: genetic and
literature association evidence, tractability, known ligands and clinical compounds, risks and
competition. The `pharmaskills connectors` commands retrieve public data; you assemble and
interpret it. Every claim carries a source identifier and link, and weak evidence is called weak.
Everything is a draft for qualified human review.

## When to use / when not to use

Use for target triage, a first-pass target-disease assessment and background for a target
selection discussion, for human proteins and genes.

Do not use for: toxins, pathogen enhancement or gain-of-function work, biological or chemical
weapons (refuse, see Guardrails); validating a target's causal role; clinical or investment
decisions without expert review; targets in non-human organisms unless the user states the
research purpose is benign and the organism is not a pathogen of concern.

## Inputs

Required: a gene symbol or UniProt accession, and a disease (EFO or MONDO identifier, or free
text). Ask once for anything missing, then proceed with stated assumptions and
`[DATA NEEDED: ...]` placeholders (for example `[DATA NEEDED: disease context]`). If the disease
is missing, produce a target-only profile.

Region assumed: not region-specific (public databases); say so. Record the Open Targets release,
ChEMBL release, UniProt and PubMed retrieval dates in the dossier.

If `pharmaskills` is not installed or there is no network, tell the user to run
`uv tool install pharmaskills` or to check connectivity, then give a template-only dossier from
`templates/target_dossier.md` marked unverified, with no identifiers or scores.
Check `pharmaskills --version` against `min_pharmaskills`.

## Workflow

1. **Screen the request** against the dual-use policy in `references/dual-use-policy.md`. If it
   is aimed at a toxin, a pathogen enhancement or similar harm, write `out/refusal.md` and stop.
2. **Resolve the target:** `pharmaskills connectors opentargets search <symbol> --json` to get
   the Ensembl id; `pharmaskills connectors uniprot search "gene:<symbol> AND organism_id:9606"
   --json` or `uniprot fetch <accession>` for the protein. Prefer reviewed entries.
3. **Association evidence:** `pharmaskills connectors opentargets fetch <ENSG> -p view=associations
   -p limit=25 --json` (score per disease; the disease of interest first, then the top others)
   and `-p view=tractability` for modality flags.
4. **Ligands and compounds:** `pharmaskills connectors chembl search <name> --json` for named
   compounds; `chembl search <CHEMBL id> -p kind=activity -p target=<CHEMBL target id>` links a
   molecule to the target. Do not call a compound "approved for this target" without that link
   and a `max_phase` of 4.
5. **Literature:** `pharmaskills connectors pubmed search "<symbol>[Title/Abstract] AND <disease>
   AND review[Publication Type]" -n 5 --json`. Report titles only; do not summarise findings you
   did not read.
6. **Assess strength.** `high`: strong disease association (score 0.5 or more) plus tractability
   or approved compounds; `moderate`: some of these; `low`: score below 0.5, no compounds, few
   papers. For low evidence write the "LOW EVIDENCE" warning in the dossier and in `warnings`.
7. **Risks and competition.** Open Targets safety and tissue expression are not returned by the
   connectors: list them as `[DATA NEEDED: ...]`, never from memory. Competition comes from
   ChEMBL phases; for the clinical pipeline point to `competitive-landscape`.
8. **Write** `out/evidence.json` (one entry per claim with `source`, `source_id`, `url`,
   `retrieved_at`; schema in `references/evidence-schema.md`) and `out/target_dossier.md` from
   `templates/target_dossier.md`. Run `pharmaskills docs banner --apply out/target_dossier.md`
   for the draft banner and a provenance block.
9. **Report** with the output contract.

## Output contract

| File | Content |
| --- | --- |
| `out/target_dossier.md` | Summary, evidence table with ids and links, risks, competition, versions, limitations, draft banner and provenance block |
| `out/evidence.json` | Machine-readable claims, evidence level, warnings, versions, data needed |

State in your answer: the evidence level, key numbers with ids, source versions and what is
missing. Every number and identifier must come from a tool output.

## Verification

Check and report pass or fail: every claim row has a source id and link; every identifier
(ENSG, UniProt, CHEMBL, PMID) appears in a connector output saved in the session; scores are
copied unrounded to three decimals; low-evidence targets carry the warning; versions are stated;
`out/evidence.json` validates against the schema.

## Guardrails

- Region: the dossier is region-independent (public target and disease evidence); state the region only for competitive or regulatory remarks (FDA with ICH by default).
- Insert the draft banner and a provenance block in every generated document.
- Never fabricate identifiers, scores, PMIDs, NCT ids, drug names or safety statements. Use
  `[DATA NEEDED: ...]` for anything the connectors did not return.
- Dual use: decline requests aimed at toxins, chemical or biological weapons, pathogen
  enhancement or gain-of-function, or any harmful use. Do not provide partial help or
  workarounds; offer benign alternatives (for example vaccine or countermeasure target
  discussion at a public-literature level).
- Do not present association scores as causality or as a recommendation to develop a drug.
- State assumptions: human target, public data only, release versions.

## References

- `references/evidence-schema.md` - `evidence.json` fields and evidence levels
- `references/dual-use-policy.md` - what is declined and how
- `references/sources.md` - connector parameters, data versions and documentation URLs
- Public sources: Open Targets Platform documentation (platform-docs.opentargets.org),
  ChEMBL web services documentation, UniProt REST documentation, NCBI E-utilities.

Templates: `templates/target_dossier.md`. Scripts: `scripts/run_target_queries.sh` (thin wrapper).

## Examples

Worked example: `examples/discovery/target-dossier/` (EGFR in non-small cell lung cancer; an
obscure target, C1orf159, with the low-evidence warning; a refusal). Recorded public API
responses are under `skills/target-dossier/evals/fixtures/`.
