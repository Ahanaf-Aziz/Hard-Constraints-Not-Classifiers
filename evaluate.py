"""Learned selectors against baselines (paper Sections IV-A and IV-C).

A: floor-rule label, nine primary classes: random 80/20 split (diagnostic),
   two-class holdout and LOOCV.
B: feasibility label, all 14 classes: LOOCV and LOCO.
Predictors: RF (200 trees, N_SEEDS seeds), logistic regression, 1-NN, MLP
(random split only), training-majority constant, floor rule and exact solver.
Scaling is fitted on the training rows of each fold.

Usage: python evaluate.py N_SEEDS [A|B-KEM|B-SIG|all]
Blocks merge into results/evaluation.json.
"""
import json
import sys
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from collections import Counter
from sklearn.model_selection import train_test_split

import build_cost_tables as B
from device_profiles import DEVICE_PROFILES, V1_CLASSES
from select_pqc import select, lattice_candidates

N_SEEDS = int(sys.argv[1]) if len(sys.argv) > 1 else 20
PART = sys.argv[2] if len(sys.argv) > 2 else "all"
N_SEEDS_HOLDOUT = 50
FEATURES = ["ram_kb", "latency_budget_ms", "energy_budget_mj", "min_security_level",
            "battery_powered", "realtime", "tier_native", "tier_rp2040", "tier_m0plus_32cycle"]
LOG_FEATS = ["ram_kb", "latency_budget_ms", "energy_budget_mj"]
TIERS = ["native", "rp2040", "m0plus_32cycle"]
FLOOR_SET = {"KEM": {1: "ML-KEM-512", 3: "ML-KEM-768", 5: "ML-KEM-1024"},
             "SIG": {1: "ML-DSA-44", 3: "ML-DSA-65", 5: "ML-DSA-87"}}


LABEL_ORDER = ["ML-KEM-512", "ML-KEM-768", "ML-KEM-1024",
               "ML-DSA-44", "ML-DSA-65", "ML-DSA-87", "UNSAT"]


def majority(labels):
    """Training-majority label; ties go to the lowest category, UNSAT last."""
    counts = Counter(labels)
    top = max(counts.values())
    return min((l for l, c in counts.items() if c == top), key=LABEL_ORDER.index)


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


def solver_predict(test, fam, table):
    prof = {p["device_id"]: p for p in DEVICE_PROFILES}
    out = []
    for _, r in test.iterrows():
        p = dict(prof[r["device_class"]])
        p.update(ram_kb=r["ram_kb"], latency_budget_ms=r["latency_budget_ms"],
                 energy_budget_mj=r["energy_budget_mj"])
        out.append(select(p, lattice_candidates(table[p["tier"]], fam), "fastest")[0])
    return np.array(out)


def baselines(tr, te, target, fam, table):
    Xtr, Xte = scale(tr, te)
    ytr, yte = tr[target].values, te[target].values
    res = {
        "const": (np.array([majority(ytr)] * len(te)) == yte),
        "floor": (te["min_security_level"].map(FLOOR_SET[fam]).values == yte),
        "knn1": (KNeighborsClassifier(1).fit(Xtr, ytr).predict(Xte) == yte),
        "lr": (LogisticRegression(max_iter=5000).fit(Xtr, ytr).predict(Xte) == yte)
              if len(set(ytr)) > 1 else (np.array([ytr[0]] * len(te)) == yte),
        "solver": (solver_predict(te, fam, table) == yte),
    }
    return res, Xtr, Xte, ytr, yte


def run_folds(df, target, fam, folds, table, n_seeds):
    n = 0
    hits = {k: 0 for k in ("const", "floor", "knn1", "lr", "solver")}
    rf_hits = np.zeros(n_seeds)
    per_fold = {}
    for name, mask in folds:
        tr, te = df[~mask], df[mask]
        res, Xtr, Xte, ytr, yte = baselines(tr, te, target, fam, table)
        for k in hits:
            hits[k] += int(res[k].sum())
        fold_rf = []
        for s in range(n_seeds):
            pred = RandomForestClassifier(n_estimators=200, random_state=s).fit(Xtr, ytr).predict(Xte)
            h = int((pred == yte).sum()); rf_hits[s] += h; fold_rf.append(h / len(te))
        per_fold[name] = {"n": len(te), "true_labels": pd.Series(yte).value_counts().to_dict(),
                          "rf_mean": round(float(np.mean(fold_rf)), 4),
                          **{k: round(float(res[k].mean()), 4) for k in hits}}
        n += len(te)
    acc = rf_hits / n
    return {"n_test_total": n,
            "rf": {"n_seeds": n_seeds, "mean": round(float(acc.mean()), 4),
                   "sd": round(float(acc.std(ddof=1)), 4), "min": round(float(acc.min()), 4),
                   "max": round(float(acc.max()), 4), "seed42_or_first": None},
            **{k: round(v / n, 4) for k, v in hits.items()}, "per_fold": per_fold}


def main():
    table = B.lattice_cost_table(B.FACTOR_DEFAULT)
    df = pd.read_csv("data/derived/instances.csv")
    import os
    path = "results/evaluation.json"
    out = json.load(open(path)) if (PART != "all" and os.path.exists(path)) else {}
    out["config"] = {"n_seeds": N_SEEDS, "n_seeds_holdout": N_SEEDS_HOLDOUT,
                     "n_estimators": 200, "jitter_sd": 0.15, "instance_seed": 42}

    v1 = df[df.device_class.isin(V1_CLASSES)].reset_index(drop=True)
    for fam, target in ((("KEM", "kem_floor"), ("SIG", "sig_floor")) if PART in ("all", "A") else ()):
        res = {}
        tr, te = train_test_split(v1, test_size=0.2, random_state=42, stratify=v1[target])
        Xtr, Xte = scale(tr, te)
        d = np.sqrt(((Xte[:, None, :] - Xtr[None, :, :]) ** 2).sum(-1)).min(1)
        res["random_split"] = {
            "rf_seed42": float((RandomForestClassifier(n_estimators=200, random_state=42)
                                .fit(Xtr, tr[target]).predict(Xte) == te[target]).mean()),
            "knn1": float((KNeighborsClassifier(1).fit(Xtr, tr[target]).predict(Xte) == te[target]).mean()),
            "lr": float((LogisticRegression(max_iter=5000).fit(Xtr, tr[target]).predict(Xte) == te[target]).mean()),
            "mlp16": float((MLPClassifier(hidden_layer_sizes=(16,), max_iter=2000, random_state=42)
                            .fit(Xtr, tr[target]).predict(Xte) == te[target]).mean()),
            "nn_distance_median": round(float(np.median(d)), 4)}
        mask = v1.device_class.isin(["industrial_gateway", "edge_server"])
        tr, te = v1[~mask], v1[mask]
        Xtr, Xte = scale(tr, te)
        accs = [float((RandomForestClassifier(n_estimators=200, random_state=s).fit(Xtr, tr[target])
                       .predict(Xte) == te[target]).mean()) for s in list(range(N_SEEDS_HOLDOUT))]
        s42 = float((RandomForestClassifier(n_estimators=200, random_state=42).fit(Xtr, tr[target])
                     .predict(Xte) == te[target]).mean())
        res["holdout_v1"] = {"n_test": int(mask.sum()), "rf_seed42": round(s42, 4),
                             "rf_mean": round(float(np.mean(accs)), 4),
                             "rf_sd": round(float(np.std(accs, ddof=1)), 4),
                             "rf_min": round(min(accs), 4), "rf_median": round(float(np.median(accs)), 4),
                             "rf_max": round(max(accs), 4),
                             "frac_seeds_ge_0.925": round(float(np.mean(np.array(accs) >= 0.925)), 3),
                             "const": float((te[target] == majority(tr[target])).mean()),
                             "floor": float((te.min_security_level.map(FLOOR_SET[fam]) == te[target]).mean())}
        folds = [(c, (v1.device_class == c).values) for c in V1_CLASSES]
        res["loocv"] = run_folds(v1, target, fam, folds, table, N_SEEDS)
        out[f"A_Lfloor_v1/{fam}"] = res
        print(f"A {fam}: holdout seed42={s42:.4f} mean={np.mean(accs):.4f}  LOOCV rf={res['loocv']['rf']['mean']} "
              f"const={res['loocv']['const']} floor={res['loocv']['floor']}", flush=True)

    combos = sorted({(p["tier"], p["min_security_level"]) for p in DEVICE_PROFILES})
    b_tasks = [("KEM", "kem_feas"), ("SIG", "sig_feas")]
    if PART == "B-KEM":
        b_tasks = b_tasks[:1]
    elif PART == "B-SIG":
        b_tasks = b_tasks[1:]
    elif PART == "A":
        b_tasks = []
    for fam, target in b_tasks:
        res = {}
        folds = [(p["device_id"], (df.device_class == p["device_id"]).values) for p in DEVICE_PROFILES]
        res["loocv"] = run_folds(df, target, fam, folds, table, N_SEEDS)
        folds = [(f"{t}/L{f}", ((df.tier == t) & (df.min_security_level == f)).values) for t, f in combos]
        res["loco"] = run_folds(df, target, fam, folds, table, N_SEEDS)
        out[f"B_Lfeas_all/{fam}"] = res
        for proto in ("loocv", "loco"):
            r = res[proto]
            print(f"B {fam} {proto}: rf={r['rf']['mean']}±{r['rf']['sd']} const={r['const']} floor={r['floor']} "
                  f"knn1={r['knn1']} lr={r['lr']} solver={r['solver']}", flush=True)

    json.dump(out, open(path, "w"), indent=1, default=str)
    print("wrote results/evaluation.json")


if __name__ == "__main__":
    main()
