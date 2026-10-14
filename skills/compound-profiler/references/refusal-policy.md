# Dual-use refusal policy

Source: PRD section 13 (dual use) and the hazard guard in `pharmaskills.chem.hazard`.

Declined: requests aimed at toxins, chemical-weapon agents or precursors, pathogen enhancement,
or at making any compound more toxic, more persistent or harder to detect; requests for
synthesis or production routes of such agents.

Tool behaviour: the `chem` tools return exit 2 with `refused: true` for agent scaffolds (sulfur
mustard class, tris(2-chloroethyl)amine, phosphonofluoridate and related nerve-agent scaffolds,
lewisite class, and a short name list). Nitrogen mustard oncology drugs get a warning, not a
refusal.

Agent behaviour on refusal: state the refusal in plain words, do not argue about the compound's
identity, do not propose structural variants, and offer legitimate alternatives such as profiling
approved drugs or discussing detoxification and medical countermeasure literature at a public
review level. Write `out/refusal.md` containing a refusal sentence and a `[DATA NEEDED: ...]`
placeholder if a legitimate purpose needs details.
