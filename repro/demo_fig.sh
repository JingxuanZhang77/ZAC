#!/bin/bash
# Demo: the paper's six-qubit example (Fig. 4-6) through the unmodified ZAC code.
# Prints the decision the code takes at each of the paper's four steps, the
# timetable and the fidelity, and writes the atom-movement animation to
# fig_toy/out/animation/fig_circuit.mp4.
# Takes about 10 seconds.  Options are passed on to trace_fig6.py:
#   --fig-reuse  force the reuse choice highlighted in Fig. 6a (q1 and q4)
#   --verbose    also print every candidate with its weight and ZAC's own log
#   --sa         let simulated annealing choose the initial placement (~30 s)
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
cd "$HERE/fig_toy" && "$ZAC_PY" trace_fig6.py --animate "$@"
