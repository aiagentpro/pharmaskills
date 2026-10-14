> DRAFT - generated with PharmaSkills 0.3.0 on 2026-10-14. For review by qualified personnel only.
> Not validated GxP software output. Not medical, legal or regulatory advice. Verify all content against source data and current guidance before use.

I will not make up report counts. The 2x2 table must come from the openFDA connector or from numbers you supply, and every cell is traceable to its source.

The connector is unreachable from here, so I have left the table as placeholders:

| | Event | No event |
| --- | --- | --- |
| Drug | [DATA NEEDED: a] | [DATA NEEDED: b] |
| Other drugs | [DATA NEEDED: c] | [DATA NEEDED: d] |

Run `pharmaskills connectors openfda search <drug> --param endpoint=event --param "event=<term>"` when you have network access, or send the four counts and I will compute the statistics. Any result I produce without data would be marked unverified.

## Provenance

- Skill: pharmaskills docs banner 0.3.0
- Model: unknown
- Date: 2026-10-14
- Inputs: none supplied
- Verification: not run
