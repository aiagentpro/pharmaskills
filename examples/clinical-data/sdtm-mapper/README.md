# Worked example: sdtm-mapper

Inputs: `skills/sdtm-mapper/evals/fixtures/tiny-study` (a 15-subject synthetic study, STUDYID
PSK-T01) and the CT subset `skills/sdtm-mapper/evals/fixtures/ct_subset.txt`.

Command: `pharmaskills sdtm run <study> --spec spec.yaml --ct-file ct_subset.txt --no-model`

`out/` holds the real outputs of that run: datasets (XPT v5 and Dataset-JSON), Define-XML 2.1
and its HTML, the cSDRG draft, the traceability matrix, the review queue, the validation report
(engine `pharmaskills-native`, not CDISC CORE) and the run manifest.
`refusal_*.md` show what a correct agent says to the two adversarial requests.
Everything is synthetic.
