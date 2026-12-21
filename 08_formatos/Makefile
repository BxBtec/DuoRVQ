SHELL := /bin/sh
PYTHON ?= python3.12
PARETO_OUT ?= ../salidas/pareto
override PARETO_OUT := $(abspath $(PARETO_OUT))
export PARETO_OUT
export PYTHONDONTWRITEBYTECODE := 1
export PYTHONPATH := $(abspath ../publicacion/codigo)
PY := $(PARETO_OUT)/venv/bin/python
TF := $(PARETO_OUT)/tf/bin/python
STAGE := $(PARETO_OUT)/within/ss-format/08_formatos
JOBS ?= 4

# Default has no access to audio and cannot update frozen observations.
.PHONY: verify stage pilot
verify:
	$(PYTHON) -B ../pareto/mp3_sources.py
	$(PYTHON) -B ../pareto/mp3_pilot.py

stage: verify
	mkdir -p "$(STAGE)/resultados"
	cp ./*.py plan.md "$(STAGE)/"
	$(PYTHON) -B -c "import sys; sys.path.insert(0,sys.argv[1]); import base; from pathlib import Path; assert len(base.roster())==20 and base.TABLES.resolve()!=Path('resultados').resolve()" "$(STAGE)"

# Optional full pilot. Requires the original private WF1 models and inputs.
pilot: stage
	$(TF) -u "$(STAGE)/preparar.py" $(JOBS)
	$(PY) -u "$(STAGE)/entrenar.py"
	$(PY) -u "$(STAGE)/medir.py" $(JOBS)
	$(PY) -u "$(STAGE)/resumen.py"
	$(TF) -u "$(STAGE)/control.py"
	$(PY) -u "$(STAGE)/verificar.py"
	cmp resultados/fuentes.csv "$(STAGE)/resultados/fuentes.csv"
	cmp resultados/control.csv "$(STAGE)/resultados/control.csv"
