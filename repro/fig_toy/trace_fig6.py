"""Trace the paper's Fig. 4-6 six-qubit example through the unmodified ZAC code.

By default it prints a short summary: the decision the code takes at each of
the paper's four steps, the timetable, and the fidelity.  With --verbose it
prints, for every step the figures draw, everything the code computes:
  Fig. 4   gate stages after ASAP scheduling
  Fig. 5   Eq. (1) cost of each gate under the figure's placement
  Fig. 6a  reuse qubits chosen by the bipartite matching
  Fig. 6b  edge weights and result of each gate-placement matching
  Fig. 6c  edge weights and result of each qubit-return matching
           and the reuse / no-reuse decision (filter_mapping)
  Fig. 7   the rearrangement jobs with their dependencies and times
  fidelity from the repo's simulator

usage:  /local/scratch3/$USER/zac_repro/venv/bin/python trace_fig6.py [--sa] [--fig-reuse] [--animate] [--verbose]
        --verbose    print ZAC's own log, every candidate with its weight, the
                     dependencies of every instruction and all fidelity fields
        --sa         let the SA placer choose the initial placement instead of
                     forcing the placement drawn in Fig. 5
        --fig-reuse  force the reuse choice highlighted in Fig. 6a (q1 and q4)
                     instead of the maximum matching the code finds itself
        --animate    also write the atom-movement animation (needs ffmpeg) to
                     out/animation/fig_circuit.mp4 (suffix _sa / _figreuse
                     when those options are given)
"""
import contextlib
import inspect
import io
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, REPO)

import zac.placer.vmplacer as vm  # noqa: E402
from zac.ds.architecture import Architecture  # noqa: E402
from zac.simulator.simulator import Simulator  # noqa: E402
from zac.zac import ZAC  # noqa: E402

ARCH = os.path.join(HERE, "fig_arch.json")
QASM = os.path.join(HERE, "fig_circuit.qasm")
OUT = os.path.join(HERE, "out") + "/"

# Placement drawn in Fig. 5 / Fig. 6b: storage row 3 (y = 9 um) holds, from
# x = 1 um rightwards, q1 q2 q5 q4 q0 q3.  Entries are (slm id, row, column).
FIG_MAPPING = [(0, 3, 4), (0, 3, 0), (0, 3, 1), (0, 3, 5), (0, 3, 3), (0, 3, 2)]

VERBOSE = "--verbose" in sys.argv
DECISIONS = {}   # stage -> (cost without reuse, cost with reuse, keep reuse?)


def name(loc):
    """(slm, r, c) -> s_r,c for a storage trap, w_r,c L/R for a Rydberg-site trap."""
    slm, r, c = loc
    if slm == 0:
        return f"s{r},{c}"
    return f"w{r},{c}{'L' if slm == 1 else 'R'}"


def show(mapping):
    return "  ".join(f"q{q}:{name(loc)}" for q, loc in enumerate(mapping))


# ---- print every matching problem the placer builds ------------------------
_orig_matching = vm.min_weight_full_bipartite_matching


def traced_matching(matrix):
    frame = inspect.currentframe().f_back
    loc = frame.f_locals
    func = frame.f_code.co_name
    rows, cols = _orig_matching(matrix)
    if not VERBOSE:
        return rows, cols
    chosen = set(zip(rows.tolist(), cols.tolist()))
    coo = matrix.tocoo()
    weights = {(int(r), int(c)): float(w) for r, c, w in zip(coo.row, coo.col, coo.data)}
    if func == "place_gate":
        gates, sites = loc["list_gate"], loc["list_Rydberg"]
        print(f"\n[Fig. 6b] gate placement, Rydberg stage {loc['layer']}, "
              f"{'reuse' if loc['test_reuse'] else 'no-reuse'} pass")
        col_names = [f"g(q{g[0]},q{g[1]})" for g in gates]
    else:
        qubits, sites = loc["qubit_to_place"], loc["list_storage"]
        print(f"\n[Fig. 6c] return to storage after Rydberg stage {loc['layer']}, "
              f"{'reuse' if loc['test_reuse'] else 'no-reuse'} pass")
        col_names = [f"q{q}" for q in qubits]
    for c, cname in enumerate(col_names):
        cand = sorted((w, r) for (r, cc), w in weights.items() if cc == c)
        shown = [f"{name(sites[r])}={w:.2f}{'*' if (r, c) in chosen else ''}" for w, r in cand[:6]]
        picked = [name(sites[r]) for r, cc in chosen if cc == c][0]
        more = f"  (+{len(cand) - 6} more)" if len(cand) > 6 else ""
        print(f"    {cname:>10s} -> {picked:6s} | {len(cand):2d} candidates, cheapest: {'  '.join(shown)}{more}")
    return rows, cols


vm.min_weight_full_bipartite_matching = traced_matching


# ---- print the reuse / no-reuse decision -----------------------------------
def profiler(frame, event, arg):
    if event == "return" and frame.f_code.co_name == "filter_mapping":
        loc = frame.f_locals
        n = loc["self"].n_qubit
        no_reuse = 0.9999 * (1 - loc["cost_no_reuse"] / 1.5e6) ** n
        reuse = (1 - loc["cost_reuse"] / 1.5e6) ** n
        DECISIONS[loc["layer"]] = (loc["cost_no_reuse"], loc["cost_reuse"], reuse >= no_reuse)
        if not VERBOSE:
            return
        print(f"\n[reuse or not] after Rydberg stage {loc['layer']}: "
              f"cost no-reuse = {loc['cost_no_reuse']:.3f}, cost reuse = {loc['cost_reuse']:.3f}"
              f" -> scores {no_reuse:.6f} vs {reuse:.6f} -> keep "
              f"{'NO-REUSE' if no_reuse > reuse else 'REUSE'}")


def main():
    use_sa = "--sa" in sys.argv
    with open(ARCH) as f:
        spec = json.load(f)
    arch = Architecture(spec)
    arch.preprocessing()

    compiler = ZAC()
    compiler.parse_setting({
        "name": "fig_circuit", "dir": OUT, "dependency": True,
        "routing_strategy": "maximalis_sort", "trivial_placement": False,
        "dynamic_placement": True, "use_window": True, "window_size": 1000,
        "reuse": True, "use_verifier": True, "resyn": False,
    })
    compiler.set_architecture_spec_path(ARCH)
    compiler.set_architecture(arch)
    with contextlib.nullcontext() if VERBOSE else contextlib.redirect_stdout(io.StringIO()):
        compiler.set_program(QASM)
    if not use_sa:
        compiler.set_initial_mapping(list(FIG_MAPPING))
    if "--fig-reuse" in sys.argv:
        # Fig. 6a highlights g0-g2 (keeps q1) and g1-g4 (keeps q4); the code's own
        # matching is another maximum matching of the same size (keeps q1 and q3).
        compiler.collect_reuse_qubit = lambda: setattr(compiler, "reuse_qubit", [{1, 4}, set()])
    for sub in ("code", "time", "fidelity"):
        os.makedirs(OUT + sub, exist_ok=True)

    quiet = contextlib.nullcontext() if VERBOSE else contextlib.redirect_stdout(io.StringIO())
    sys.setprofile(profiler)
    with quiet:                                   # ZAC's own [INFO] log is shown only with --verbose
        compiler.solve(save_file=True)
    sys.setprofile(None)

    sim = Simulator()
    sim.set_arch_spec(spec)
    sim.parse(compiler.code_filename)
    result = sim.simulate()
    with open(OUT + "fidelity/fig_circuit_fidelity.json", "w") as f:
        json.dump(result, f, indent=2)

    if VERBOSE:
        print_details(compiler, arch, result)
    else:
        print_summary(compiler, result, use_sa)

    if "--animate" in sys.argv:
        os.makedirs(OUT + "animation", exist_ok=True)
        variant = ("_sa" if use_sa else "") + ("_figreuse" if "--fig-reuse" in sys.argv else "")
        video = OUT + f"animation/fig_circuit{variant}.mp4"
        with contextlib.nullcontext() if VERBOSE else contextlib.redirect_stdout(io.StringIO()):
            compiler.animate(compiler.result_json, output=video)
        print(f"\nAnimation: {os.path.relpath(video)}")


def site(loc):
    """Rydberg site of a trap, without the left/right suffix."""
    return name(loc)[:-1]


def qlist(qubits):
    return " ".join(f"q{q}" for q in sorted(qubits))


def print_summary(compiler, result, use_sa):
    """The decision taken at each of the paper's four steps, in about 30 lines."""
    stages = compiler.gate_scheduling
    maps = compiler.qubit_mapping            # [initial, gates of stage 0, return after stage 0, gates of stage 1, ...]
    gname = {tuple(g): f"g{k}" for k, g in enumerate(g for gates in stages for g in gates)}

    print("ZAC on the 6-qubit example of Fig. 4-6 (unmodified ZAC code)")
    print("  s r,c = storage trap in row r, column c      w r,c = Rydberg site in row r, column c")

    print("\nStep 1  Preprocessing (Fig. 4): CZ gates grouped into Rydberg stages")
    for i, gates in enumerate(stages):
        print(f"    stage {i}:  " + "   ".join(f"{gname[tuple(g)]}(q{g[0]},q{g[1]})" for g in gates))

    how = "chosen by simulated annealing" if use_sa else "the placement drawn in Fig. 5"
    print(f"\nStep 2  Initial placement (Fig. 5): {how}")
    rows = {}
    for q, (slm, r, c) in enumerate(maps[0]):
        rows.setdefault(r, []).append((c, q))
    for r in sorted(rows, reverse=True):
        print(f"    storage row {r}, left to right:  " + " ".join(f"q{q}" for c, q in sorted(rows[r])))

    print("\nStep 3  Dynamic placement with reuse (Fig. 6)")
    for i, gates in enumerate(stages):
        placed = maps[2 * i + 1]
        print(f"    stage {i}  6b  gate -> site:     "
              + "   ".join(f"{gname[tuple(g)]} -> {site(placed[g[0]])}" for g in gates))
        if i + 1 == len(stages):
            break
        kept = set(compiler.reuse_qubit[i])
        back = sorted(q for g in gates for q in g if q not in kept)
        after = maps[2 * i + 2]
        print(f"             6a  reuse:            {qlist(kept) if kept else 'nobody'} "
              f"stay{'s' if len(kept) == 1 else ''} in the entanglement zone")
        print(f"             6c  back to storage:  " + "   ".join(f"q{q} -> {name(after[q])}" for q in back))
        if i in DECISIONS:
            no_reuse, reuse, keep = DECISIONS[i]
            print(f"             reuse or not:         movement cost {no_reuse:.2f} without reuse, {reuse:.2f} with reuse"
                  f"  ->  {'keep reuse' if keep else 'drop reuse'}")

    print("\nStep 4  Scheduling (Fig. 7): the timetable")
    print("      start     end  (us)")
    n_moves = 0
    for inst in compiler.result_json["instructions"]:
        t = inst["type"]
        if t == "init":
            continue
        if t == "1qGate":
            what = "1-qubit gates on " + qlist(g["q"] for g in inst["gates"])
        elif t == "rydberg":
            what = "Rydberg pulse:   " + " ".join(
                gname.get((g["q0"], g["q1"]), gname.get((g["q1"], g["q0"]), "?")) for g in inst["gates"])
        else:
            moved = [b[0] for b in inst["begin_locs"]]
            n_moves += len(moved)
            to_gate = [e[1] != 0 for e in inst["end_locs"]]          # slm id 0 is the storage zone
            where = ("into the entanglement zone" if all(to_gate)
                     else "back to storage" if not any(to_gate) else "between zones")
            what = f"move {qlist(moved)} {where}"
        print(f"    {inst['begin_time']:7.1f} {inst['end_time']:7.1f}   {what}")

    print("\nResult")
    print(f"    {n_moves} moves, {result['cir_duration']:.0f} us, fidelity {result['cir_fidelity']:.3f}")
    print(f"    = 1-qubit gates {result['cir_fidelity_1q_gate']:.4f} x 2-qubit gates {result['cir_fidelity_2q_gate']:.4f}"
          f" x atom transfers {result['cir_fidelity_atom_transfer']:.4f} x decoherence {result['cir_fidelity_coherence']:.4f}")
    print("\n(--verbose prints every candidate and its weight)")


def print_details(compiler, arch, result):
    print("\n================ summary ================")
    print("[Fig. 4] Rydberg stages (ASAP):")
    for i, gates in enumerate(compiler.gate_scheduling):
        print(f"    stage {i}: {gates}   1q gates attached: {compiler.gate_1q_scheduling[i]}")
    print(f"    1q gates before the first 2q gate: {compiler.dict_g_1q_parent.get(-1, [])}")

    init = compiler.qubit_mapping[0]
    print("\n[Fig. 5] initial placement:", show(init))
    for i, gates in enumerate(compiler.gate_scheduling):
        for g in gates:
            a, b = init[g[0]], init[g[1]]
            near = arch.nearest_entanglement_site(*a, *b)
            d = arch.nearest_entanglement_site_dis(*a, *b)
            print(f"    stage {i} g(q{g[0]},q{g[1]}): nearest site {[name(s) for s in near]}, "
                  f"code cost sqrt({d:.2f}) = {math.sqrt(d):.2f}")

    print("\n[Fig. 6a] reuse qubits kept in the entanglement zone after each stage:")
    for i, qs in enumerate(compiler.reuse_qubit):
        print(f"    after stage {i}: {sorted(qs)}")

    print("\n[placements] the list alternates: gate placement of a stage, then the return placement after it")
    for i, m in enumerate(compiler.qubit_mapping):
        print(f"    mapping[{i}]: {show(m)}")

    print("\n[Fig. 7] instructions:")
    for inst in compiler.result_json["instructions"]:
        t = inst["type"]
        head = f"    #{inst['id']:<2d} {t:13s} {inst['begin_time']:8.1f} -> {inst['end_time']:8.1f} us"
        if t == "rearrangeJob":
            moves = ", ".join(f"q{b[0]} {name(tuple(b[1:]))}->{name(tuple(e[1:]))}"
                              for b, e in zip(inst["begin_locs"], inst["end_locs"]))
            print(f"{head}  aod {inst['aod_id']}  {moves}  dep={inst['dependency']}")
        elif t == "rydberg":
            print(f"{head}  gates {[(g['q0'], g['q1']) for g in inst['gates']]}  dep={inst['dependency']}")
        elif t == "1qGate":
            print(f"{head}  on {[g['q'] for g in inst['gates']]}  dep={inst['dependency']}")
        else:
            print(head)

    print("\n[fidelity]")
    for k, v in result.items():
        print(f"    {k}: {v}")


if __name__ == "__main__":
    main()
