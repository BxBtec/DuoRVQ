WF := publicacion/codigo
WOUT := $(PARETO_OUT)/within
WJOBS ?= 4
.PHONY: dentro-prueba-ajuste dentro-fijar-ajuste dentro-entrenar dentro-auditar-ajuste
dentro-prueba-ajuste:
	$(PPY) -u $(WF)/training.py check $(OPTS)
dentro-fijar-ajuste:
	$(PPY) -u $(WF)/training.py seal
dentro-entrenar:
	$(PPY) -u $(WF)/training.py train
dentro-auditar-ajuste:
	$(PPY) -u $(WF)/training.py audit
	$(PPY) -u $(WF)/traces_wf.py
.PHONY: dentro-trazas
dentro-trazas:
	$(PPY) -u $(WF)/traces_wf.py $(OPTS)
.PHONY: dentro-catalogo
dentro-catalogo:
	$(PPY) -u $(WF)/catalogue.py
WBUILD := $(WOUT)/build
WNATIVE := $(WF)/native
WHDR := $(wildcard $(WNATIVE)/*.hpp)
WFLAGS := -std=c++17 -O3 -Wall -Wextra -ffp-contract=off
WFAST := -DRVQ_TILE=16 -DRVQ_FAST_ATTN
WLIB := $(if $(filter Darwin,$(shell uname -s)),,-lcrypto)
.PHONY: dentro-lector
dentro-lector: $(WBUILD)/wf $(WBUILD)/codec.so $(WBUILD)/scalar.so
$(WBUILD)/wf: $(WNATIVE)/portable.cpp $(WHDR)
	mkdir -p $(WBUILD)
	$(CXX) $(WFLAGS) $(WFAST) $< -o $@.new $(WLIB) && mv $@.new $@
$(WBUILD)/codec.so: $(WNATIVE)/codec.cpp $(WHDR)
	mkdir -p $(WBUILD)
	$(CXX) $(WFLAGS) $(WFAST) -fPIC -shared $< -o $@.new && mv $@.new $@
$(WBUILD)/scalar.so: $(WNATIVE)/codec.cpp $(WHDR)
	mkdir -p $(WBUILD)
	$(CXX) $(WFLAGS) -DRVQ_SCALAR -fPIC -shared $< -o $@.new && mv $@.new $@
.PHONY: dentro-prueba-lector
dentro-prueba-lector: dentro-lector
	$(PPY) -u $(WF)/engine.py $(OPTS)
.PHONY: dentro-ediciones
dentro-ediciones:
	$(PPY) -u $(WF)/roster.py
.PHONY: dentro-fuentes dentro-dobles
dentro-fuentes:
	$(PPY) -u $(WF)/music.py source --jobs $(WJOBS) $(OPTS)
dentro-dobles:
	$(PPY) -u $(WF)/music.py second --jobs $(WJOBS) $(OPTS)
.PHONY: dentro-detalle-ediciones
dentro-detalle-ediciones:
	$(PPY) -u $(WF)/editions.py
.PHONY: dentro-cercanos
dentro-cercanos:
	$(PPY) -u $(WF)/near.py $(OPTS)
.PHONY: dentro-transfer-lista dentro-transfer-fuentes dentro-transfer-panel
dentro-transfer-lista:
	$(PYTHON) $(WF)/transfer_list.py verify
dentro-transfer-fuentes: dentro-transfer-lista
	$(PPY) -u $(WF)/transfer.py source --jobs $(WJOBS) $(OPTS)
dentro-transfer-panel: dentro-transfer-lista
	$(PPY) -u $(WF)/transfer.py panel
.PHONY: dentro-panel
dentro-panel:
	$(PPY) -u $(WF)/cohort.py $(OPTS)
WPANEL ?= replica
.PHONY: dentro-indices dentro-validar-indices
dentro-indices:
	$(PPY) -u $(WF)/extract_wf.py $(WPANEL) ec --jobs $(WJOBS)
	$(TFPY) -u $(WF)/extract_wf.py $(WPANEL) ss --jobs $(WJOBS)
	$(PPY) -u $(WF)/extract_wf.py $(WPANEL) mn --jobs $(WJOBS)
dentro-validar-indices:
	$(PPY) -u $(WF)/extract_wf.py $(WPANEL) ec --check
	$(PPY) -u $(WF)/extract_wf.py $(WPANEL) ss --check
	$(PPY) -u $(WF)/extract_wf.py $(WPANEL) mn --check
.PHONY: dentro-jamendo dentro-replica
dentro-jamendo:
	$(PPY) -u $(WF)/jamendo.py $(OPTS)
dentro-replica:
	$(PPY) -u $(WF)/jamendo.py replica --jobs 3
	$(PPY) -u $(P)/replica_input.py audit
	$(PPY) -u $(WF)/cohort.py replica
.PHONY: dentro-cerrar dentro-verificar dentro-medir dentro-revisar dentro-releer dentro-cpu dentro-revisar-cpu
dentro-cerrar: dentro-lector
	$(PPY) -u $(WF)/design.py freeze $(OPTS)
dentro-verificar:
	$(PPY) -u $(WF)/design.py verify
dentro-medir:
	$(PPY) -u $(WF)/evaluate.py measure --jobs $(WJOBS) $(OPTS)
dentro-revisar:
	$(PPY) -u $(WF)/evaluate.py audit --jobs $(WJOBS) $(OPTS)
dentro-releer:
	$(PPY) -u $(WF)/evaluate.py reread --jobs $(WJOBS) $(OPTS)
dentro-cpu:
	$(PPY) -u $(WF)/timing.py measure $(OPTS)
dentro-revisar-cpu:
	$(PPY) -u $(WF)/timing.py audit $(OPTS)
.PHONY: dentro-prueba-estadistica dentro-tablas
dentro-prueba-estadistica:
	$(PPY) $(WF)/stats_test.py
	$(PPY) $(WF)/independent_stats.py --test-only
.PHONY: dentro-estadistica-independiente
dentro-estadistica-independiente:
	$(PPY) -u $(WF)/independent_stats.py $(OPTS)
dentro-tablas: dentro-prueba-estadistica
	$(PPY) -u $(WF)/analysis.py $(OPTS)
.PHONY: dentro-entorno dentro-pesos dentro-libros dentro-versiones dentro-huellas
dentro-entorno:
	$(PYTHON) $(P)/environment.py venv tf
dentro-pesos:
	$(PPY) $(WF)/toolchain.py download $(OPTS)
dentro-libros:
	$(PPY) $(WF)/toolchain.py dictionary $(OPTS)
dentro-versiones:
	$(PPY) $(WF)/toolchain.py info
dentro-huellas:
	$(PPY) $(WF)/toolchain.py verify $(OPTS)
.PHONY: dentro-propio dentro-inicio
export AUDIO
dentro-propio: dentro-lector dentro-huellas
	$(PPY) -u $(WF)/own.py run $(OPTS)
dentro-inicio:
	$(MAKE) dentro-entorno
	$(MAKE) dentro-pesos
	$(MAKE) dentro-libros
	$(MAKE) dentro-propio
.PHONY: dentro-independiente
dentro-independiente: dentro-lector
	$(PPY) -u $(WF)/reference_check.py --jobs $(WJOBS) $(OPTS)
.PHONY: dentro-estado
dentro-estado:
	$(PYTHON) $(WF)/status_wf.py
.PHONY: dentro-grafos
dentro-grafos:
	$(PPY) -u $(WF)/graph_check.py $(OPTS)
.PHONY: dentro-prueba-flujo
dentro-prueba-flujo: dentro-lector
	$(PPY) -u $(WF)/pipeline_test.py --jobs $(WJOBS) --trial "$(TRIAL)" $(OPTS)
.PHONY: dentro-vectores dentro-x86
dentro-vectores: dentro-lector
	$(PPY) -u $(WF)/vectors.py $(OPTS)
$(WBUILD)/wf-x86: $(WNATIVE)/portable.cpp $(WHDR)
	mkdir -p $(WBUILD)
	$(CXX) -arch x86_64 $(WFLAGS) -DRVQ_SCALAR $< -o $@.new && mv $@.new $@
dentro-x86: dentro-lector $(WBUILD)/wf-x86
	$(PPY) -u $(WF)/vectors.py --exe $(WBUILD)/wf-x86
.PHONY: dentro-antecedentes
dentro-antecedentes:
	$(PPY) -u $(WF)/prior_wf.py $(OPTS)
.PHONY: dentro-auditoria
dentro-auditoria:
	$(PYTHON) $(WF)/audit_wf.py $(OPTS)
.PHONY: dentro-comparar
dentro-comparar:
	$(PYTHON) $(WF)/replay_wf.py $(OPTS)
