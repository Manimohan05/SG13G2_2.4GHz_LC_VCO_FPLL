# SG13G2 2.4 GHz LC-VCO fractional-N PLL - one-word commands for the flow.
#
# Run these from the repository root. Every target changes into the directory
# its deck expects, so you never have to remember which one that is.
#
#   make check        verify the environment before anything else
#   make cosim-v1     build the revision-1 divider .so (needed once per clone)
#   make cosim-rev3   build the revision-3 MASH divider .so
#
#   make sim-vco      LC-VCO alone, 500 ns
#   make sim-pll      full PLL, 100 us  -- SIX HOURS, run it detached
#   make sim-bgr      bandgap reference
#   make sim-pfd      phase-frequency detector
#   make sim-cp       charge pump + loop filter
#   make sim-dsm      delta-sigma divider
#   make varactor     varactor C-V
#   make tank         tank Q and Rp
#   make startup      VCO start-up margin, 13-point bias sweep -> CSV
#   make startup-point  the same deck at one bias point only
#
#   make drc          DRC on every block and the top level
#   make lvs          LVS on every block and the top level
#   make drc-CELL     DRC on one cell, e.g. make drc-LOOP_FILTER
#   make lvs-CELL     LVS on one cell
#
#   make schematics   export every schematic to images/schematics/
#   make layouts      render every layout to images/layouts/
#   make clean        remove simulator scratch files
#
# Verification evidence must name its tool version, so this Makefile prints
# the KLayout version before each DRC/LVS batch.

SHELL    := /bin/bash
PDK_ROOT ?= /foss/pdks
PDK      ?= ihp-sg13g2
DRC_RUN  := python3 $(PDK_ROOT)/$(PDK)/libs.tech/klayout/tech/drc/run_drc.py
LVS_RUN  := python3 $(PDK_ROOT)/$(PDK)/libs.tech/klayout/tech/lvs/run_lvs.py
LYP      := $(PDK_ROOT)/$(PDK)/libs.tech/klayout/tech/sg13g2.lyp

# Every cell carries three things that do not always share a name, which is
# exactly the trap worth encoding once: CHARGE_PUMP_V2.gds holds a cell called
# CHARGE_PUMP and is compared against spice/CHARGE_PUMP.spice.
#   cell | gds | netlist
CELLS := \
  BANDGAP_REF:gds/blocks/BANDGAP_REF.gds:spice/BANDGAP_REF.spice \
  CHARGE_PUMP:gds/blocks/CHARGE_PUMP_V2.gds:spice/CHARGE_PUMP.spice \
  DSM_N_FREQ_DIV:gds/blocks/DSM_N_FREQ_DIV.gds:spice/DSM_N_FREQ_DIV.spice \
  LC_VCO:gds/blocks/LC_VCO.gds:spice/LC_VCO.spice \
  LC_VCO_NOIND:gds/blocks/LC_VCO_NOIND.gds:spice/LC_VCO_NOIND.spice \
  LOOP_FILTER:gds/blocks/LOOP_FILTER.gds:spice/LOOP_FILTER.spice \
  PFD_CP_LF:gds/blocks/PFD_CP_LF.gds:spice/PFD_CP_LF.spice \
  PHASE_FREQ_DET:gds/blocks/PHASE_FREQ_DET.gds:spice/PHASE_FREQ_DET.spice \
  LC_VCO_FPLL:gds/LC_VCO_FPLL.gds:spice/LC_VCO_FPLL.spice

.PHONY: help check cosim-v1 cosim-rev3 sim-vco sim-pll sim-bgr sim-pfd sim-cp \
        sim-dsm varactor tank startup startup-point drc lvs schematics layouts clean version

help:
	@# Prints the comment block at the top, however long it is, so adding a
	@# target here never silently truncates or overruns the help text.
	@awk 'NR>2 && /^#/ {sub(/^# ?/, ""); print; next} NR>2 {exit}' Makefile

version:
	@echo "KLayout: $$(klayout -v 2>&1 | head -1)"
	@echo "PDK:     $(PDK_ROOT)/$(PDK)"

check:
	@bash scripts/check_env.sh

# ------------------------------------------------- co-simulated divider .so
# *.so is gitignored, so a fresh clone has none and the top-level deck cannot
# run until one of these has been built once.
cosim-v1:
	@set -e; W=$$(mktemp -d); \
	cp xschem/dsm/src/v1_original/*.v $$W/; \
	cp xschem/dsm/src/DFF.v xschem/dsm/src/JK_FF.v $$W/; \
	cd $$W && ngspice vlnggen dsm_and_freq_divider.v; \
	cp $$W/dsm_and_freq_divider.so $(CURDIR)/simulations/dsm_and_freq_divider_v1.so; \
	rm -rf $$W; \
	echo "-> simulations/dsm_and_freq_divider_v1.so"
	@# DFF.v and JK_FF.v are copied separately on purpose. v1_original/
	@# holds only the nine modules of the revision-1 divider; two leaf cells
	@# it instantiates live one directory up - Divide_by_4.v needs DFF and
	@# Mod7_Counter.v needs JK_FF - so Verilator stops with
	@# %Error-MODMISSING on both without this line.

cosim-rev3:
	@set -e; W=$$(mktemp -d); \
	cp xschem/dsm/src/*.v $$W/; \
	cd $$W && ngspice vlnggen dsm_and_freq_divider.v; \
	cp $$W/dsm_and_freq_divider.so $(CURDIR)/simulations/dsm_and_freq_divider_rev3.so; \
	rm -rf $$W; \
	echo "-> simulations/dsm_and_freq_divider_rev3.so"

# -------------------------------------------------------------- simulations
sim-vco:
	cd simulations && ngspice -b LC_VCO_tb.spice

sim-pll:
	@echo "The 100 us closed-loop run takes about six hours."
	@echo "Prefer:  cd simulations && setsid nohup ngspice -b LC_VCO_FPLL_tb.spice > _run100.log 2>&1 &"
	cd simulations && ngspice -b LC_VCO_FPLL_tb.spice

sim-bgr:
	cd simulations && ngspice -b tb_BGR.spice
sim-pfd:
	cd simulations && ngspice -b tb_PHASE_FREQ_DET.spice
sim-cp:
	@# Both decks: tb_CP is the pump alone (-> CP_tran.raw), tb_CP_LF is
	@# pump + loop filter (-> tb_CP_LF_tran.raw). analysis/sweep/plot_all.py
	@# needs the first, so running only the second leaves it unbuildable.
	cd simulations && ngspice -b tb_CP.spice
	cd simulations && ngspice -b tb_CP_LF.spice
sim-dsm:
	cd simulations && ngspice -b tb_DSM_N_FREQ_DIV.spice
varactor:
	cd simulations && ngspice -b LC_VCO_varactor_tb.spice
	@echo "-> simulations/varactor_cv.csv"
tank:
	cd simulations && ngspice -b LC_VCO_tankQ_tb.spice
startup:
	@# simulations/LC_VCO_startup_tb.spice is ONE bias point and writes only
	@# vgs_op.txt and zdiff.txt. startup_margin.csv comes from the sweep,
	@# which re-emits that deck once per bias - see the deck's own header.
	python3 analysis/startup/sweep_startup.py
	@echo "-> simulations/startup_margin.csv"

startup-point:
	cd simulations && ngspice -b LC_VCO_startup_tb.spice
	@echo "-> simulations/zdiff.txt, simulations/vgs_op.txt (one bias point)"

# -------------------------------------------------------------- verification
# --no_density: the density rules are global metal-fill checks over a whole
# chip, so an isolated block can never satisfy them. They clear in chip context.
drc: version
	@for e in $(CELLS); do \
	  c=$${e%%:*}; r=$${e#*:}; g=$${r%%:*}; \
	  echo "== DRC $$c ($$g)"; \
	  $(DRC_RUN) --no_density --path=$$g --topcell=$$c \
	             --run_dir=drc/drc_run_$$c || exit 1; \
	done

lvs: version
	@for e in $(CELLS); do \
	  c=$${e%%:*}; r=$${e#*:}; g=$${r%%:*}; n=$${r#*:}; \
	  echo "== LVS $$c ($$g vs $$n)"; \
	  $(LVS_RUN) --run_mode=deep --no_parallel_res \
	             --layout=$$g --netlist=$$n --topcell=$$c \
	             --run_dir=lvs/lvs_run_$$c || exit 1; \
	done
	@$(MAKE) --no-print-directory lvs-verdicts

# The real verdict is this line. Do NOT grep for "mismatch": every log holds
# "Selected IGNORE_TOP_PORTS_MISMATCH option:", pass or fail.
lvs-verdicts:
	@echo; echo "LVS verdicts (absence of the line is the failure):"
	@for d in lvs/lvs_run_*/; do \
	  c=$$(basename $$d | sed 's/lvs_run_//'); \
	  if grep -qh "Congratulations! Netlists match" $$d*.log 2>/dev/null; then \
	    printf "  %-18s MATCH\n" "$$c"; \
	  elif grep -qh "Selected NET_ONLY option: true" $$d*.log 2>/dev/null; then \
	    printf "  %-18s NET_ONLY (connectivity only - expected for a spiral)\n" "$$c"; \
	  else printf "  %-18s NO MATCH\n" "$$c"; fi; \
	done

drc-%: version
	@e=$$(for x in $(CELLS); do [ "$${x%%:*}" = "$*" ] && echo $$x; done); \
	[ -n "$$e" ] || { echo "unknown cell '$*'"; exit 1; }; \
	r=$${e#*:}; g=$${r%%:*}; \
	$(DRC_RUN) --no_density --path=$$g --topcell=$* --run_dir=drc/drc_run_$*

lvs-%: version
	@e=$$(for x in $(CELLS); do [ "$${x%%:*}" = "$*" ] && echo $$x; done); \
	[ -n "$$e" ] || { echo "unknown cell '$*'"; exit 1; }; \
	r=$${e#*:}; g=$${r%%:*}; n=$${r#*:}; \
	$(LVS_RUN) --run_mode=deep --no_parallel_res --layout=$$g --netlist=$$n \
	           --topcell=$* --run_dir=lvs/lvs_run_$*

# --------------------------------------------------------------- rendering
schematics:
	bash docs/export_schematics.sh

# Each GDS is rendered with the cell name that is actually inside it, which is
# not always the file name - CHARGE_PUMP_V1/V2.gds both hold "CHARGE_PUMP".
layouts:
	@for e in $(CELLS); do \
	  c=$${e%%:*}; r=$${e#*:}; g=$${r%%:*}; \
	  if [ "$$c" = CHARGE_PUMP ]; then continue; fi; \
	  echo "== rendering $$c"; \
	  klayout -zz -r gds/scripts/render_layout.rb -rd gds=$$g -rd cell=$$c \
	    -rd out=images/layouts/$$c.png -rd lyp=$(LYP) -rd w=1600 -rd h=1200; \
	done
	@# CHARGE_PUMP is skipped above and rendered here instead: the cell is
	@# called CHARGE_PUMP inside both CHARGE_PUMP_V1.gds and CHARGE_PUMP_V2.gds,
	@# so the generic loop would also leave an untracked CHARGE_PUMP.png
	@# duplicating whichever version it read.
	@for v in V1 V2; do \
	  klayout -zz -r gds/scripts/render_layout.rb \
	    -rd gds=gds/blocks/CHARGE_PUMP_$$v.gds -rd cell=CHARGE_PUMP \
	    -rd out=images/layouts/CHARGE_PUMP_$$v.png -rd lyp=$(LYP) \
	    -rd w=1600 -rd h=1200; \
	done
	klayout -zz -r gds/scripts/render_layout.rb -rd gds=gds/blocks/4nH_INDUCTOR.gds \
	  -rd cell=4nH_INDUCTOR -rd out=images/layouts/4nH_INDUCTOR.png -rd lyp=$(LYP) \
	  -rd w=1600 -rd h=1200

clean:
	rm -f simulations/_*.spice simulations/*.raw simulations/*.dat \
	      simulations/*.spice.cell simulations/_run*.log
	@echo "scratch removed; archived DRC/LVS/PEX runs untouched"
