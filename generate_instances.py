"""Jittered device instances, each labeled by the solver from its own budgets.

60 instances per class. Gaussian jitter with sd 15% of nominal, floored at 50%
of nominal, on the RAM, latency and energy budgets only; seed 42. Scaling is
done later, inside each evaluation fold.

Output: data/derived/instances.csv
"""
import csv
import random

import build_cost_tables as B
from device_profiles import DEVICE_PROFILES
from select_pqc import select, lattice_candidates

N_PER_CLASS = 60
JITTER = 0.15
SEED = 42


def jitter(v, rng):
    return max(rng.gauss(v, v * JITTER), v * 0.5)


def main():
    rng = random.Random(SEED)
    table = B.lattice_cost_table(B.FACTOR_DEFAULT)
    rows, iid = [], 0
    for p in DEVICE_PROFILES:
        for _ in range(N_PER_CLASS):
            iid += 1
            inst = dict(p)
            inst["ram_kb"] = round(jitter(p["ram_kb"], rng), 2)
            inst["latency_budget_ms"] = round(jitter(p["latency_budget_ms"], rng), 2)
            inst["energy_budget_mj"] = round(jitter(p["energy_budget_mj"], rng), 2)
            row = dict(instance_id=iid, device_class=p["device_id"], tier=p["tier"],
                       ram_kb=inst["ram_kb"], latency_budget_ms=inst["latency_budget_ms"],
                       energy_budget_mj=inst["energy_budget_mj"],
                       battery_powered=int(p["battery_powered"]), realtime=int(p["realtime"]),
                       min_security_level=p["min_security_level"])
            for fam in ("KEM", "SIG"):
                cands = lattice_candidates(table[p["tier"]], fam)
                row[f"{fam.lower()}_floor"] = select(inst, cands, "floor")[0]
                row[f"{fam.lower()}_feas"] = select(inst, cands, "fastest")[0]
            rows.append(row)
    with open("data/derived/instances.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f"wrote {len(rows)} instances ({len(DEVICE_PROFILES)} classes x {N_PER_CLASS})")
    from collections import Counter
    for col in ("kem_floor", "sig_floor", "kem_feas", "sig_feas"):
        print(f"  {col:10s}", dict(Counter(r[col] for r in rows)))
    mixed = {}
    for r in rows:
        mixed.setdefault(r["device_class"], set()).add((r["kem_feas"], r["sig_feas"]))
    print("  classes whose L_feas label varies across instances:",
          {k: sorted(v) for k, v in mixed.items() if len(v) > 1})


if __name__ == "__main__":
    main()
