# Shared settings for the experiment scripts in this folder (sourced, not run).
#   ZAC_PY   Python of the environment that has the repo's requirements.txt
#   ZAC_OUT  where results are written (kept off the home directory)
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
: "${ZAC_PY:=/local/scratch3/$USER/zac_repro/venv/bin/python}"
: "${ZAC_OUT:=/local/scratch3/$USER/zac_repro/runs}"
export ZAC_PY ZAC_OUT
