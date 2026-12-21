SHELL := /bin/sh
PYTHON ?= python3.12
export PYTHONDONTWRITEBYTECODE := 1
export PYTHONOPTIMIZE := 0
ifeq ($(shell uname -s),Darwin)
export CPLUS_INCLUDE_PATH ?= $(shell xcrun --sdk macosx --show-sdk-path)/usr/include/c++/v1
endif
PARETO_OUT ?= salidas/pareto
export PARETO_OUT
PPY := $(PARETO_OUT)/venv/bin/python
TFPY := $(PARETO_OUT)/tf/bin/python
P := laboratorio/pareto
WJOBS ?= 4

.PHONY: help verify table-env tables quickstart own check-weights check-audio
help:
	@echo 'make check             Verify DuoRVQ evidence and HTML offline using Python 3.12'
	@echo 'make smoke             Test pooled coding with generated weights and indices'
	@echo 'make serve             Preview index.html on loopback only'
	@echo 'make playback-status   Inspect a local follow-up run without starting it'
	@echo 'make playback-stats    Regenerate playback intervals and cross-check the decision'
	@echo 'make mp3-stats         Recalculate the P2 source-format comparison and SS pilot'
	@echo 'make mp3-rebuild       Rebuild the paired tables from raw measurement records'
	@echo 'make mp3-input         Test source conversion on generated or supplied WAV/FLAC'
	@echo 'make mp3-own           Run that check through both systems with verified weights'
	@echo 'make mp3-status        Inspect a P2 replay on authorized recordings'
	@echo 'make playback-analyze  Analyze a complete local export separately from the study'
	@echo 'make compare-audio     Verify a WAV/FLAC or generated signal with the frozen bundle'
	@echo 'make verify            Check packaged files without downloads'
	@echo 'make audit             Verify the protocol, fitting and measurement records offline'
	@echo 'make ec6x-audit        Check the separate EC6X comparison with Meta'
	@echo 'make ec6x-tables       Recalculate its estimates and intervals offline with NumPy'
	@echo 'make vectors           Test both decoders with synthetic integer weights'
	@echo 'make tables            Recompute statistical tables from raw measurements'
	@echo 'make paper             Rebuild the manuscript with pdfLaTeX and Python'
	@echo 'make figures           Regenerate the separate vector figures with Poppler'
	@echo 'make journal           Rebuild the two-column article and supplement'
	@echo 'make quickstart        Set up the codecs and run a paired short CPU test'
	@echo 'make own AUDIO=...     Use a stereo WAV or FLAC in prepared environments'
	@echo 'make status            Inspect local progress without starting a job'
	@echo 'make rerun-tree        Create a separate working copy for a full evaluation'
	@echo 'make compare-run       Compare regenerated inputs and fitted weights after fit-models'
	@echo 'See README.md and REPRODUCE.md for access terms and full replication.'
include publicacion/publicacion.mk

verify:
	$(PYTHON) $(WF)/integrity.py verify
.PHONY: audit
audit: verify
	$(PYTHON) $(WF)/audit_wf.py
	$(PYTHON) $(WF)/ec6x_audit.py --negative-tests
table-env:
	$(PYTHON) $(P)/environment.py reader
.PHONY: vectors
vectors: table-env dentro-lector
	$(PARETO_OUT)/reader/bin/python $(WF)/vectors.py
tables: table-env playback-stats mp3-stats
	$(PARETO_OUT)/reader/bin/python $(WF)/stats_test.py
	$(PARETO_OUT)/reader/bin/python $(WF)/prior_wf.py
	$(PARETO_OUT)/reader/bin/python -u $(WF)/analysis.py --output $(WOUT)/recomputed
	$(PYTHON) $(WF)/integrity.py tables
	$(PARETO_OUT)/reader/bin/python -u $(WF)/independent_stats.py --tables $(WOUT)/recomputed
	$(PARETO_OUT)/reader/bin/python $(WF)/ec6x_stats.py
	$(PARETO_OUT)/reader/bin/python $(WF)/ec6x_crosscheck.py
.PHONY: paper journal figures
figures:
	$(PYTHON) $(WF)/drawings_wf.py --dest $(WOUT)/typeset --check
paper:
	$(PYTHON) $(WF)/manuscript.py --dest $(WOUT)/typeset --check
	$(PYTHON) $(WF)/supplement.py --dest $(WOUT)/typeset --check
journal:
	$(PYTHON) $(WF)/journal_wf.py --dest $(WOUT)/typeset --check
quickstart:
	$(MAKE) dentro-inicio
own:
	$(MAKE) dentro-propio
check-weights:
	$(MAKE) dentro-huellas
.PHONY: pipeline-check
pipeline-check:
	$(MAKE) dentro-prueba-flujo
check-audio: dentro-lector
	$(PPY) -u $(WF)/own.py verify --work "$(TRIAL)"
.PHONY: status rerun-tree compare-run
compare-run:
	$(PYTHON) $(WF)/replay_wf.py --fits
status:
	$(MAKE) dentro-estado
rerun-tree:
	$(PYTHON) $(WF)/rerun_wf.py
FULL_STEPS := prepare-corpus make-indexes fit-models validate-models run-archives measure-cpu results
.PHONY: $(FULL_STEPS)
ifeq ($(wildcard .wf-copy.json),)
$(FULL_STEPS): rerun-tree
	$(MAKE) -C $(WOUT)/rerun PARETO_OUT=../.. $@
else
prepare-corpus:
	mkdir -p $(WOUT)/meta
	test -f $(WOUT)/meta/checked.csv || cp publicacion/resultados/external/checked.csv $(WOUT)/meta/
	$(MAKE) dentro-ediciones
	$(PPY) -u $(P)/corpus.py
	$(PPY) -u $(WF)/jamendo.py earlier
	$(PPY) -u $(P)/audit.py --acoustic
	$(PPY) -u $(WF)/cohort.py historical
	$(MAKE) dentro-replica
	$(MAKE) dentro-fuentes WJOBS=3
	$(MAKE) dentro-dobles WJOBS=3
	$(MAKE) dentro-detalle-ediciones
	$(MAKE) dentro-panel OPTS=external
	$(MAKE) dentro-transfer-fuentes WJOBS=2
	$(MAKE) dentro-transfer-panel
	$(MAKE) dentro-cercanos OPTS=--transfer
make-indexes:
	$(MAKE) dentro-indices WPANEL=fit
	$(MAKE) dentro-indices WPANEL=historical
	$(MAKE) dentro-indices WPANEL=replica
	$(MAKE) dentro-indices WPANEL=external
	$(MAKE) dentro-indices WPANEL=transfer
fit-models:
	$(PPY) $(WF)/toolchain.py record
	$(MAKE) dentro-fijar-ajuste
	$(MAKE) dentro-entrenar
	$(MAKE) dentro-auditar-ajuste
validate-models:
	$(MAKE) dentro-prueba-lector OPTS="--report publicacion/resultados/conformance.csv"
	$(MAKE) dentro-independiente
	$(MAKE) dentro-grafos
run-archives:
	$(MAKE) dentro-auditoria OPTS=--models
	$(MAKE) dentro-cerrar OPTS=--record
	$(MAKE) dentro-verificar
	$(MAKE) dentro-medir
	$(MAKE) dentro-revisar
measure-cpu:
	$(MAKE) dentro-cpu
	$(MAKE) dentro-revisar-cpu
results:
	$(MAKE) dentro-auditoria
	$(MAKE) dentro-tablas
	$(MAKE) dentro-estadistica-independiente
endif

# EC6X is a separate, fixed-system validation. Never retrain either arm during tables.
.PHONY: ec6x-audit ec6x-tables ec6x-weights ec6x-recipes ec6x-fit ec6x-lm ec6x-archives ec6x-status
ec6x-audit:
	$(PYTHON) $(WF)/ec6x_audit.py --negative-tests
ec6x-tables: table-env
	$(PARETO_OUT)/reader/bin/python $(WF)/ec6x_stats.py
	$(PARETO_OUT)/reader/bin/python $(WF)/ec6x_crosscheck.py
ec6x-recipes:
	$(PYTHON) $(WF)/ec6x_replay.py recipes
ec6x-weights:
	$(PPY) $(WF)/ec6x_replay.py weights
ec6x-fit:
	$(PPY) -u $(WF)/ec6x_replay.py fit
ec6x-lm:
	$(PPY) -u $(WF)/ec6x_replay.py lm --jobs $(WJOBS) $(OPTS)
ec6x-archives: dentro-lector
	$(PPY) -u $(WF)/ec6x_replay.py ec6x --jobs $(WJOBS) $(OPTS)
ec6x-status:
	$(PYTHON) $(WF)/ec6x_status.py

# P1. EC6X end-to-end playback uses the same output root as the frozen archive replay.
.PHONY: playback-prepare playback-preflight playback-measure playback-status playback-export
playback-prepare:
	$(PPY) -u pareto/benchmark.py prepare
playback-preflight: dentro-lector
	$(PPY) -u pareto/benchmark.py preflight
playback-measure: dentro-lector
	$(PPY) -u pareto/benchmark.py measure
playback-status:
	$(PYTHON) pareto/benchmark.py status
playback-export:
	$(PYTHON) pareto/benchmark.py export

.PHONY: playback-audit playback-stats playback-analyze compare-env compare-audio
playback-audit: report
	$(PYTHON) pareto/test_study.py
playback-stats: table-env
	$(PARETO_OUT)/reader/bin/python pareto/study.py stats
	$(PARETO_OUT)/reader/bin/python pareto/crosscheck.py
playback-analyze: table-env
	$(PARETO_OUT)/reader/bin/python pareto/study.py analyze
	$(PARETO_OUT)/reader/bin/python pareto/crosscheck.py $(WOUT)/pareto3/export
	$(PYTHON) pareto/render.py --local
compare-env:
	$(PYTHON) $(P)/environment.py venv
compare-audio: dentro-lector
	$(PYTHON) pareto/compare_audio.py --preflight
	$(PPY) -u pareto/compare_audio.py

.PHONY: smoke
smoke: table-env dentro-lector
	$(PARETO_OUT)/reader/bin/python pareto/smoke.py

PORT ?= 8764
.PHONY: html report serve dev-build prod-build refresh-front refresh-back
html:
	$(PYTHON) pareto/render.py
report:
	$(PYTHON) pareto/study.py audit
serve:
	$(PYTHON) pareto/serve.py --port $(PORT)
refresh-front:
	$(PYTHON) pareto/render.py --dest index.html
refresh-back: report mp3-audit
dev-build: refresh-front serve
prod-build: html serve

.PHONY: check
check: audit playback-audit mp3-audit html

# P2 uses a separate working directory. The P1 measurements never change.
.PHONY: mp3-sources mp3-measure mp3-status mp3-export mp3-clock mp3-clock-export
mp3-sources:
	$(PPY) -u pareto/mp3_measure.py source-test
mp3-measure: dentro-lector
	$(PPY) -u pareto/mp3_measure.py measure --jobs $(WJOBS)
mp3-status:
	$(PPY) -u pareto/mp3_measure.py status
	$(PYTHON) -u pareto/mp3_clock.py status
mp3-export:
	$(PPY) -u pareto/mp3_measure.py export
mp3-clock: dentro-lector
	$(PPY) -u pareto/mp3_clock.py measure
mp3-clock-export:
	$(PPY) -u pareto/mp3_clock.py export

.PHONY: mp3-audit mp3-stats mp3-rebuild mp3-analyze mp3-probe ss-format
mp3-audit:
	$(PYTHON) -B pareto/mp3_stats.py audit
	$(PYTHON) -B pareto/mp3_tests.py
	$(PYTHON) -B pareto/mp3_snapshot.py
mp3-stats: table-env
	$(PARETO_OUT)/reader/bin/python pareto/mp3_stats.py stats
	$(PARETO_OUT)/reader/bin/python pareto/mp3_crosscheck.py
mp3-rebuild: table-env
	$(PARETO_OUT)/reader/bin/python pareto/mp3_snapshot.py --generate
mp3-analyze: table-env
	$(PARETO_OUT)/reader/bin/python pareto/mp3_stats.py analyze
	$(PARETO_OUT)/reader/bin/python pareto/mp3_crosscheck.py $(WOUT)/mp3-duo/export
mp3-probe:
	$(PYTHON) -B pareto/mp3_sources.py --probe
ss-format: dentro-lector
	$(MAKE) -C 08_formatos PARETO_OUT="$(abspath $(PARETO_OUT))" JOBS="$(WJOBS)" pilot

.PHONY: mp3-input mp3-own mp3-lossless-check
mp3-lossless-check:
	$(PPY) -u pareto/mp3_own.py --check-formats
mp3-input:
	$(PPY) -u pareto/mp3_own.py --input-only
mp3-own: dentro-lector
	$(PYTHON) -B pareto/compare_audio.py --preflight
	$(PPY) -u pareto/mp3_own.py
