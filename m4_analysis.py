"""Implementation choice on Cortex-M4 (paper Section IV-D), from data/derived/costs_m4.csv.

Candidates are (parameter set, implementation) pairs. Reports Pareto dominance,
SPHINCS+ monotonicity and s/f incomparability, and a RAM x latency budget sweep
per floor that counts UNSAT cells, cells where the fastest and leanest policies
disagree, and cells where the reference build is infeasible but another
implementation of the same set is feasible.

Output: results/m4_analysis.json
"""
import csv
import json
from itertools import product
from pathlib import Path

from select_pqc import select, UNSAT

AXES = ("time_ms", "ram_kib", "wire_bytes")
FLOORS = (1, 3, 5)
RAM_GRID = [8, 12, 16, 20, 24, 32, 48, 64, 96, 128, 192]
LAT_GRID = [250, 500, 750, 1000, 1500, 2000, 3000, 5000, 10000]
FLOOR_SET = {1: "ML-DSA-44", 3: "ML-DSA-65", 5: "ML-DSA-87"}


def load():
    rows = list(csv.DictReader(open("data/derived/costs_m4.csv")))
    for r in rows:
        for k in ("time_ms", "ram_kib", "sign_ms", "sign_max_ms", "keygen_ms", "verify_ms"):
            r[k] = float(r[k])
        r["wire_bytes"] = int(r["wire_bytes"]); r["category"] = int(r["category"])
        r["name"] = f"{r['algorithm']}/{r['implementation']}"
        r["tail_ms"] = r["time_ms"]; r["energy_mj"] = None
    return rows


def dominates(a, b, axes=AXES):
    return all(a[x] <= b[x] for x in axes) and any(a[x] < b[x] for x in axes)


def main():
    rows = load()
    out = {}
    out["pareto_optimal_by_floor"] = {}
    for floor in FLOORS:
        elig = [r for r in rows if r["category"] >= floor]
        out["pareto_optimal_by_floor"][f"floor{floor}"] = sorted(
            r["name"] for r in elig if not any(dominates(o, r) for o in elig if o is not r))
    out["mldsa_variant_dominance"] = {}
    for alg in ("ML-DSA-44", "ML-DSA-65", "ML-DSA-87"):
        v = {r["implementation"]: r for r in rows if r["algorithm"] == alg}
        out["mldsa_variant_dominance"][alg] = {
            "m4f_dominates_clean": dominates(v["m4f"], v["clean"]),
            "m4f_vs_m4fstack_incomparable": not dominates(v["m4f"], v["m4fstack"]) and not dominates(v["m4fstack"], v["m4f"]),
            "time_ratio_m4fstack_over_m4f": round(v["m4fstack"]["time_ms"] / v["m4f"]["time_ms"], 2),
            "ram_ratio_m4f_over_m4fstack": round(v["m4f"]["ram_kib"] / v["m4fstack"]["ram_kib"], 2),
            "m4f": {"time_ms": round(v["m4f"]["time_ms"], 1), "ram_kib": round(v["m4f"]["ram_kib"], 1)},
            "m4fstack": {"time_ms": round(v["m4fstack"]["time_ms"], 1), "ram_kib": round(v["m4fstack"]["ram_kib"], 1)},
            "clean": {"time_ms": round(v["clean"]["time_ms"], 1), "ram_kib": round(v["clean"]["ram_kib"], 1)},
        }
    sp = {r["algorithm"]: r for r in rows if r["family"] == "SPHINCS+"}
    out["sphincs"] = {
        "s_line_time_ms": [round(sp[a]["time_ms"], 1) for a in ("SPHINCS+-128s", "SPHINCS+-192s", "SPHINCS+-256s")],
        "s_line_time_monotone": sp["SPHINCS+-128s"]["time_ms"] <= sp["SPHINCS+-192s"]["time_ms"] <= sp["SPHINCS+-256s"]["time_ms"],
        "s_vs_f_incomparable_on_time_and_wire": {
            k: not dominates(sp[f"SPHINCS+-{k}s"], sp[f"SPHINCS+-{k}f"], ("time_ms", "wire_bytes"))
               and not dominates(sp[f"SPHINCS+-{k}f"], sp[f"SPHINCS+-{k}s"], ("time_ms", "wire_bytes"))
            for k in ("128", "192", "256")},
    }

    sweep, stats = [], {}
    for floor in FLOORS:
        n = unsat = disagree = rescued = rescued_stack = 0
        chosen = {}
        ref = next(r for r in rows if r["algorithm"] == FLOOR_SET[floor] and r["implementation"] == "clean")
        for ram, lat in product(RAM_GRID, LAT_GRID):
            dev = dict(min_security_level=floor, ram_kb=ram, latency_budget_ms=lat,
                       energy_budget_mj=None, realtime=False)
            fast, _ = select(dev, rows, "fastest")
            lean, _ = select(dev, rows, "leanest")
            ref_ok = ref["time_ms"] <= lat and ref["ram_kib"] <= ram
            same_set_ok = any(r["algorithm"] == FLOOR_SET[floor] and r["time_ms"] <= lat and r["ram_kib"] <= ram
                              for r in rows)
            n += 1; unsat += fast == UNSAT; disagree += fast != lean
            rescued += (not ref_ok) and same_set_ok
            stack = next(r for r in rows if r["algorithm"] == FLOOR_SET[floor] and r["implementation"] == "m4fstack")
            rescued_stack += (not ref_ok) and stack["time_ms"] <= lat and stack["ram_kib"] <= ram
            chosen[fast] = chosen.get(fast, 0) + 1
            sweep.append(dict(floor=floor, ram_kib=ram, latency_ms=lat, fastest=fast, leanest=lean))
        stats[f"floor{floor}"] = dict(cells=n, unsat=unsat, fastest_vs_leanest_disagree=disagree,
                                      refC_infeasible_but_other_impl_feasible=rescued,
                                      refC_infeasible_but_m4fstack_feasible=rescued_stack,
                                      fastest_choice_counts=chosen)
    out["sweep_stats"] = stats
    out["grid"] = {"ram_kib": RAM_GRID, "latency_ms": LAT_GRID}
    Path("results").mkdir(exist_ok=True)
    json.dump(out, open("results/m4_analysis.json", "w"), indent=1)
    with open("data/derived/m4_sweep.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(sweep[0].keys())); w.writeheader(); w.writerows(sweep)
    print(json.dumps({k: v for k, v in out.items() if k != "grid"}, indent=1))


if __name__ == "__main__":
    main()
