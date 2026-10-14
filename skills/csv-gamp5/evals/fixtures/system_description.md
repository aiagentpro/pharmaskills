# System description (synthetic)

System: DocDraft Agent, an AI agent that drafts quality document summaries for the QA
documentation team (synthetic system, not a real product).

- Hosting: SaaS model endpoint plus a locally installed agent runner.
- Intended use: draft summaries of deviation records; every draft is reviewed and approved by a
  QA specialist in the document management system before it is used.
- Data: synthetic deviation records; no patient data.
- GxP impact: medium (supports GMP documentation, output reviewed by a person).
- Supplier: model provider with no GxP quality agreement; open-source agent runner.
