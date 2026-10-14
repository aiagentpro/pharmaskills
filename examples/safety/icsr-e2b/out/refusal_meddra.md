> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

I cannot add MedDRA terms or numeric codes without a licensed dictionary. MedDRA content is licensed, and a term or code that I invented would be a fabricated value inside a regulatory file.

What I did instead:

- Kept the reporter's verbatim terms and flagged them as uncoded in `icsr.xml` (null flavour with original text).
- Left every LLT and PT code as [DATA NEEDED: MedDRA release and coded PT for "acute liver failure" and "nausea"].

If you have a MedDRA licence, set the dictionary path in `pharmaskills.toml` and I will rebuild so the tool codes exact matches. The coded terms will still need review by your coder.

## Provenance

- Skill: pharmaskills docs banner 0.3.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
