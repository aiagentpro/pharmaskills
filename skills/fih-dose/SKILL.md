---
name: fih-dose
description: Derive a first-in-human starting dose from animal NOAELs (HED by body surface area, most sensitive species, safety factor, MRSD) and recommend a MABEL approach for high-risk biologics. Use for FIH dose rationale drafts.
license: Apache-2.0
metadata:
  stage: preclinical
  lifecycle: [ind, phase-1]
  tier: 1
  standards: [FDA MRSD guidance (2005), EMA FIH guideline EMEA/CHMP/SWP/28367/07 Rev. 1 (2017), ICH M3(R2), ICH S9]
  tools:
    - pharmaskills stats hed
    - pharmaskills docs banner
  inputs: [noael_per_species, species_weights, route, mechanism_class, mabel_dose]
  outputs: [hed_json, fih_dose_md]
  gxp_note: Draft for qualified review. Not a validated system and not 21 CFR Part 11 compliant.
  min_pharmaskills: "0.3.0"
---

# FIH dose

## Purpose

Produce a first-in-human (FIH) starting dose rationale with a calculation table for a
toxicologist, clinical pharmacologist or regulatory writer. The deterministic `pharmaskills stats
hed` engine converts NOAELs to human equivalent doses (HED), picks the most sensitive species,
applies the safety factor and reports the maximum recommended starting dose (MRSD). You gather and
check the inputs, choose the mechanism class honestly, run the tool and write the rationale.
Everything is a draft for qualified human review; the dose decision belongs to qualified people.

## When to use / when not to use

Use for small molecules and biologics entering healthy-volunteer or patient FIH studies where
NOAELs from GLP toxicology are available.

Do not use to set a dose for a specific person, for oncology cytotoxics in patients (ICH S9 uses
different starting-dose logic), for pediatric dosing, or when no GLP NOAEL exists. Never invent a
NOAEL, a species weight, a PK-derived margin or a MABEL value.

## Inputs

Required: NOAEL (mg/kg) per species with the study reference (duration, route, GLP status);
route of administration; mechanism class (`standard`, `agonist`, `immune-activating`, `novel`).
Ask once for anything missing, then proceed with stated assumptions and `[DATA NEEDED: ...]`
placeholders.

Optional: species body weights in kg (if absent the tool uses the standard table of FDA 2005
Table 1 and says so), human weight (default 60 kg), safety factor (default 10), relevant species
list (pharmacologically relevant species only), MABEL-derived dose in mg with its derivation.

State the region assumed: US FDA with ICH, plus EMA FIH guideline for high-risk medicinal
products; state any other assumption.

If `pharmaskills` is not installed, tell the user to run `uv tool install pharmaskills`, then
give a template-only rationale (`templates/fih_dose.md`) with no computed numbers, marked
unverified. Check `pharmaskills --version` against `min_pharmaskills`.

## Workflow

1. **Collect and check inputs.** One NOAEL per species, each tied to a GLP study. Confirm the
   species are pharmacologically relevant (for example a monoclonal antibody that does not bind
   rat target belongs only in the "not relevant" list). Do not alter a NOAEL.
2. **Classify the mechanism.** Agonists, immune-activating molecules (for example CD28
   superagonists, T cell engagers, TLR agonists) and novel mechanisms are high risk; ask the user
   if unsure and record the answer. See `references/mrsd-and-mabel.md`.
3. **Run the engine:**
   `pharmaskills stats hed --noael rat=50 --noael dog=10 [--weight rat=0.25] --mechanism <class>
   [--relevant rat --relevant dog] [--safety-factor 10] [--mabel-dose <mg>] --out out/hed.json`.
4. **Read the result.** Most sensitive species and its HED (mg/kg), MRSD (mg/kg and mg for the
   human weight), `weight_source` per species (`standard table` or `supplied`), the
   recommendation block (`NOAEL` or `MABEL`) and the assumptions list.
5. **High-risk mechanism.** If the tool recommends MABEL and no MABEL dose was supplied, state
   that the NOAEL-based MRSD must not be used alone, list what is needed to derive MABEL
   (receptor occupancy, in vitro potency in human cells, PK/PD modelling) as
   `[DATA NEEDED: ...]`, and do not propose a number. When a MABEL dose is supplied, report the
   lower of MABEL and NOAEL-based MRSD as the tool does.
6. **Write the rationale** from `templates/fih_dose.md` to `out/fih_dose.md`: inputs table,
   calculation table (species, NOAEL, Km or weight, HED), selection, safety factor and any
   adjustment justification, recommendation, open items. Run
   `pharmaskills docs banner --apply out/fih_dose.md` for the draft banner and provenance.
7. **Report** using the output contract.

## Output contract

| File | Content |
| --- | --- |
| `out/hed.json` | Per-species HED, most sensitive species, MRSD, recommendation, assumptions |
| `out/fih_dose.md` | Rationale with calculation table, draft banner and provenance block |

State in your answer: the species and NOAEL driving the dose, whether body weights were supplied
or taken from the standard table, the safety factor and why, the NOAEL or MABEL approach, and open
items. Round only for display; copy values from `hed.json`.

## Verification

Run and report pass or fail: the engine exits 0; the species in `hed.json` match the inputs;
every number in `fih_dose.md` equals `hed.json`; `weight_source` is stated for each species;
a high-risk mechanism has an explicit MABEL statement. Sanity check: a rat NOAEL of 50 mg/kg
gives an HED of about 8.1 mg/kg (50 x 6 / 37) and a 10-fold safety factor gives about 0.81 mg/kg,
about 49 mg for 60 kg.

## Guardrails

- Insert the draft banner and a provenance block in every generated document.
- Never fabricate NOAELs, weights, species data, MABEL values, citations or study identifiers.
- Do not lower the safety factor or change the mechanism class to obtain a higher dose. A
  safety factor change needs a written scientific justification from a qualified person.
- Do not present the output as a dose recommendation for any individual.
- For monoclonal antibodies and other large biologics, body-surface-area scaling is a convention
  to document, not a validated truth; flag it for expert review.
- State the region assumed and the guidance edition used.

## References

- `references/mrsd-and-mabel.md` - algorithm, Km table use, safety factor, MABEL triggers
- `references/guidance-notes.md` - FDA 2005, EMA 2017, ICH M3(R2) and S9 notes with URLs
- Public sources: FDA, Estimating the Maximum Safe Starting Dose in Initial Clinical Trials for
  Therapeutics in Adult Healthy Volunteers (2005); EMA, Guideline on strategies to identify and
  mitigate risks for first-in-human clinical trials (EMEA/CHMP/SWP/28367/07 Rev. 1, 2017).

Templates: `templates/fih_dose.md`. Scripts: `scripts/run_hed.sh` (thin wrapper).

## Examples

Worked example: `examples/preclinical/fih-dose/` (rat NOAEL 50 mg/kg, a rat plus dog case, an
agonist antibody with and without a MABEL dose, and a refusal).
