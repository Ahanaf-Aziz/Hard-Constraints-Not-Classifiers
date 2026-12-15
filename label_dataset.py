"""Labels every device class with the floor-rule label (Observation 1) and the
feasibility label (Observation 2, UNSAT if nothing fits), checks the monotone
condition on every tier, and reports the labels across the 32-cycle multiplier
range and without the energy budget.

Outputs: data/derived/class_labels.csv, results/feasibility.json
"""
import csv
import json
from pathlib import Path

import build_cost_tables as B
from device_profiles import DEVICE_PROFILES
from select_pqc import select, lattice_candidates, violations, UNSAT

FAMILIES = ("KEM", "SIG")


def dominance_check(table):
    """Observation 1 condition: per tier and family, cost is non-decreasing in category on every modelled axis."""
    out = {}
    for tier, algs in table.items():
        for fam in FAMILIES:
            rows = sorted([c for c in algs.values() if c["family"] == fam], key=lambda c: c["category"])
            ok = True
            for axis in ("time_ms", "tail_ms", "ram_kib", "energy_mj", "wire_bytes"):
                vals = [c[axis] for c in rows]
                if None in vals:
                    continue
                ok &= all(a <= b for a, b in zip(vals, vals[1:]))
            out[f"{tier}/{fam}"] = ok
    return out


def label_classes(table, use=("latency", "RAM", "energy")):
    rows = []
    for p in DEVICE_PROFILES:
        for fam in FAMILIES:
            cands = lattice_candidates(table[p["tier"]], fam)
            lf, _ = select(p, cands, "floor")
            lfe, det = select(p, cands, "fastest", use=use)
            lean, _ = select(p, cands, "leanest", use=use)
            c = table[p["tier"]][lf]
            lat = c["tail_ms"] if p["realtime"] else c["time_ms"]
            rows.append(dict(
                device_id=p["device_id"], tier=p["tier"], family=fam,
                min_security_level=p["min_security_level"], realtime=p["realtime"],
                label_floor=lf, label_feas=lfe, label_feas_leanest=lean,
                floor_label_latency_ms=round(lat, 3), latency_budget_ms=p["latency_budget_ms"],
                latency_ratio=round(lat / p["latency_budget_ms"], 3),
                floor_label_ram_kib=c["ram_kib"], ram_budget_kib=p["ram_kb"],
                floor_label_energy_mj=None if c["energy_mj"] is None else round(c["energy_mj"], 3),
                energy_budget_mj=p["energy_budget_mj"] if c["energy_mj"] is not None else None,
                floor_label_violations="+".join(violations(p, c)) or "none",
                unsat_reason=json.dumps(det.get("reason", {})) if lfe == UNSAT else "",
            ))
    return rows


def main():
    Path("results").mkdir(exist_ok=True)
    table = B.lattice_cost_table(B.FACTOR_DEFAULT)
    rows = label_classes(table)
    with open("data/derived/class_labels.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

    summary = {"dominance_condition_holds": dominance_check(table)}
    unsat = [r for r in rows if r["label_feas"] == UNSAT]
    switched = [r for r in rows if r["label_feas"] not in (UNSAT, r["label_floor"])]
    policy_disagree = [r for r in rows if r["label_feas"] != r["label_feas_leanest"]]
    summary["n_cases"] = len(rows)
    summary["unsat_cases"] = [(r["device_id"], r["family"], r["floor_label_violations"]) for r in unsat]
    summary["n_unsat"] = len(unsat)
    summary["n_feasible_label_differs_from_floor_rule"] = len(switched)
    summary["n_fastest_vs_leanest_disagree"] = len(policy_disagree)
    v1 = [r for r in rows if r["device_id"] in [p["device_id"] for p in DEVICE_PROFILES[:9]]]
    summary["v1_classes_unsat"] = sum(r["label_feas"] == UNSAT for r in v1)
    summary["v1_classes_unsat_latency_ram_only"] = sum(
        any(v in r["floor_label_violations"] for v in ("latency", "RAM")) for r in v1)
    summary["v1_worst_mean_latency_ratio"] = max(
        (table[r["tier"]][r["label_floor"]]["time_ms"] / r["latency_budget_ms"], r["device_id"], r["family"])
        for r in v1)

    sens = {}
    for fac in B.FACTOR_SENSITIVITY:
        t = B.lattice_cost_table(fac)
        for use, name in [(("latency", "RAM", "energy"), "all"), (("latency", "RAM"), "no_energy")]:
            rr = label_classes(t, use)
            v1ids = [p["device_id"] for p in DEVICE_PROFILES[:9]]
            sens[f"factor={fac}/{name}"] = {
                "n_unsat_all28": sum(r["label_feas"] == UNSAT for r in rr),
                "n_unsat_v1_18": sum(r["label_feas"] == UNSAT for r in rr if r["device_id"] in v1ids),
                "n_switched": sum(r["label_feas"] not in (UNSAT, r["label_floor"]) for r in rr),
            }
    summary["sensitivity"] = sens
    worst = max(rows, key=lambda r: r["latency_ratio"])
    summary["worst_latency_ratio"] = (worst["device_id"], worst["family"], worst["latency_ratio"])
    json.dump(summary, open("results/feasibility.json", "w"), indent=1)

    print(f"{'device':24s} fam floor  L_floor      L_feas       lat/budget  RAM/budget   E/budget   violations")
    for r in rows:
        ram = "" if r["floor_label_ram_kib"] is None else f"{r['floor_label_ram_kib']}/{r['ram_budget_kib']}"
        en = "" if r["floor_label_energy_mj"] is None else f"{r['floor_label_energy_mj']}/{r['energy_budget_mj']}"
        print(f"{r['device_id']:24s} {r['family']} {r['min_security_level']:>4}  {r['label_floor']:12s} "
              f"{r['label_feas']:12s} {r['latency_ratio']:>8.2f}   {ram:>12s} {en:>12s}  {r['floor_label_violations']}")
    print(json.dumps({k: v for k, v in summary.items() if k != 'unsat_cases'}, indent=1))


if __name__ == "__main__":
    main()
