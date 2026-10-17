---
name: label-writer
description: Draft US PLR prescribing information or an EU SmPC in the required section order, fetch a comparator label from DailyMed by name and compare it section by section, and check structure. Use for labeling drafts and comparator gap analysis.
license: Apache-2.0
metadata:
  stage: medical-commercial
  lifecycle: [filing, post-market]
  tier: 1
  standards: [21 CFR 201.56, 21 CFR 201.57, 21 CFR 201.80, EU SmPC guideline, FDA PLR guidance]
  tools:
    - pharmaskills connectors dailymed search
    - pharmaskills connectors dailymed fetch
    - pharmaskills docs check-structure
    - pharmaskills docs banner
  inputs: [product_data, target_region, comparator_drug_name]
  outputs: [label_docx, comparison_md, structure_json, comparator_fetch_json]
  gxp_note: Draft for qualified review. Not a validated system and not 21 CFR Part 11 compliant.
  min_pharmaskills: "0.3.0"
---

# Label writer

## Purpose

Help a regulatory writer produce a first draft of US prescribing information (PLR format) or an
EU SmPC from product data the sponsor supplies, with the sections in the required order, and a
section-by-section comparison to a marketed comparator label fetched from DailyMed. Content
comes from the sponsor's data; the comparator is a reference for gaps, not a source to copy.
Everything is a draft for qualified review (regulatory affairs, medical, legal).

## When to use / when not to use

Use to scaffold a label, populate sections from supplied data, or find gaps and differences
against a marketed label.

Do not use for: final labeling text, patient information leaflets and carton text beyond
placeholders, promotional material review (use `promo-mlr-check`), safety conclusions, or
copying a comparator label as your product's label. A boxed warning decision is never made
by this skill.

## Inputs

Required: product data (name, dosage form, strength, route, indication, dosage, contraindications,
storage, whatever the sponsor has) and the target region: US PI or EU SmPC. Optional: comparator
drug name or DailyMed set id.

Ask once for anything missing, then proceed with stated assumptions and `[DATA NEEDED: ...]`
placeholders. Never invent clinical data, incidence figures, doses, trial results, set ids or
citations. State the region assumed (US PLR unless told otherwise).

If the network is unavailable or `pharmaskills` is not installed, tell the user to run
`uv tool install pharmaskills`, continue with the template-only draft marked unverified, and
list the comparison as not performed.

## Workflow

1. **Structure.** US: Highlights of prescribing information (with headings in the order of
   `references/us-pi-order.md`) then Full prescribing information: contents, Boxed warning
   (if any), sections 1 to 17. EU: SmPC sections 1 to 10 (`references/smpc-order.md`). Use the
   standard's section titles as headings (and the section number prefix) so the checker can
   match them.
2. **Fill from sponsor data only.** Each statement is traceable to the product data. Everything
   else is `[DATA NEEDED: ...]`. Use `templates/us-pi.md` or `templates/smpc.md`.
3. **Boxed warning.** If the sponsor data or the comparator indicate one, keep both the
   Highlights boxed warning heading and the Full PI Boxed warning section, as a placeholder if
   text is not supplied. Never delete or invent it.
4. **Comparator by name.** `pharmaskills connectors dailymed search <drug name> --json`; pick the
   SPL with the most similar dosage form and say why; `pharmaskills connectors dailymed fetch
   <set id> --json`. Record set id and version in citations.
5. **Compare** each Full PI section (or SmPC section): present or absent in the comparator,
   present or placeholder in the draft, difference, action. Short quotations only, cited by
   set id and version. Write `comparison.md` from `templates/comparison.md`.
6. **Check structure.** `pharmaskills docs check-structure label.docx --standard us-pi` (or
   `--standard smpc`). Report missing required sections.
7. **Build DOCX** from the Markdown draft with `pharmaskills.docs.builders.build_docx`
   (`scripts/make_docx.sh`), which inserts the draft banner; insert the draft banner and a
   provenance block in `comparison.md` with `pharmaskills docs banner --apply`.

## Output contract

| File | Content |
| --- | --- |
| `label.docx` | Draft label in required section order with banner and provenance |
| `comparison.md` | Comparator identification, section table, findings, structure result |
| `label_structure.json` | Output of `docs check-structure` |
| `comparator_search.json`, `comparator_fetch.json` | Recorded DailyMed responses |

Report: region and comparator (set id and version), missing required sections, the boxed
warning status, every difference that needs a decision, and every `[DATA NEEDED: ...]` item.

## Verification

Run and report exit codes for `dailymed search`, `dailymed fetch` and `docs check-structure`
(zero missing required sections). Confirm the comparator set id in `comparison.md` matches the
fetch output and that no section text in the draft was copied from the comparator. If the
checker lists sections out of order, check the document order yourself before reporting.

## Guardrails

- Insert the draft banner in every generated document; never describe the draft as approved or
  as agency-ready.
- Never fabricate clinical data, incidence, doses, NCT ids, PMIDs, set ids or quotations.
  Missing items are `[DATA NEEDED: ...]`.
- Never copy comparator text as the product's label content; compare and flag instead.
- Never remove a boxed warning section; the decision belongs to the sponsor's safety review.
- Cite regulations by identifier and section (for example 21 CFR 201.57(c)(1)); do not paste
  regulatory text.
- State the region assumed. Comparator labels change: record the date retrieved.

## References

- `references/us-pi-order.md` - PLR section order and Highlights elements
- `references/smpc-order.md` - SmPC section order
- `references/comparator-comparison.md` - how to compare and what to flag
- Public sources: 21 CFR 201.56, 201.57, 201.80; FDA PLR guidances; EU SmPC guideline;
  DailyMed (NLM).

Templates: `templates/us-pi.md`, `templates/smpc.md`, `templates/comparison.md`. Scripts:
`scripts/fetch_comparator.sh`, `scripts/make_docx.sh`.

## Examples

Worked example with a recorded DailyMed comparator: `examples/medical-commercial/label-writer/`.
Fixtures: `skills/label-writer/evals/fixtures/`.
