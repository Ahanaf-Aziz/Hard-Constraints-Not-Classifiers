"""Learning controls and data-seed variation (paper Sections IV-A and IV-C).

1. Floor-only decision tree on the floor-rule label (nine classes, LOOCV).
2. RF on the feasibility label (LOOCV and LOCO) whose features are the floor
   and log(budget / cost) for each parameter set on latency, RAM and energy,
   i.e. the solver's own inputs.
3. The 840 instances regenerated with data seeds 0..N_DATA-1, N_RF RF seeds each.

Usage: python controls.py N_DATA N_RF
Output: results/controls.json
"""
import json
import math
import random
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier

import build_cost_tables as B
from device_profiles import DEVICE_PROFILES, V1_CLASSES
from select_pqc import select, lattice_candidates

N_DATA = int(sys.argv[1]) if len(sys.argv) > 1 else 10
N_RF = int(sys.argv[2]) if len(sys.argv) > 2 else 5
N_RF_MARGIN = 20
FEATURES = ["ram_kb", "latency_budget_ms", "energy_budget_mj", "min_security_level",
            "battery_powered", "realtime", "tier_native", "tier_rp2040", "tier_m0plus_32cycle"]
LOG_FEATS = ["ram_kb", "latency_budget_ms", "energy_budget_mj"]
TIERS = ["native", "rp2040", "m0plus_32cycle"]
SETS = {"KEM": ["ML-KEM-512", "ML-KEM-768", "ML-KEM-1024"],
        "SIG": ["ML-DSA-44", "ML-DSA-65", "ML-DSA-87"]}
UNMODELLED = 10.0   # log-margin for an axis not modelled on a tier


def make_instances(seed, table):
    """Same generator as generate_instances.py, with a different seed."""
    rng = random.Random(seed)
    rows = []
    for p in DEVICE_PROFILES:
        for _ in range(60):
            inst = dict(p)
            for k in ("ram_kb", "latency_budget_ms", "energy_budget_mj"):
                inst[k] = round(max(rng.gauss(p[k], p[k] * 0.15), p[k] * 0.5), 2)
            row = dict(device_class=p["device_id"], tier=p["tier"], ram_kb=inst["ram_kb"],
                       latency_budget_ms=inst["latency_budget_ms"],
                       energy_budget_mj=inst["energy_budget_mj"],
                       battery_powered=int(p["battery_powered"]), realtime=int(p["realtime"]),
                       min_security_level=p["min_security_level"])
            for fam in ("KEM", "SIG"):
                cands = lattice_candidates(table[p["tier"]], fam)
                row[f"{fam.lower()}_floor"] = select(inst, cands, "floor")[0]
                row[f"{fam.lower()}_feas"] = select(inst, cands, "fastest")[0]
            rows.append(row)
    return pd.DataFrame(rows)


def scale(train, test):
    a, b = train.copy(), test.copy()
    for f in LOG_FEATS:
        lo, hi = np.log1p(a[f]).min(), np.log1p(a[f]).max()
        span = hi - lo if hi > lo else 1.0
        a[f] = (np.log1p(a[f]) - lo) / span
        b[f] = (np.log1p(b[f]) - lo) / span
    for z in (a, b):
        z["min_security_level"] = (z["min_security_level"] - 1) / 4
        for t in TIERS:
            z[f"tier_{t}"] = (z["tier"] == t).astype(int)
    return a[FEATURES].values, b[FEATURES].values


def margin_features(df, fam, table):
    X = []
    for _, r in df.iterrows():
        row = [(r["min_security_level"] - 1) / 4]
        for a in SETS[fam]:
            c = table[r["tier"]][a]
            lat = c["tail_ms"] if r["realtime"] else c["time_ms"]
            row.append(math.log(r["latency_budget_ms"] / lat))
            row.append(UNMODELLED if c["ram_kib"] is None else math.log(r["ram_kb"] / c["ram_kib"]))
            row.append(UNMODELLED if c["energy_mj"] is None else math.log(r["energy_budget_mj"] / c["energy_mj"]))
        X.append(row)
    return np.array(X)


def rf_pooled(df, target, folds, n_seeds, X=None):
    hits = np.zeros(n_seeds); n = 0
    for mask in folds:
        tr, te = df[~mask], df[mask]
        if X is None:
            Xtr, Xte = scale(tr, te)
        else:
            Xtr, Xte = X[~mask], X[mask]
        for s in range(n_seeds):
            pred = RandomForestClassifier(n_estimators=200, random_state=s, n_jobs=-1).fit(
                Xtr, tr[target]).predict(Xte)
            hits[s] += (pred == te[target].values).sum()
        n += mask.sum()
    return hits / n


def folds_loocv(df, classes):
    return [(df.device_class == c).values for c in classes]


def folds_loco(df):
    combos = sorted({(p["tier"], p["min_security_level"]) for p in DEVICE_PROFILES})
    return [((df.tier == t) & (df.min_security_level == f)).values for t, f in combos]


def main():
    table = B.lattice_cost_table(B.FACTOR_DEFAULT)
    out = {"config": {"n_data_seeds": N_DATA, "n_rf_seeds_per_data_seed": N_RF,
                      "n_rf_seeds_margin": N_RF_MARGIN, "n_estimators": 200}}
    df = pd.read_csv("data/derived/instances.csv")
    v1 = df[df.device_class.isin(V1_CLASSES)].reset_index(drop=True)

    ft = {}
    for fam, target in (("KEM", "kem_floor"), ("SIG", "sig_floor")):
        hit = 0
        for mask in folds_loocv(v1, V1_CLASSES):
            tr, te = v1[~mask], v1[mask]
            clf = DecisionTreeClassifier(random_state=0).fit(tr[["min_security_level"]], tr[target])
            hit += (clf.predict(te[["min_security_level"]]) == te[target].values).sum()
        ft[fam] = round(hit / len(v1), 4)
    out["floor_only_tree_Lfloor_loocv"] = ft
    print("floor-only tree", ft, flush=True)

    mg = {}
    for fam, target in (("KEM", "kem_feas"), ("SIG", "sig_feas")):
        X = margin_features(df, fam, table)
        mg[fam] = {}
        for proto, folds in (("loocv", folds_loocv(df, [p["device_id"] for p in DEVICE_PROFILES])),
                             ("loco", folds_loco(df))):
            acc = rf_pooled(df, target, folds, N_RF_MARGIN, X)
            mg[fam][proto] = {"mean": round(float(acc.mean()), 4), "sd": round(float(acc.std(ddof=1)), 4)}
    out["margin_rf_Lfeas"] = mg
    print("margin RF", mg, flush=True)

    per_seed = []
    for ds in range(N_DATA):
        d = make_instances(ds, table)
        d1 = d[d.device_class.isin(V1_CLASSES)].reset_index(drop=True)
        rec = {"data_seed": ds}
        for fam in ("KEM", "SIG"):
            f = fam.lower()
            rec[f"A_{fam}_loocv"] = float(rf_pooled(d1, f"{f}_floor", folds_loocv(d1, V1_CLASSES), N_RF).mean())
            rec[f"B_{fam}_loocv"] = float(rf_pooled(
                d, f"{f}_feas", folds_loocv(d, [p["device_id"] for p in DEVICE_PROFILES]), N_RF).mean())
            rec[f"B_{fam}_loco"] = float(rf_pooled(d, f"{f}_feas", folds_loco(d), N_RF).mean())
        rec["n_sig_unsat"] = int((d.sig_feas == "UNSAT").sum())
        rec["n_smart_lock_sig_unsat"] = int(((d.device_class == "smart_lock") & (d.sig_feas == "UNSAT")).sum())
        per_seed.append(rec)
        print(rec, flush=True)
    summ = {}
    for k in per_seed[0]:
        if k == "data_seed":
            continue
        v = np.array([r[k] for r in per_seed], dtype=float)
        summ[k] = {"mean": round(float(v.mean()), 4), "sd": round(float(v.std(ddof=1)), 4),
                   "min": round(float(v.min()), 4), "max": round(float(v.max()), 4)}
    out["data_seed_variation"] = {"per_seed": per_seed, "summary": summ}
    json.dump(out, open("results/controls.json", "w"), indent=1)
    print("wrote results/controls.json")


if __name__ == "__main__":
    main()
