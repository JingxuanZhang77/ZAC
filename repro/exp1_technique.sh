#!/bin/bash
# Experiment 1 (paper Fig. 11, Sec. VII-D): contribution of each technique.
# Same hardware (1 AOD), 18 circuits, four ZAC settings run in parallel:
#   Vanilla -> dynPlace -> dynPlace+reuse -> SA+dynPlace+reuse
# Takes about 5 minutes; the table is printed at the end.
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
"$ZAC_PY" "$HERE/run_exp.py" exp_setting/comparison_technique.json || exit 1
"$ZAC_PY" "$HERE/summarize.py" "$ZAC_OUT" --group tech
