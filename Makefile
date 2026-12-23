YEAR ?= 2022
PY ?= uv run python
RUFF ?= uv run ruff

.PHONY: sync data harvest parse parse-2005 parse-2000 validate lint verify check data-summary historical raw-verify raw-archive \
	infer link test

sync:
	uv sync --frozen --group dev --group infer

data:
	$(PY) -m local_elections_haryana.parse.to_parquet
	$(PY) -m local_elections_haryana.build.fetch_log
	$(MAKE) historical data-summary

historical:
	$(PY) -m local_elections_haryana.build.build_release

harvest:
	$(PY) -m local_elections_haryana.acquire.harvest --year $(YEAR)

parse:
	$(PY) -m local_elections_haryana.parse.parse --year $(YEAR)

parse-2005:
	$(PY) -m local_elections_haryana.parse.parse_2005

parse-2000:
	$(PY) -m local_elections_haryana.parse.parse_2000

validate:
	$(PY) -m local_elections_haryana.build.validate --year $(YEAR)

lint:
	$(RUFF) check .
	$(RUFF) format --check .

verify:
	$(PY) -m local_elections_haryana.build.release verify
	$(PY) -m local_elections_haryana.build.fetch_log --check

data-summary:
	$(PY) -m local_elections_haryana.build.release summary

test:
	uv run --frozen python -m pytest -q

check: lint test verify

raw-verify:
	$(PY) -m local_elections_haryana.acquire.raw_archive verify

raw-archive:
	$(PY) -m local_elections_haryana.acquire.raw_archive pack $(if $(OUT),--out $(OUT),)

infer:
	$(PY) -m local_elections_haryana.infer.kruti_names
	$(PY) -m local_elections_haryana.infer.winner_sex

link:
	$(PY) -m local_elections_haryana.linkage.gp_links

.PHONY: year-first
OUT ?= dist/year-first
year-first:
	python3 -m local_elections.tools.export_state_catalog "$(OUT)" .
