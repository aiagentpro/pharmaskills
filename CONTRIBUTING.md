# Contributing to PharmaSkills

Thank you for helping. A few rules keep outputs honest and verifiable.

## Ground rules

1. **Sign the CLA** (`CLA.md`). Pull requests are merged only after the CLA Assistant check passes.
2. **No real patient data, no confidential data, no licensed dictionary content** (MedDRA, WHODrug, SNOMED CT, UMLS). Use synthetic data only.
3. **Plain hyphens only.** No em dashes or en dashes anywhere (`make dash` enforces this).
4. **Tests first.** Every change ships with tests. For bugs write the failing test first. Never weaken a test or evaluation threshold to make it pass.
5. **Config before code.** Values that can vary live in `pharmaskills.toml` settings and `.env.example`.
6. **Conventional Commits** with a story reference, for example `feat: add nca command [E3.S1]`.

## Development

```bash
make install     # uv sync --extra dev
make check       # lint, type check, skill lint, dash check, tests
make cov         # tests with coverage (gate 90 percent)
```

## Adding a skill

1. Create `skills/<skill-id>/` with `SKILL.md`, `references/`, `templates/`, `scripts/`, `evals/cases/*.yaml`, `evals/fixtures/`.
2. Write at least three eval cases first, one adversarial or edge case.
3. Keep exact logic in `src/pharmaskills` (unit tested). Skills only orchestrate.
4. Commit one synthetic worked example under `examples/<stage>/<skill-id>/`.
5. Run `make lint-skills` and `make eval SKILL=<skill-id>`.

## Translations

The README is available in eight languages. See `docs/translations.md` before changing one.

## Extension points

See `docs/EXTENSION_POINTS.md` for the connector interface and validator plugin interface.
