"""Regenerates every figure in figures/ from results/*.json and data/derived/*.csv."""
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path

Path("figures").mkdir(exist_ok=True)
plt.rcParams.update({"font.size": 10, "figure.dpi": 150})


def fig_feasibility():
    df = pd.read_csv("data/derived/class_labels.csv")
    from device_profiles import V1_CLASSES
    df = df[df.device_id.isin(V1_CLASSES)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=False)
    for ax, fam in zip(axes, ("KEM", "SIG")):
        sub = df[df.family == fam].reset_index(drop=True)
        x = np.arange(len(sub))
        ratio = sub["latency_ratio"].values
        colors = ["#c0392b" if r > 1 else "#2e7d32" for r in ratio]
        ax.bar(x, ratio, color=colors)
        ax.axhline(1.0, color="black", linewidth=1, linestyle="--")
        ax.set_yscale("log")
        ax.set_xticks(x)
        ax.set_xticklabels(sub.device_id, rotation=35, ha="right", fontsize=8)
        ax.set_ylabel("effective latency / budget (log scale)")
        ax.set_title(f"{fam}: floor-rule pick vs device latency budget")
        for xi, r, lbl in zip(x, ratio, sub.label_floor):
            ax.text(xi, r, f"{lbl}\n{r:.2f}x", ha="center",
                    va="bottom" if r <= 1 else "bottom", fontsize=7, rotation=0)
    plt.tight_layout()
    plt.savefig("figures/feasibility_v1_classes.png")
    plt.close(fig)


def fig_loocv_vs_baselines():
    ev = json.load(open("results/evaluation.json"))
    fig, ax = plt.subplots(figsize=(3.5, 1.75))
    labels = ["RF", "const.", "floor", "1-NN", "LR"]
    for i, (fam, off) in enumerate([("KEM", -0.19), ("SIG", 0.19)]):
        r = ev[f"A_Lfloor_v1/{fam}"]["loocv"]
        vals = [r["rf"]["mean"], r["const"], r["floor"], r["knn1"], r["lr"]]
        errs = [r["rf"]["sd"], 0, 0, 0, 0]
        x = np.arange(len(labels)) + off
        ax.bar(x, vals, width=0.38, yerr=errs, capsize=3,
               label=f"{fam}",
               color="#4C72B0" if fam == "KEM" else "#DD8452")
    ax.set_xticks(np.arange(len(labels))); ax.set_xticklabels(labels)
    ax.set_ylabel("LOOCV accuracy", fontsize=8)
    ax.tick_params(labelsize=7)
    ax.legend(fontsize=6, loc="upper left")
    plt.tight_layout()
    plt.savefig("figures/loocv_vs_baselines.png", dpi=300)
    plt.close(fig)


def fig_holdout_seed_spread():
    ev = json.load(open("results/evaluation.json"))
    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    for fam, color in [("KEM", "#4C72B0"), ("SIG", "#DD8452")]:
        h = ev[f"A_Lfloor_v1/{fam}"]["holdout_v1"]
        ax.bar(fam, h["rf_mean"], yerr=h["rf_sd"], capsize=5, color=color, alpha=0.85)
        ax.scatter([fam], [h["rf_seed42"]], color="black", zorder=5, label="seed 42" if fam == "KEM" else None)
    ax.axhline(0.925, color="gray", linestyle=":", label="reported v1 headline (0.925/0.933)")
    ax.set_ylabel("device-class holdout accuracy")
    ax.set_title(f"Holdout accuracy across {ev['A_Lfloor_v1/KEM']['holdout_v1'].get('n_test','?')} "
                 "test instances, mean±sd over 50 seeds")
    ax.legend()
    plt.tight_layout()
    plt.savefig("figures/holdout_seed_spread.png")
    plt.close(fig)


def fig_m4_regions():
    import csv
    rows = list(csv.DictReader(open("data/derived/m4_sweep.csv")))
    grid = json.load(open("results/m4_analysis.json"))["grid"]
    rams, lats = grid["ram_kib"], grid["latency_ms"]
    code = {"UNSAT": 0, "m4fstack": 1, "m4f": 2, "clean": 3}
    from matplotlib.colors import ListedColormap
    cmap = ListedColormap(["#d9d9d9", "#4C72B0", "#DD8452", "#55A868"])
    fig, axes = plt.subplots(1, 3, figsize=(6.16, 1.65), sharey=True)
    for ax, floor in zip(axes, (1, 3, 5)):
        M = np.zeros((len(lats), len(rams)))
        for r in rows:
            if int(r["floor"]) != floor:
                continue
            impl = "UNSAT" if r["fastest"] == "UNSAT" else r["fastest"].split("/")[1]
            M[lats.index(float(r["latency_ms"]) if float(r["latency_ms"]) in lats else int(float(r["latency_ms"]))),
              rams.index(int(float(r["ram_kib"])))] = code[impl]
        ax.imshow(M, origin="lower", cmap=cmap, vmin=0, vmax=3, aspect="auto")
        ax.set_xticks(range(len(rams))); ax.set_xticklabels(rams, fontsize=6.5, rotation=90)
        ax.set_yticks(range(len(lats))); ax.set_yticklabels(lats, fontsize=6.5)
        ax.set_xlabel("RAM budget, KiB (grid values)", fontsize=7)
        ax.set_title(f"floor {floor}", fontsize=7.5)
    axes[0].set_ylabel("latency budget, ms\n(grid values)", fontsize=7)
    from matplotlib.patches import Patch
    fig.legend(handles=[Patch(color="#d9d9d9", label="UNSAT"), Patch(color="#4C72B0", label="m4fstack"),
                        Patch(color="#DD8452", label="m4f")],
               loc="upper center", ncol=3, fontsize=7, frameon=False, bbox_to_anchor=(0.5, 1.03))
    plt.tight_layout(rect=(0, 0, 1, 0.9), pad=0.3)
    plt.savefig("figures/m4_selection_regions.png", dpi=300)
    plt.close(fig)


def fig_feasibility_map():
    a = json.load(open("results/audit_sensitivity.json"))
    cases = {(r["device"], r["family"]): r for r in a["table"]}
    scales = sorted((float(k), v["unsat_cases"]) for k, v in a["budget_scaling"].items())
    mcu = [("RP2040", ["smart_meter", "industrial_gateway", "automotive_ecu", "protection_relay"]),
           ("M0+/32c (derived)", ["low_power_sensor", "medical_wearable", "asset_tracker", "smart_lock"])]
    added = {"asset_tracker", "smart_lock", "protection_relay"}
    native = ["mobile_phone", "edge_server", "enterprise_workstation", "cloud_server",
              "consumer_laptop", "archive_server"]
    code = {"latency": "L", "RAM": "R", "energy": "E"}
    cols = [d for _, ds in mcu for d in ds]
    fig, ax = plt.subplots(figsize=(3.5, 1.38))
    ok_col, bad_col = "#7fa7d6", "#5f5f5f"
    ncol = len(cols) + 1
    for j, dev in enumerate(cols + ["native"]):
        for i, fam in enumerate(("KEM", "SIG")):
            y = 1 - i
            if dev == "native":
                assert all(cases[(d, fam)]["label"] != "UNSAT" for d in native)
                face, txt, tc = ok_col, "all\nfeasible", "#1a1a1a"
            else:
                r = cases[(dev, fam)]
                if r["label"] != "UNSAT":
                    face, txt, tc = ok_col, r["label"].split("-")[-1], "#1a1a1a"
                else:
                    viol = "".join(code[v] for v in r["violations"].split("+"))
                    fix = next((k for k, u in scales if k > 1 and f"{dev}/{fam}" not in u), None)
                    face, tc = bad_col, "#ffffff"
                    txt = viol + "\n" + (f"\u00d7{fix:g}" if fix else ">\u00d710")
            ax.add_patch(plt.Rectangle((j + 0.04, y + 0.06), 0.92, 0.88, facecolor=face, edgecolor="none"))
            ax.text(j + 0.5, y + 0.5, txt, ha="center", va="center", fontsize=5.4 if dev == "native" else 6.3,
                    color=tc, linespacing=0.95)
    ax.set_xlim(0, ncol); ax.set_ylim(0, 2.55)
    ax.set_yticks([0.5, 1.5]); ax.set_yticklabels(["ML-DSA", "ML-KEM"], fontsize=6.8)
    labels = [d for d in cols] + ["6 classes"]
    ax.set_xticks([j + 0.5 for j in range(ncol)])
    ax.set_xticklabels(labels, fontsize=6.2, rotation=40, ha="right", rotation_mode="anchor")
    for t, d in zip(ax.get_xticklabels(), labels):
        if d in added:
            t.set_fontstyle("italic")
    ax.tick_params(length=0, pad=1.5)
    start = 0
    for name, ds in mcu + [("native", ["x"])]:
        end = start + len(ds)
        ax.plot([start + 0.1, end - 0.1], [2.12, 2.12], color="#444444", lw=0.7)
        ax.text((start + end) / 2, 2.2, name, ha="center", va="bottom", fontsize=6.5)
        start = end
    for spine in ax.spines.values():
        spine.set_visible(False)
    plt.tight_layout(pad=0.15)
    plt.savefig("figures/feasibility_map.png", dpi=300)
    plt.close(fig)


def fig_ablation():
    ab = json.load(open("results/ablation.json"))
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharey=True)
    for ax, fam in zip(axes, ("KEM", "SIG")):
        names = list(ab[fam].keys())
        means = [ab[fam][n]["loocv_mean"] for n in names]
        sds = [ab[fam][n]["loocv_sd"] for n in names]
        y = np.arange(len(names))
        ax.barh(y, means, xerr=sds, color="#4C72B0", capsize=3)
        ax.axvline(ab[fam]["full_features"]["loocv_mean"], color="black", linestyle="--", linewidth=1)
        ax.set_yticks(y); ax.set_yticklabels(names)
        ax.set_xlabel("LOOCV accuracy (mean±sd, 10 seeds)")
        ax.set_title(f"{fam}: feature-group ablation, v1 classes")
    plt.tight_layout()
    plt.savefig("figures/ablation_loocv.png")
    plt.close(fig)


if __name__ == "__main__":
    fig_feasibility()
    fig_loocv_vs_baselines()
    fig_holdout_seed_spread()
    fig_m4_regions()
    fig_feasibility_map()
    fig_ablation()
    print("wrote figures/*.png")
