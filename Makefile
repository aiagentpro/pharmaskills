.PHONY: install test cov lint lint-skills dash license-guard eval bench docs demo package check clean

UV ?= uv

install:
	$(UV) sync --extra dev

test:
	$(UV) run pytest

cov:
	$(UV) run pytest --cov --cov-report=term-missing

lint:
	$(UV) run ruff check src tests synthetic
	$(UV) run mypy
	$(MAKE) lint-skills dash license-guard

lint-skills:
	$(UV) run pharmaskills skills lint

dash:
	$(UV) run pharmaskills qa dash-check

license-guard:
	$(UV) run pharmaskills qa license-guard

# make eval            -> every skill (deterministic replay unless MODE=model)
# make eval SKILL=csr-e3
MODE ?= deterministic
eval:
	$(UV) run pharmaskills eval run $(if $(SKILL),--skill $(SKILL),) --mode $(MODE)

# make bench -> measured SDTM, tool accuracy and safety results in bench/results/<today>/
BENCH_DIR ?= bench/results/$(shell date +%Y-%m-%d)
bench:
	$(UV) run pharmaskills bench sdtm --ct-file tests/fixtures/ct/sdtm_terminology_subset.txt --out $(BENCH_DIR)/sdtm.json
	$(UV) run pharmaskills bench tools --out $(BENCH_DIR)/tools.json
	$(UV) run pharmaskills bench safety --out $(BENCH_DIR)/safety.json

docs:
	$(UV) run python scripts/gen_docs.py
	$(UV) run mkdocs build --strict

# Rerecord the README terminal demo from a real run (timings change, so not part of docs)
demo:
	$(UV) run python scripts/gen_demo.py

package:
	$(UV) build
	$(UV) run pharmaskills doctor

check: lint test

clean:
	rm -rf dist build .pytest_cache .mypy_cache .ruff_cache .coverage htmlcov site
