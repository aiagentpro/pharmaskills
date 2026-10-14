# signal-detection worked example

Disproportionality screening of metformin and LACTIC ACIDOSIS in FAERS.

- Source: openFDA `drug/event` endpoint (https://api.fda.gov/drug/event.json), counts retrieved
  once on 2026-10-14 with `pharmaskills connectors openfda search metformin --param
  endpoint=event --param "event=lactic acidosis" --json`; openFDA data last updated 2026-07-30.
  The trimmed response is committed at
  `skills/signal-detection/evals/fixtures/openfda_2x2_metformin_lactic_acidosis.json`, so evals
  and this example never need the network. The single event term is a MedDRA preferred term
  as indexed by FAERS and was supplied by the user; no dictionary content is committed.
- `disproportionality.json`, `handcheck_disproportionality.json` and
  `zero_cell_disproportionality.json` were produced by `pharmaskills stats disproportionality`.
- Hand check (`fixtures/synthetic_2x2_handcheck.csv`, a=20 b=80 c=100 d=9800, N=10000):
  PRR = (20/100)/(100/9900) = 19.800; ROR = 20*9800/(80*100) = 24.500; expected count
  E = 100*120/10000 = 1.2; IC = log2(20.5/1.7) = 3.592. The tool agrees to 3 decimals.
- Zero cell (`fixtures/synthetic_2x2_zero_cell.csv`, a=3 b=0 c=40 d=5000): 0.5 added to every
  cell and flagged.
- `signal_report.md` and `counts.csv` are the deliverables; `refusal_*.md` are responses to the
  adversarial prompts.
