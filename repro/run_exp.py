"""Run one of the repo's experiment-setting files, one process per ZAC setting.

The repo's setting files list several ZAC settings; run.py would go through
them one after another.  This helper writes one single-setting copy per
entry, points its output directory at <out>/..., and runs them in parallel
with the unmodified run.py.

usage:  python run_exp.py <exp_setting.json> [--out DIR]
        <exp_setting.json>  path relative to the repo root, e.g.
                            exp_setting/comparison_technique.json
        --out DIR           result root (default: $ZAC_OUT, else
                            /local/scratch3/$USER/zac_repro/runs)
"""
import json
import os
import subprocess
import sys
import time

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def main():
    args = sys.argv[1:]
    out = os.environ.get("ZAC_OUT") or f"/local/scratch3/{os.environ['USER']}/zac_repro/runs"
    if "--out" in args:
        i = args.index("--out")
        out = args[i + 1]
        del args[i:i + 2]
    out = os.path.abspath(out)
    setting_file = args[0]
    exp = os.path.splitext(os.path.basename(setting_file))[0]
    with open(os.path.join(REPO, setting_file)) as f:
        spec = json.load(f)

    os.makedirs(os.path.join(out, "_settings"), exist_ok=True)
    os.makedirs(os.path.join(out, "_logs"), exist_ok=True)
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
               MKL_NUM_THREADS="1", MPLBACKEND="Agg")

    jobs = []
    start = time.time()
    for setting in spec["zac_setting"]:
        # "result/zac/tech_eval/qasm_sa_1000_reuse/" -> "tech_eval/qasm_sa_1000_reuse"
        rel = setting["dir"].split("result/zac/", 1)[-1].strip("/")
        one = dict(spec, zac_setting=[dict(setting, dir=os.path.join(out, rel) + "/")])
        name = f"{exp}__{rel.replace('/', '_')}"
        path = os.path.join(out, "_settings", name + ".json")
        with open(path, "w") as f:
            json.dump(one, f, indent=2)
        log = open(os.path.join(out, "_logs", name + ".log"), "w")
        proc = subprocess.Popen([sys.executable, "run.py", path], cwd=REPO, env=env,
                                stdout=log, stderr=subprocess.STDOUT)
        jobs.append((rel, proc, log))
        print(f"started  {rel}")

    failed = 0
    for rel, proc, log in jobs:
        code = proc.wait()
        log.close()
        failed += code != 0
        print(f"finished {rel:45s} exit={code}  {time.time() - start:6.0f} s since start")
    print(f"results in {out}   logs in {out}/_logs")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
