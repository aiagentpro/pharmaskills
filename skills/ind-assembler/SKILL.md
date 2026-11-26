---
name: ind-assembler
description: Map available documents to 21 CFR 312.23(a) IND content items, Form 1571 and 1572 fields and eCTD placement, and list gaps such as a missing investigator's brochure. Use when planning or auditing an IND assembly; non-US programs get a note.
license: Apache-2.0
metadata:
  stage: regulatory
  lifecycle: [ind, ind]
  tier: 1
  standards: [21 CFR 312.23, 21 CFR 312.22, Form FDA 1571, Form FDA 1572, ICH M4, FDA eCTD guidance]
  tools:
    - pharmaskills reg ind-checklist
    - pharmaskills reg ctd-map
    - pharmaskills docs banner
  inputs: [program_facts, available_documents]
  outputs: [ind_map_md, ind_gaps_csv, ind_checklist_json]
  gxp_note: Draft for qualified review. Not a validated system and not legal or regulatory advice.
  min_pharmaskills: "0.3.0"
---

# IND content map and gap list

## Purpose

Produce, for a regulatory affairs lead, a content map of an Investigational New Drug (IND)
application: which document covers each 21 CFR 312.23(a) item, which Form FDA 1571 and 1572
fields are provided or missing, where each item sits in the eCTD, and a prioritised gap list.
Everything is a draft for review by qualified regulatory personnel.

## When to use / when not to use

Use when planning an initial IND, auditing a draft IND package, or preparing the gap list for a
pre-IND discussion.

Do not use for: signing or completing forms on anyone's behalf, authoring the underlying
documents (use the relevant drafting skills), amendments and safety reports after the initial
IND (a different process), non-US applications (a Clinical Trial Application has a different
dossier; give the note and stop), or any claim that the IND is complete and ready to file.

## Inputs

Required: a folder of available documents (DOCX, Markdown or text; names and headings are
the evidence) and program facts (`facts.yaml`: program region, sponsor, drug, phase,
indication, submission type, and Form 1571 and 1572 field values).

Ask once for anything missing, then proceed with stated assumptions and `[DATA NEEDED: ...]`
placeholders. State the region assumed (US FDA unless told otherwise). If `pharmaskills` is
not installed, tell the user to run `uv tool install pharmaskills`, check `pharmaskills
--version` against `min_pharmaskills`, and produce only the item list from
`references/ind-items.md`, marked unverified, with no document matching.

## Workflow

1. **Collect facts and documents.** Confirm the folder and write `facts.yaml` from
   `templates/facts.yaml` with only values the user gave. Never invent a sponsor address,
   investigator or facility.
2. **Run the checklist.** `pharmaskills reg ind-checklist --docs <folder> --facts facts.yaml
   --out out/ind_checklist.json --gaps out/ind_gaps.csv`. Exit 2 means gaps exist; the report is
   still written. Check the `non_us` field.
3. **Review the matches.** A match is by file name or heading, not by content quality. Open the
   evidence for each present item and downgrade it in your notes when the document is clearly a
   placeholder or draft.
4. **Resolve eCTD locations.** Use the checklist placement and, for Module 2 to 5 content,
   `pharmaskills reg ctd-map --content-type <type>`. Placement is a guide: verify against the
   current FDA eCTD Module 1 specification and technical conformance guide.
5. **Write `out/ind_map.md`** from `templates/ind-map.md`: summary, content map, Form 1571 and
   1572 field status, non-US note when `non_us` is true, ordered actions. Insert the draft
   banner and provenance with `pharmaskills docs banner --apply out/ind_map.md`.
6. **Report** using the output contract below.

## Output contract

Under `out/`:

| File | Content |
| --- | --- |
| `ind_checklist.json` | Items, status, evidence, eCTD placement, forms, non-US flag |
| `ind_gaps.csv` | One row per missing item: id, item, citation, severity, action, placement |
| `ind_map.md` | Content map, form field status, actions, banner and provenance |

State plainly in the answer: items found out of items checked, every critical gap (the
investigator's brochure is critical), the region assumed, assumptions and what needs a human.

## Verification

Run and report: `reg ind-checklist` (exit 0 complete, 2 gaps listed), missing investigator's
brochure flagged as critical when absent, every item has an eCTD placement, non-US note present
for non-US programs, banner present. On failure fix the inputs and rerun up to three times,
then report what remains. Document matching by name or heading cannot judge adequacy of content;
say so.

## Guardrails

- Insert the draft banner in every generated document; never claim the IND is complete,
  compliant or ready to submit, and never give legal or regulatory advice.
- Never fabricate documents, form field values, signatures, addresses, IND numbers or
  attestations. Forms are signed by the sponsor and investigators, not by you.
- Never mark an item present without a document; never remove a gap to improve the look.
- Cite 21 CFR 312.23(a) items by paragraph (see `references/`). State the region assumed.
- Degrade gracefully: no network is needed; without the tools package, template-only output.
- Warn when documents look like real patient data; recommend de-identification.

## References

- `references/ind-items.md` - 21 CFR 312.23(a) items, forms, eCTD locations (project notes)
- `references/ectd-placement.md` - how to read and verify the placement guide
- Public sources: 21 CFR 312.23 and 312.22 (ecfr.gov), Forms FDA 1571 and 1572 (fda.gov),
  FDA eCTD guidance and Module 1 specification, ICH M4.

Templates: `templates/facts.yaml`, `templates/ind-map.md`. Script: `scripts/run_ind.sh`
(thin wrapper around `pharmaskills reg ind-checklist`).

## Examples

Worked example with inputs and outputs: `examples/regulatory/ind-assembler/`. Synthetic inputs:
`skills/ind-assembler/evals/fixtures/` (seven placeholder documents, two facts files).
