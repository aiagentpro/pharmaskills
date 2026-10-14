# CAPA row fields

| Column | Rule |
| --- | --- |
| `capa_id` | Short unique id within the record, for example CAPA-1 |
| `action` | Specific, verifiable change; not "retrain" alone without the reason and the content |
| `type` | corrective (fixes this event) or preventive (prevents recurrence elsewhere) |
| `owner` | Role or function; `[OWNER: <role>]` when the person is not yet assigned |
| `due_date` | `YYYY-MM-DD`, or a placeholder such as `[DATA NEEDED: date agreed with QA]` |
| `effectiveness_check` | Metric, sample, time window and success criterion |

Effectiveness check patterns: recurrence count of the same deviation category over a stated
period; audit of a number of batch records for the changed step; trend of a process capability
or in-process result after the change; observation of the task by a qualified trainer. A check
of "training completed" measures delivery, not effectiveness.
