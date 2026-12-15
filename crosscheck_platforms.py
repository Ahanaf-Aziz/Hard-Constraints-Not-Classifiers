"""Monotone-cost check on two platforms outside the audit (paper Section IV-A), and
the ML-KEM m4fstack vs m4fspeed comparison on Cortex-M4 (Section IV-D).

Cortex-M4: pqm4 commit 5e5cc76d, cycles at 24 MHz (ML-KEM from
data/raw/pqm4_benchmarks.csv, ML-DSA from data/derived/costs_m4.csv).
ESP32-C6: Karcz et al., PLOS ONE 21(8) e0355179, 2026, Tables 5 and 7
(mean of 100 runs, 160 MHz, liboqs 0.14.0), transcribed as printed.

Output: results/crosscheck.json
"""
import csv
import json
from pathlib import Path

import pqc_sizes as S

PQM4_CSV = "data/raw/pqm4_benchmarks.csv"
CLOCK_HZ = 24_000_000
KEM_OPS = ("keygen", "encaps", "decaps")
KEM_SETS = ["ML-KEM-512", "ML-KEM-768", "ML-KEM-1024"]
DSA_SETS = ["ML-DSA-44", "ML-DSA-65", "ML-DSA-87"]

# Karcz et al. 2026, Table 5 (ML-KEM) and Table 7 (ML-DSA), mean ms
ESP32C6 = {
    "ML-KEM-512": {"keygen": 103.153, "encaps": 106.640, "decaps": 129.405},
    "ML-KEM-768": {"keygen": 170.962, "encaps": 170.789, "decaps": 204.910},
    "ML-KEM-1024": {"keygen": 262.557, "encaps": 264.323, "decaps": 309.833},
    "ML-DSA-44": {"keygen": 395.362, "sign": 774.266, "verify": 379.340},
    "ML-DSA-65": {"keygen": 716.231, "sign": 1203.685, "verify": 664.805},
    "ML-DSA-87": {"keygen": 1232.915, "sign": 1735.696, "verify": 1184.768},
}


def min_ratio(values):
    return min(b / a for a, b in zip(values, values[1:]))


def check(series):
    out = {}
    for axis, vals in series.items():
        out[axis] = {"values": [round(v, 3) for v in vals],
                     "monotone": all(a <= b for a, b in zip(vals, vals[1:])),
                     "min_ratio": round(min_ratio(vals), 3)}
    return out


def pqm4_kem():
    speed, stack, section = {}, {}, None
    for r in csv.reader(open(PQM4_CSV)):
        if not r or not r[0]:
            continue
        if "Encapsulation [cycles] (mean)" in r:
            section = "speed"; continue
        if "Encapsulation [bytes]" in r:
            section = "stack"; continue
        if r[0] == "Scheme" or r[0].endswith("Schemes") or r[0].endswith("Evaluation"):
            if r[0] != "Scheme":
                section = None
            continue
        scheme = r[0].split(" (")[0]
        if not scheme.startswith("ml-kem"):
            continue
        name = "ML-KEM-" + scheme.split("-")[-1]
        if section == "speed":
            speed[(name, r[1])] = [float(r[2]), float(r[5]), float(r[8])]
        elif section == "stack":
            stack[(name, r[1])] = [float(r[2]), float(r[3]), float(r[4])]
    rows = {}
    for (name, impl), cyc in speed.items():
        peak = max(stack[(name, impl)])
        rows[(name, impl)] = {
            "time_ms": sum(cyc) / CLOCK_HZ * 1000,
            "peak_stack_bytes": peak,
            "ram_kib": (peak + S.kem_buffer_bytes(name)) / 1024,
        }
    return rows


def main():
    out = {"m4_mlkem": {}, "m4_mldsa": {}, "esp32c6": {}}
    kem = pqm4_kem()
    for impl in ("clean", "m4fspeed", "m4fstack"):
        out["m4_mlkem"][impl] = {
            "per_set": {s: {k: round(v, 3) for k, v in kem[(s, impl)].items()} for s in KEM_SETS},
            "check": check({"time_ms": [kem[(s, impl)]["time_ms"] for s in KEM_SETS],
                            "ram_kib": [kem[(s, impl)]["ram_kib"] for s in KEM_SETS]})}
    out["m4_mlkem"]["m4fstack_vs_m4fspeed"] = {
        s: {"time_ratio": round(kem[(s, "m4fstack")]["time_ms"] / kem[(s, "m4fspeed")]["time_ms"], 4),
            "stack_ratio": round(kem[(s, "m4fspeed")]["peak_stack_bytes"]
                                 / kem[(s, "m4fstack")]["peak_stack_bytes"], 3)}
        for s in KEM_SETS}

    m4 = {}
    for r in csv.DictReader(open("data/derived/costs_m4.csv")):
        if r["family"] == "ML-DSA":
            m4[(r["algorithm"], r["implementation"])] = (float(r["time_ms"]), float(r["ram_kib"]))
    for impl in ("clean", "m4f", "m4fstack"):
        out["m4_mldsa"][impl] = check({"time_ms": [m4[(s, impl)][0] for s in DSA_SETS],
                                       "ram_kib": [m4[(s, impl)][1] for s in DSA_SETS]})

    kem_ex = [sum(ESP32C6[s].values()) for s in KEM_SETS]
    dsa_ex = [sum(ESP32C6[s].values()) for s in DSA_SETS]
    per_op = {f"KEM/{op}": [ESP32C6[s][op] for s in KEM_SETS] for op in KEM_OPS}
    per_op.update({f"SIG/{op}": [ESP32C6[s][op] for s in DSA_SETS] for op in ("keygen", "sign", "verify")})
    out["esp32c6"] = {"full_exchange": check({"KEM": kem_ex, "SIG": dsa_ex}),
                      "per_operation": check(per_op)}

    all_ratios = []
    for impl, v in out["m4_mlkem"].items():
        if impl != "m4fstack_vs_m4fspeed":
            all_ratios += [a["min_ratio"] for a in v["check"].values()]
    for v in out["m4_mldsa"].values():
        all_ratios += [a["min_ratio"] for a in v.values()]
    out["summary"] = {
        "m4_all_monotone": all(a["monotone"] for impl, v in out["m4_mlkem"].items()
                               if impl != "m4fstack_vs_m4fspeed" for a in v["check"].values())
                           and all(a["monotone"] for v in out["m4_mldsa"].values() for a in v.values()),
        "m4_min_ratio": min(all_ratios),
        "esp32c6_all_monotone": all(a["monotone"] for g in out["esp32c6"].values() for a in g.values()),
        "esp32c6_min_ratio_full_exchange": min(a["min_ratio"] for a in out["esp32c6"]["full_exchange"].values()),
        "esp32c6_min_ratio_per_operation": min(a["min_ratio"] for a in out["esp32c6"]["per_operation"].values()),
    }
    Path("results").mkdir(exist_ok=True)
    json.dump(out, open("results/crosscheck.json", "w"), indent=1)
    print(json.dumps(out["summary"], indent=1))
    print(json.dumps(out["m4_mlkem"]["m4fstack_vs_m4fspeed"], indent=1))
    for impl in ("clean", "m4fspeed", "m4fstack"):
        print(impl, out["m4_mlkem"][impl]["per_set"])


if __name__ == "__main__":
    main()
