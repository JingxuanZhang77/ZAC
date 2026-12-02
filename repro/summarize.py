"""Summarise a ZAC result tree the way the paper reports it.

The paper's figures and Table II use 17 circuits; the repo's benchmark folder
also holds qft_n29, which is left out here (pass --with-qft29 to keep it).

usage:  python summarize.py <result_root> [--group tech|aod|zone] [--with-qft29]
        <result_root> holds tech_eval/ and arch_eval/, e.g.
        /local/scratch3/$USER/zac_repro/runs
        --group  print only one experiment:
                 tech  Fig. 11  contribution of each technique
                 aod   Fig. 14  number of AODs
                 zone  Sec. VII-H  one or two entanglement zones
"""
import json
import math
import os
import sys

KEYS = [("2Q", "cir_fidelity_2q_gate"), ("1Q", "cir_fidelity_1q_gate"),
        ("Tran", "cir_fidelity_atom_transfer"), ("Decoh", "cir_fidelity_coherence"),
        ("Total", "cir_fidelity")]

# result directory -> name used in the paper
PAPER_NAME = {
    "qasm_trivial_placement_fix_placement": "Vanilla",
    "qasm_trivial_placement": "dynPlace",
    "qasm_trivial_placement_reuse": "dynPlace+reuse",
    "qasm_sa_1000_reuse": "SA+dynPlace+reuse (1 AOD)",
    "full_2aod": "2 AODs", "full_3aod": "3 AODs", "full_4aod": "4 AODs",
    "trivial_2aod": "2 AODs, trivial+static placement",
    "trivial_3aod": "3 AODs, trivial+static placement",
    "trivial_4aod": "4 AODs, trivial+static placement",
    "zone/small_single": "1 entanglement zone",
    "zone/small_2Ryd": "2 entanglement zones",
}
GAINS = [("tech", "qasm_trivial_placement_fix_placement", "qasm_trivial_placement"),
         ("tech", "qasm_trivial_placement", "qasm_trivial_placement_reuse"),
         ("tech", "qasm_trivial_placement_reuse", "qasm_sa_1000_reuse"),
         ("aod", "qasm_sa_1000_reuse", "full_2aod"),
         ("aod", "full_2aod", "full_3aod"),
         ("aod", "full_3aod", "full_4aod"),
         ("zone", "zone/small_single", "zone/small_2Ryd")]


def geomean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def load(setting_dir, skip):
    """circuit -> fidelity dict, plus 'compile_s' from the time file when present."""
    out = {}
    d = os.path.join(setting_dir, "fidelity")
    if not os.path.isdir(d):
        return out
    for f in sorted(os.listdir(d)):
        if not f.endswith("_fidelity.json"):
            continue
        stem = f[: -len("_fidelity.json")]
        circuit = stem.replace("_transpiled", "")
        if circuit in skip:
            continue
        with open(os.path.join(d, f)) as fh:
            out[circuit] = json.load(fh)
        t = os.path.join(setting_dir, "time", stem + "_time.json")
        if os.path.isfile(t):
            with open(t) as fh:
                out[circuit]["compile_s"] = json.load(fh)["total"]
    return out


def row(label, res):
    cells = "  ".join(f"{geomean([r[k] for r in res.values()]):7.4f}" for _, k in KEYS)
    dur = sum(r["cir_duration"] for r in res.values()) / len(res) / 1000
    comp = [r["compile_s"] for r in res.values() if "compile_s" in r]
    comp_txt = f"{sum(comp) / len(comp):8.2f} {max(comp):8.2f}" if comp else " " * 17
    return f"{PAPER_NAME.get(label, label):34s} {len(res):3d}  {cells}  {dur:8.2f} {comp_txt}"


def group_of(group_dir, label):
    if group_dir == "tech_eval":
        return "tech"
    return "zone" if label.startswith("zone/") else "aod"


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = args[0]
    skip = set() if "--with-qft29" in sys.argv else {"qft_n29"}
    only = sys.argv[sys.argv.index("--group") + 1] if "--group" in sys.argv else None
    if only:
        args.remove(only)

    rows, totals = {"tech": [], "aod": [], "zone": []}, {}
    for group_dir in ("tech_eval", "arch_eval"):
        gdir = os.path.join(root, group_dir)
        if not os.path.isdir(gdir):
            continue
        for setting in sorted(os.listdir(gdir)):
            sdir = os.path.join(gdir, setting)
            subdirs = [sdir] if os.path.isdir(os.path.join(sdir, "fidelity")) else \
                [os.path.join(sdir, s) for s in sorted(os.listdir(sdir))]
            for s in subdirs:
                res = load(s, skip)
                if res:
                    label = os.path.relpath(s, gdir)
                    rows[group_of(group_dir, label)].append((label, res))
                    totals[label] = geomean([r["cir_fidelity"] for r in res.values()])

    header = (f"{'setting':34s} {'n':>3s}  " + "  ".join(f"{n:>7s}" for n, _ in KEYS)
              + "   dur ms  comp s    max s")
    titles = {"tech": "Fig. 11: contribution of each technique",
              "aod": "Fig. 14: number of AODs",
              "zone": "Sec. VII-H: entanglement zones (ising_n98 only)"}
    for g in ("tech", "aod", "zone"):
        if only not in (None, g) or not rows[g]:
            continue
        print(f"\n== {titles[g]}")
        print("   fidelities: geometric mean over n circuits; dur = mean circuit duration;"
              " comp = mean / max compile time")
        print(header)
        order = list(PAPER_NAME)          # rows in the order the paper presents them
        for label, res in sorted(rows[g], key=lambda x: order.index(x[0]) if x[0] in order else len(order)):
            print(row(label, res))
        for gg, a, b in GAINS:
            if gg != g:
                continue
            if a in totals and b in totals:
                print(f"    {PAPER_NAME[b]:26s} vs {PAPER_NAME[a]:26s} "
                      f"{100 * (totals[b] / totals[a] - 1):+6.1f} % total fidelity")
            elif b in totals:
                print(f"    ({PAPER_NAME[a]} not in this result root; run its experiment for the gain)")


if __name__ == "__main__":
    main()
