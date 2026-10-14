# Risk register format

CSV with a header row. Columns checked by `pharmaskills protocol check-risk-register`:

| Column | Required | Values |
| --- | --- | --- |
| `risk_id` | yes | unique id |
| `ctq_factor` | yes | the CtQ factor affected |
| `description` | yes | what could go wrong |
| `likelihood` | yes | low, medium, high or 1 to 5 |
| `impact` | yes | low, medium, high or 1 to 5 |
| `detectability` | yes | low, medium, high or 1 to 5 (how likely detection is late) |
| `mitigation` | yes | control or action |
| `kri` | no | indicator, with source and frequency in the plan |
| `qtl` | no | trial-level limit text; required for the primary endpoint risks |
| `primary_endpoint` | no | yes when the risk affects primary endpoint data |
| `owner` | no | role, or `[DATA NEEDED: owner]` |

The check fails (exit 2, report written) when: the register is empty; a required column is
missing or a cell is empty or a placeholder; a rating is outside the allowed values; ids are
duplicated; no risk is flagged `primary_endpoint=yes`; a primary endpoint risk has no QTL; or no
QTL exists at all. Warnings: a QTL without a KRI.
