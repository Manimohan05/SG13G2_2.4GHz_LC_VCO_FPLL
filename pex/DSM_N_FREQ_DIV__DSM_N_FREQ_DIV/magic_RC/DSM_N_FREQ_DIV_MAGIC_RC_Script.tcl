# Reproduces the kpex 0.3.15 settings used for every other archived extraction,
# so the resulting netlist is comparable with pex/*/magic_RC/*.pex.spice.
crashbackups stop
drc off
gds read /foss/designs/unicasss-tools/SG13G2_2.4GHz_LC_VCO_FPLL/gds/blocks/DSM_N_FREQ_DIV.gds
load DSM_N_FREQ_DIV
select top cell
flatten DSM_N_FREQ_DIV_flat
load DSM_N_FREQ_DIV_flat
cellname delete DSM_N_FREQ_DIV -noprompt
cellname rename DSM_N_FREQ_DIV_flat DSM_N_FREQ_DIV
select top cell
extract path .
extract all
ext2sim labels on
ext2sim -p .
extresist tolerance 1.0
extresist all
ext2spice short none
ext2spice merge none
ext2spice cthresh 0.01
ext2spice extresist on
ext2spice subcircuits top on
ext2spice format ngspice
ext2spice -p . -o DSM_N_FREQ_DIV.pex.spice
quit -noprompt
