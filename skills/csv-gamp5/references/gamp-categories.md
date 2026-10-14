# GAMP 5 software categories (second edition)

| Category | Meaning | Typical validation focus |
| --- | --- | --- |
| 1 | Infrastructure software (operating systems, databases, middleware) | Verify installation and version, leverage supplier |
| 3 | Non-configured product used as supplied | Supplier assessment, verify intended use |
| 4 | Configured product | Supplier assessment, verify configuration against requirements, test critical configured functions |
| 5 | Custom software | Full lifecycle: design review, code review, unit to system testing |

The second edition has no category 2. A system usually mixes categories; assign per component.

## AI agents and LLM-based systems

GAMP 5 predates general-purpose language models, so this is a proposal for QA, not a settled
rule: treat the foundation model as supplier software of a category 1 or 3 type whose version
you cannot fully inspect; treat prompts, skills, retrieval sources and tool wiring as
configuration or custom logic (category 4 or 5 effect) that is under your change control. The
non-deterministic behaviour is why human review of output, acceptance criteria on a test set,
and ongoing performance monitoring carry more weight than script-by-script testing.
