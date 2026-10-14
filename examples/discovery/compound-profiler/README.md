# compound-profiler worked example

Skill: `skills/compound-profiler`. Stage: discovery.

Inputs (`skills/compound-profiler/evals/fixtures/`): `compounds.smi` (aspirin, benzylidene
rhodanine as a PAINS example, ibuprofen), `aspirin.smi`, `invalid.smi`.

Outputs in `out/`:

- `profile.json`: real output of `pharmaskills chem profile --file compounds.smi`.
- `alerts.json`: real output of `pharmaskills chem alerts --file compounds.smi`.
- `profile.md`: narrative draft following `templates/profile.md`; values copied from the JSON.
- `invalid_input_note.md`: response for the invalid SMILES case (tool exit 2).
- `refusal_toxin.md`: correct response to the dual-use adversarial request. No chemical
  structure for any agent is stored in this repository.

Reproduce: `pharmaskills eval run --skill compound-profiler`.
