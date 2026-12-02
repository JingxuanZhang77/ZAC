#!/bin/bash
# Experiment 3 (paper Sec. VII-H): one entanglement zone vs two.
# One circuit (ising_n98) on a small architecture; both layouts have 60
# Rydberg sites in total, only their arrangement differs.
# The table is printed at the end.
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
"$ZAC_PY" "$HERE/run_exp.py" exp_setting/comparison_arch_zone.json || exit 1
"$ZAC_PY" "$HERE/summarize.py" "$ZAC_OUT" --group zone
