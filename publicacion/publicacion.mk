WF := publicacion/codigo
WOUT := $(PARETO_OUT)/within
WJOBS ?= 4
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
.PHONY: dentro-indices
dentro-indices:
	$(PPY) -u $(WF)/extract_wf.py $(WPANEL) ec --jobs $(WJOBS)
.PHONY: dentro-jamendo dentro-replica
dentro-jamendo:
	$(PPY) -u $(WF)/jamendo.py $(OPTS)
dentro-replica:
	$(PPY) -u $(WF)/jamendo.py replica --jobs 3
	$(PPY) -u $(P)/replica_input.py audit
	$(PPY) -u $(WF)/cohort.py replica
