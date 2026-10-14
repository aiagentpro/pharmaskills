# X and LinkedIn post drafts

Drafts for the owner. Publish only after v1.0.0 is actually released and the install commands
have been verified against the published packages. Attach the demo GIF only after it has been
rendered from `docs/demo.tape` (it has not been rendered yet). Every number below is read from
`bench/results/2026-10-14/`. Do not add claims beyond these numbers. Do not say or imply CDISC
CORE conformance, validation or regulatory acceptance.

## X, launch post (single)

```text
PharmaSkills v1.0.0: 36 open source skills that teach your AI agent the drug development
lifecycle, with every output checked against the standard it claims.

Raw EDC to SDTM on two synthetic studies: 0 validation errors (native engine), 100% record
match against gold, byte-identical rebuild, under 1 s per study.

Drafts for qualified review. Not validated GxP software.
https://github.com/aiagentpro/pharmaskills
```

## X, thread (5 posts)

```text
1/ We open sourced PharmaSkills: 36 skills, deterministic tools and an MCP server for Claude
Code, Codex, Cursor, Gemini CLI and OpenCode. Protocols, CDISC, CSRs, safety, CMC, regulatory.

2/ The idea: verify, do not trust. Every skill that produces a standards-governed artefact runs
a deterministic check and reports pass and fail. Prose is scored with a rubric.

3/ Flagship: the SDTM mapper. The model proposes a mapping spec, never data. A deterministic
engine builds the datasets, so the same inputs give byte-identical files.

4/ Measured on two synthetic studies (PSK-001, PSK-002): 0 errors, 117/117 and 112/112 spec
variables matched, 100% record match (10,410 and 8,361 records). Validated with the native
engine; CDISC CORE was not run in our build environment.

5/ Honest limits: drafts only, not validated GxP, no licensed dictionaries, synthetic benchmark
data. Guardrails, the benchmark methodology and the FAQ are in the docs. Feedback and skill
requests welcome.
```

## LinkedIn, launch post

```text
I have open sourced PharmaSkills, a skills pack that teaches AI agents the drug development
lifecycle.

What is in v1.0.0
- 36 skills across nine lifecycle stages: discovery, preclinical, clinical development,
  clinical data, regulatory, safety, CMC, quality and medical affairs
- Deterministic tools (calculators, validators, structure checkers) the skills call for anything
  that must be exact
- An MCP server with 114 tools
- Works with Claude Code, Codex, Cursor, Gemini CLI and OpenCode

The flagship is an SDTM mapper: raw EDC exports to SDTM datasets, a mapping spec, Define-XML 2.1
and a reviewer's guide draft. On two synthetic studies it produced 0 validation errors with the
native engine, matched 100% of gold records (10,410 and 8,361), and rebuilt byte-identically in
under a second per study. CDISC CORE was not run in our build environment, so I do not claim
CORE conformance.

What it is not: validated GxP software, a Part 11 system, or a source of regulatory advice.
Everything is a draft for qualified review. MedDRA and WHODrug are not included.

Code, docs and benchmark methodology: https://github.com/aiagentpro/pharmaskills

I would value feedback from clinical programmers, medical writers and regulatory colleagues on
which skills to build next.
```

## LinkedIn, follow-up (day 3 to 5)

```text
Three things people asked about PharmaSkills.

1. Is it validated? No. It is a toolkit for drafts. The csv-gamp5 skill explains what you must
   do to validate it for your own use.
2. Can I use real data? Only if de-identified and permitted by your organisation. A local model
   option exists and there is no telemetry.
3. Why no MedDRA? It is licensed. Bring your own files; the tools use them locally.

https://github.com/aiagentpro/pharmaskills
```
