# Translations

The PharmaSkills README is available in English, Simplified Chinese, Japanese, Korean, Spanish,
Brazilian Portuguese, German and French. English (`README.md`) is the source of truth. The
translations cover the same core sections (what PharmaSkills is, the ecosystem, what you can do
with it, install, trust and guardrails, links) and say at the top that they may lag. The Chinese
and Japanese READMEs also carry the generated skill catalogue and benchmark tables.

## Updating a translation

1. Change `README.md` first. When you change the ecosystem, the numbers strip, the status line or
   a command, open an issue labelled `translation` so translators can follow.
2. Keep commands, flags, file names, skill ids, tool names and numbers exactly as in English.
   Translate the prose only. The numbers strip is checked by `tests/unit/test_repo_metadata.py`
   against the measured skill, command and tool counts.
3. Keep the language bar identical in every README.
4. Use plain hyphens: the dash check rejects em and en dashes in every language.
5. Ask a native speaker to review. A pull request that changes a translation needs one review
   from someone who reads that language. Pharma terms follow the local regulator's usage (for
   example PMDA, NMPA, MFDS, AEMPS, ANVISA, BfArM, ANSM).

## Adding a language

Copy the newest translation, name it `README.<code>.md` with a BCP 47 code (for example
`README.it.md` or `README.zh-TW.md`), translate it, add it to the language bar of every README
and to `READMES` in `tests/unit/test_repo_metadata.py`. The documentation site is English for
now; translated guides are welcome under `docs/<code>/` once a maintainer for that language
volunteers.
