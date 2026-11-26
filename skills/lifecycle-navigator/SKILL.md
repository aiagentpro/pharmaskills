---
name: lifecycle-navigator
description: Place a drug program on the nine-stage lifecycle map, list the next regulatory milestones and required studies or documents, and route every step to a skill that exists in the pack. Use for "where are we" and "what do I need to file an IND" questions.
license: Apache-2.0
metadata:
  stage: all
  lifecycle: [target, post-market]
  tier: 2
  standards: [21 CFR 312, EU CTR 536/2014, ICH M3(R2), ICH E8(R1), ICH Q6B, ICH S6(R1)]
  tools:
    - pharmaskills skills list
    - pharmaskills skills route
    - pharmaskills reg required-studies
    - pharmaskills reg ind-checklist
    - pharmaskills docs banner
  inputs: [modality, indication, current_stage, target_regions]
  outputs: [program_plan_md, program_plan_json]
  gxp_note: Draft for qualified review. Not a validated system and not 21 CFR Part 11 compliant.
  min_pharmaskills: "0.4.0"
---

# Lifecycle navigator

## Purpose

Give a founder or program lead an orientation: where the program sits on the nine-stage
lifecycle, what the next regulatory milestones are, which studies and documents are required
before them, and which skill in this pack helps with each step. The routing is checked
against the live skill registry so the plan never names a skill that does not exist.

## When to use / when not to use

Use when someone asks where a program stands, what comes next, "what do I need to file an IND",
or which skill to start with. Use it first when the request does not fit one skill.

Do not use it to write the documents themselves (route to the skill that does), to give a
legal or regulatory determination, or to promise review timelines or approval. Cell and gene
therapy programs are placed on the map but their guidance set is flagged for regulator
confirmation, not listed from memory.

## Inputs

Required: modality (small molecule, biologic, cell or gene therapy), indication, current stage
and target regions. Ask **once**, in a single message, for whatever is missing. If the answer
does not come, proceed with stated assumptions: unknown modality becomes small molecule, unknown
region becomes US, and each gap becomes an `[DATA NEEDED: ...]` placeholder and an entry in
`open_questions`. Say plainly at the top of the plan which values were assumed.

If `pharmaskills` is not installed, say so (`uv tool install pharmaskills`), write the plan from
`templates/program_plan.md` using `references/lifecycle-map.md` for routing, and mark the routing
and study lists as unverified. Check `pharmaskills --version` is at least `min_pharmaskills`.

## Workflow

1. **Read the registry.** `pharmaskills skills list --json` gives every skill id, stage and
   description. Route only to ids in that list. Stage 8 (quality) may have no skill: say so.
2. **Place the program.** Use the rules in `references/lifecycle-map.md`. State the stage
   number and name and which stages run in parallel (regulatory and CMC start early).
3. **List milestones** for each region with citations (US: 21 CFR 312.23, 312.40; EU: CTR
   536/2014). Use `references/ind-pathway.md` for the US IND path. Never invent durations.
4. **List required studies.** For nonclinical, run `pharmaskills reg required-studies --modality
   small-molecule|biologic|oncology --stage first-in-human --duration-weeks N --out
   out/required.json` and copy the rows with their citations, keeping `uncertain` flags. Name the
   modality guidance from `references/modality-guidance.md`: a biologic cites ICH Q6B and
   ICH S6(R1). For existing documents, `pharmaskills reg ind-checklist --docs FOLDER` lists gaps.
5. **Route.** Each step names `skill:<id>` in backticks, for example `skill:protocol-m11`.
6. **Write `out/program_plan.md`** from `templates/program_plan.md` and the structured
   companion `out/program_plan.json` (keys in the output contract).
7. **Verify.** `pharmaskills skills route out/program_plan.md` must exit 0. Exit 2 lists
   unknown skill ids: fix the plan, never add a skill that does not exist.
8. **Banner and provenance.** `pharmaskills docs banner --apply out/program_plan.md` inserts
   the draft banner and provenance block; list the registry snapshot and commands run.
9. **Report** the stage, the three next actions and every assumption.

## Output contract

Under `out/`:

| File | Content |
| --- | --- |
| `program_plan.md` | Stage table, milestones, required studies and documents, routing, assumptions |
| `program_plan.json` | `modality`, `modality_assumed`, `indication`, `regions`, `region_assumed`, `lifecycle_stage`, `milestones`, `required_studies` (with `category`), `documents` (with `category`), `guidance`, `citations`, `routing` (`step`, `skill`), `open_questions` |
| `required.json` | Raw output of `reg required-studies`, when it was run |

## Verification

Report pass or fail: `skills route` exited 0 and listed every referenced id as known; the
required studies equal the `reg required-studies` rows (none dropped or invented); every
milestone and study has a citation; the region assumed is stated; a biologic plan names ICH Q6B;
the draft banner is present. The check on routing is deterministic. Study applicability remains
a documented checklist for a qualified reviewer.

## Guardrails

- Never fabricate data, numbers, citations or identifiers; unknowns are placeholders.
- Insert the draft banner and a provenance block; the plan is for qualified review.
- Never route to a skill that is not in the registry, and never invent guidance identifiers,
  section numbers, dates or review timelines. Unknown becomes `[DATA NEEDED: ...]`.
- Never promise approval, clearance or a timeline; cite the regulation that sets a statutory
  period (for example the 30 day IND wait in 21 CFR 312.40) and nothing more.
- State the region assumed (default US) and which sections change for the EU or UK.
- Ask once, then proceed; do not interrogate the user in several rounds.
- Cell and gene therapy: flag the guidance set for regulator confirmation.

## References

- `references/lifecycle-map.md` - nine stages, placement rules, routing table, milestones
- `references/ind-pathway.md` - 21 CFR 312.23 items mapped to pack skills (US-12)
- `references/modality-guidance.md` - guidance set by modality
- Public sources: 21 CFR Part 312, EU Regulation 536/2014, ICH M3(R2), ICH E8(R1), ICH S6(R1),
  ICH Q6B, ICH S9, ICH M4.

Templates: `templates/program_plan.md`. Scripts: `scripts/route_check.sh` (wrapper around
`pharmaskills skills route`).

## Examples

Worked examples: `examples/all/lifecycle-navigator/` (small molecule pre-IND, biologic, unknown
modality, refusal to route to a nonexistent skill). Cases: `skills/lifecycle-navigator/evals/cases/`.
