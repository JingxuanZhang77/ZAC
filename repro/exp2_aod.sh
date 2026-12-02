#!/bin/bash
# Experiment 2 (paper Fig. 14, Sec. VII-G): 2, 3 and 4 AODs.
# Same circuits and compiler settings, only the hardware file changes.
# The gain of the second AOD is measured against the 1-AOD result of
# experiment 1, so run exp1_technique.sh first.
# Takes about 5 minutes; the table is printed at the end.
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
"$ZAC_PY" "$HERE/run_exp.py" exp_setting/comparison_arch_aod.json || exit 1
"$ZAC_PY" "$HERE/summarize.py" "$ZAC_OUT" --group aod
