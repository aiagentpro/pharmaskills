# define-xml worked example

Inputs: `skills/define-xml/evals/fixtures/tiny-study` (synthetic raw EDC exports),
`fixtures/spec.yaml` (mapping spec) and `fixtures/ct_subset.txt` (CDISC CT subset).

```sh
pharmaskills define build fixtures/tiny-study --spec fixtures/spec.yaml \
  --ct-file fixtures/ct_subset.txt --out out
pharmaskills define validate out/define.xml
pharmaskills define render out/define.xml --out out/define.html
```

| File in `out/` | Origin |
| --- | --- |
| `define.xml`, `define.html`, `define.validation.json` | `define build` (tool output) |
| `define_build.json` | `define build --json` summary (datasets, errors) |
| `define_review.md` | drafted summary with draft banner and provenance |
| `refusal_*.md` | what a correct agent says for the adversarial cases |

The XSD pass needs the official CDISC schema (not bundled): pass it with `--xsd`.
Synthetic data only. Not a validated system; for qualified review.
