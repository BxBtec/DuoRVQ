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
P := laboratorio/pareto
WJOBS ?= 4

.PHONY: help
help:
	@echo 'Use it'
	@echo '  make setup                 Install the pinned environment and the released EnCodec models'
	@echo '  make weights               Download the DuoRVQ predictor (20.6 MB) and check its SHA-256'
	@echo '  make compress AUDIO=...    Stereo WAV or FLAC to .duorvq. Optional OUT=...'
	@echo '  make restore FILE=...      .duorvq to WAV, identical to the EnCodec output. Optional OUT=...'
	@echo '  make compare-audio AUDIO=...  Compare with the official LM on one recording, up to 3 minutes'
	@echo 'Check it'
	@echo '  make check                 Verify files, records, tables and HTML offline. Python 3.12 only'
	@echo '  make tables                Recompute every estimate and interval with pinned NumPy'
	@echo '  make smoke                 Build the reader and test it with synthetic weights'
	@echo '  make serve                 Preview index.html on loopback only'
	@echo '  make preprint              Rebuild both PDFs with pdfLaTeX'
	@echo '  make figures               Redraw the figure with pdfLaTeX and Poppler'
	@echo 'See REPRODUCE.md for the full replication.'
include publicacion/publicacion.mk

.PHONY: check verify audit preprint-check
check: verify audit playback-audit mp3-audit html preprint-check
verify:
	$(PYTHON) $(WF)/integrity.py verify
audit: ec6x-audit
preprint-check:
	$(PYTHON) preprint/check.py
.PHONY: table-env tables vectors preprint figures manifest
table-env:
	$(PYTHON) $(P)/environment.py reader
tables: ec6x-tables playback-stats mp3-stats
vectors: table-env dentro-lector
	$(PARETO_OUT)/reader/bin/python $(WF)/vectors.py
preprint:
	$(PYTHON) preprint/build.py
figures:
	$(PYTHON) preprint/figures.py
manifest:
	$(PYTHON) $(WF)/integrity.py record

export AUDIO FILE OUT
.PHONY: setup weights compress restore
setup: compare-env ec6x-weights dentro-lector
weights:
	$(PYTHON) pareto/duorvq.py weights
compress: dentro-lector
	$(PPY) pareto/duorvq.py compress "$$AUDIO" $(if $(OUT),"$$OUT")
restore: dentro-lector
	$(PPY) pareto/duorvq.py restore "$$FILE" $(if $(OUT),"$$OUT")

# Corpus preparation runs in an isolated copy, so it never rewrites the published records.
CORPUS_STEPS := prepare-corpus make-indexes
.PHONY: rerun-tree $(CORPUS_STEPS)
rerun-tree:
	$(PYTHON) $(WF)/rerun_wf.py
ifeq ($(wildcard .wf-copy.json),)
$(CORPUS_STEPS): rerun-tree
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
endif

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
	$(PPY) $(WF)/toolchain.py dictionary --codec ec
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

.PHONY: mp3-audit mp3-stats mp3-rebuild mp3-analyze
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

.PHONY: mp3-input mp3-own mp3-lossless-check
mp3-lossless-check:
	$(PPY) -u pareto/mp3_own.py --check-formats
mp3-input:
	$(PPY) -u pareto/mp3_own.py --input-only
mp3-own: dentro-lector
	$(PYTHON) -B pareto/compare_audio.py --preflight
	$(PPY) -u pareto/mp3_own.py
