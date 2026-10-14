# AI system add-ons

Cite by name: FDA-EMA guiding principles of good AI practice in drug development (January
2026) and, for GMP, the EU draft Annex 22 on AI (consultation draft; verify current status).
The skill does not quote principle numbers; flag any number you cannot verify.

| Control | What the pack must contain |
| --- | --- |
| Model version control and model change control | Inventory of model identifiers, prompts, skills, retrieval sources and tool configuration; a change procedure with impact assessment and regression testing; the version recorded in each output (run manifest) |
| Data governance | Provenance and relevance of configuration, grounding and test data; separation of test and operational data; access control; no personal data without a lawful basis |
| Performance monitoring | Acceptance criteria and metrics on a representative test set, drift and failure triggers, a review frequency, response actions |
| Human oversight | Qualified review and approval of outputs feeding GxP decisions, no autonomous GxP action, documented intended use and known limits |
| Explainability and traceability | Outputs carry sources or tool outputs so a reviewer can verify them |

Model change control matters most: a provider can retire or silently update a hosted model.
Pin versions where possible and re-run the acceptance test set after every change.
