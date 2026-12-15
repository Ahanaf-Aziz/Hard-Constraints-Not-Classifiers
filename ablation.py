"""Feature-group ablation on the floor-rule label (nine primary classes), random split and LOOCV.

Every ablation retrains from scratch; accuracy is averaged over N_SEEDS seeds.

Usage: python ablation.py N_SEEDS [KEM|SIG] [ABLATION,...]
Results merge into results/ablation.json.
"""
import json
import sys
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

from device_profiles import V1_CLASSES

N_SEEDS = int(sys.argv[1]) if len(sys.argv) > 1 else 20
ONLY_FAM = sys.argv[2] if len(sys.argv) > 2 else None
ONLY_ABL = sys.argv[3].split(",") if len(sys.argv) > 3 else None
ALL_FEATURES = ["ram_kb", "latency_budget_ms", "energy_budget_mj", "min_security_level",
                "battery_powered", "realtime", "tier_native", "tier_rp2040", "tier_m0plus_32cycle"]
LOG_FEATS = ["ram_kb", "latency_budget_ms", "energy_budget_mj"]
TIERS = ["native", "rp2040", "m0plus_32cycle"]
ABLATIONS = {
    "full_features": [], "no_min_security": ["min_security_level"],
    "no_tier": ["tier_native", "tier_rp2040", "tier_m0plus_32cycle"],
    "no_energy_budget": ["energy_budget_mj"], "no_latency_budget": ["latency_budget_ms"],
    "no_ram": ["ram_kb"], "no_battery_realtime": ["battery_powered", "realtime"],
}


def scale(train, test, cols):
    a, b = train.copy(), test.copy()
    for f in LOG_FEATS:
        if f not in cols:
            continue
        lo, hi = np.log1p(a[f]).min(), np.log1p(a[f]).max()
        span = hi - lo if hi > lo else 1.0
        a[f] = (np.log1p(a[f]) - lo) / span
        b[f] = (np.log1p(b[f]) - lo) / span
    if "min_security_level" in cols:
        for z in (a, b):
            z["min_security_level"] = (z["min_security_level"] - 1) / 4
    for t in TIERS:
        if f"tier_{t}" in cols:
            for z in (a, b):
                z[f"tier_{t}"] = (z["tier"] == t).astype(int)
    return a[cols].values, b[cols].values


def random_split_acc(df, target, cols, seeds):
    accs = []
    for s in seeds:
        tr, te = train_test_split(df, test_size=0.2, random_state=42, stratify=df[target])
        Xtr, Xte = scale(tr, te, cols)
        pred = RandomForestClassifier(n_estimators=200, random_state=s).fit(Xtr, tr[target]).predict(Xte)
        accs.append(float((pred == te[target]).mean()))
    return accs


def loocv_acc(df, target, cols, seeds):
    accs = []
    for s in seeds:
        hit = tot = 0
        for c in df.device_class.unique():
            tr, te = df[df.device_class != c], df[df.device_class == c]
            Xtr, Xte = scale(tr, te, cols)
            pred = RandomForestClassifier(n_estimators=200, random_state=s).fit(Xtr, tr[target]).predict(Xte)
            hit += int((pred == te[target]).sum()); tot += len(te)
        accs.append(hit / tot)
    return accs


def main():
    df = pd.read_csv("data/derived/instances.csv")
    v1 = df[df.device_class.isin(V1_CLASSES)].reset_index(drop=True)
    seeds = list(range(N_SEEDS))
    path = "results/ablation.json"
    out = json.load(open(path)) if __import__("os").path.exists(path) else {}
    tasks = [("kem_floor", "KEM"), ("sig_floor", "SIG")]
    if ONLY_FAM:
        tasks = [(t, f) for t, f in tasks if f == ONLY_FAM]
    for target, fam in tasks:
        out.setdefault(fam, {})
        for name, drop in ABLATIONS.items():
            if ONLY_ABL and name not in ONLY_ABL:
                continue
            cols = [c for c in ALL_FEATURES if c not in drop]
            r_acc = random_split_acc(v1, target, cols, seeds)
            g_acc = loocv_acc(v1, target, cols, seeds)
            out[fam][name] = {
                "dropped": drop, "n_features": len(cols),
                "random_split_mean": round(float(np.mean(r_acc)), 4),
                "loocv_mean": round(float(np.mean(g_acc)), 4),
                "loocv_sd": round(float(np.std(g_acc, ddof=1)), 4),
            }
        if "full_features" not in out[fam]:
            continue
        base = out[fam]["full_features"]["loocv_mean"]
        print(f"\n{fam}: LOOCV accuracy, mean over {N_SEEDS} seeds "
              f"(delta vs full_features={base:.4f})")
        for name, r in out[fam].items():
            print(f"  {name:22s} random={r['random_split_mean']:.4f}  "
                  f"loocv={r['loocv_mean']:.4f}±{r['loocv_sd']:.4f}  "
                  f"delta={r['loocv_mean']-base:+.4f}")
    json.dump(out, open(path, "w"), indent=1)
    print(f"\nwrote {path}")


if __name__ == "__main__":
    main()
