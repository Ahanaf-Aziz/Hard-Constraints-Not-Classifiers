"""Per-tier ML-KEM and ML-DSA cost tables (native, rp2040, m0plus_32cycle).

Sources: data/raw/benchmarks_native.csv (liboqs-python) and Chhetri, Dhakal
and Gautam, arXiv:2603.19340v6, campaign A (Tables IV, V and IX). The 32-cycle
tier scales RP2040 time by FACTOR_DEFAULT and keeps memory unchanged.

KEM cost = keygen + encapsulate + decapsulate; SIG cost = keygen + sign + verify.
Tail cost = the same sum with signing at its p99 (KEM tail = KEM cost).
RAM = Total RAM (peak stack + key, ciphertext and signature buffers).
Energy (MCU tiers only) = time x 79.2 mW.

Outputs: data/derived/mcu_published_ops.csv, data/derived/costs_lattice.csv
"""
import csv
import statistics
from pathlib import Path

import pqc_sizes as S

FACTOR_DEFAULT = 1.5                     # Chhetri et al., Sec. VI-E
FACTOR_SENSITIVITY = [1.31, 1.5, 1.6, 2.55, 4.10]   # Chhetri et al., Table XII range
RP2040_MW = 79.2                         # 3.3 V x 24 mA, RP2040 datasheet
SRC = "Chhetri et al., arXiv:2603.19340v6"

# Campaign A (-O3) means: algorithm, operation, mean_ms, cv_pct, source table
RP2040_OPS = [
    ("ML-KEM-512", "keygen", 9.94, 1.47, "IV"), ("ML-KEM-512", "encapsulate", 11.53, 0.17, "IV"),
    ("ML-KEM-512", "decapsulate", 14.23, 0.19, "IV"),
    ("ML-KEM-768", "keygen", 16.02, 0.53, "IV"), ("ML-KEM-768", "encapsulate", 18.58, 0.11, "IV"),
    ("ML-KEM-768", "decapsulate", 22.02, 0.07, "IV"),
    ("ML-KEM-1024", "keygen", 25.18, 0.45, "IV"), ("ML-KEM-1024", "encapsulate", 28.10, 0.06, "IV"),
    ("ML-KEM-1024", "decapsulate", 32.45, 0.06, "IV"),
    ("ML-DSA-44", "keygen", 39.8, 0.9, "V"), ("ML-DSA-44", "sign", 158.9, 67.8, "V"),
    ("ML-DSA-44", "verify", 44.0, 0.1, "V"),
    ("ML-DSA-65", "keygen", 68.4, 0.1, "V"), ("ML-DSA-65", "sign", 256.6, 73.5, "V"),
    ("ML-DSA-65", "verify", 72.2, 0.0, "V"),
    ("ML-DSA-87", "keygen", 114.3, 0.5, "V"), ("ML-DSA-87", "sign", 355.2, 66.0, "V"),
    ("ML-DSA-87", "verify", 120.2, 0.0, "V"),
]
# Signing p99: ML-DSA-44 from campaign B (n=10,000, -Os); ML-DSA-65/87 from campaign A (n=100), lower bounds
RP2040_SIGN_P99 = {
    "ML-DSA-44": (584.2, "Table VII, campaign B, n=10000, -Os build"),
    "ML-DSA-65": (952.8, "Table V, campaign A, n=100, lower bound"),
    "ML-DSA-87": (1124.5, "Table V, campaign A, n=100, lower bound"),
}
# Table IX: peak stack of the worst-case operation and Total RAM, KiB
RP2040_MEM = {
    "ML-KEM-512": (9.4, 12.6), "ML-KEM-768": (14.2, 18.9), "ML-KEM-1024": (20.0, 26.2),
    "ML-DSA-44": (50.6, 56.8), "ML-DSA-65": (77.6, 86.7), "ML-DSA-87": (119.6, 131.5),
}
# Table VIII classical baselines, transcribed for completeness, not used for selection
RP2040_CLASSICAL = [
    ("RSA-2048", "keygen", 215612.0, 48.6, "VIII (n=5, indicative only)"),
    ("RSA-2048", "encrypt", 139.7, 1.2, "VIII"),
    ("RSA-2048", "decrypt", 3393.0, 2.4, "VIII"),
    ("ECDSA-P256", "keygen", 83.6, 0.4, "VIII"),
    ("ECDSA-P256", "sign", 92.6, 0.4, "VIII"),
    ("ECDSA-P256", "verify", 321.4, 0.0, "VIII"),
    ("ECDH-P256", "full_key_agreement", 617.0, 0.4, "VIII (both keygens + 2 secret calcs)"),
]

KEM_OPS = ("keygen", "encapsulate", "decapsulate")
SIG_OPS = ("keygen", "sign", "verify")


def write_published_ops(path):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["algorithm", "operation", "mean_ms", "cv_pct", "source", "table", "campaign",
                    "p99_ms", "p99_note"])
        for a, op, m, cv, t in RP2040_OPS + RP2040_CLASSICAL:
            p99, note = RP2040_SIGN_P99.get(a, ("", "")) if op == "sign" else ("", "")
            w.writerow([a, op, m, cv, SRC, t, "A (-O3)", p99, note])


def rp2040_costs():
    ops = {(a, op): m for a, op, m, _, _ in RP2040_OPS}
    rows = []
    for alg in S.KEM_SETS:
        t = sum(ops[(alg, op)] for op in KEM_OPS)
        rows.append(dict(family="KEM", algorithm=alg, time_ms=t, tail_ms=t,
                         stack_kib=RP2040_MEM[alg][0], ram_kib=RP2040_MEM[alg][1],
                         wire_bytes=S.kem_wire_bytes(alg),
                         provenance=f"{SRC}: Tables IV, IX; campaign A"))
    for alg in S.MLDSA_SETS:
        t = sum(ops[(alg, op)] for op in SIG_OPS)
        p99, note = RP2040_SIGN_P99[alg]
        tail = ops[(alg, "keygen")] + p99 + ops[(alg, "verify")]
        rows.append(dict(family="SIG", algorithm=alg, time_ms=t, tail_ms=tail,
                         stack_kib=RP2040_MEM[alg][0], ram_kib=RP2040_MEM[alg][1],
                         wire_bytes=S.sig_wire_bytes(alg),
                         provenance=f"{SRC}: Tables V, IX; campaign A; tail {note}"))
    return rows


def native_costs(path="data/raw/benchmarks_native.csv"):
    """Median per operation. p99 is sorted[int(0.99*n)], the 991st of 1,000 values. tracemalloc memory is kept as api_buffer_kib and never used as a RAM constraint."""
    data = {}
    machines = set()
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            machines.add(r["machine"])
            data.setdefault((r["algorithm"], r["operation"]), {"t": [], "m": []})
            data[(r["algorithm"], r["operation"])]["t"].append(float(r["time_ms"]))
            data[(r["algorithm"], r["operation"])]["m"].append(float(r["memory_kb"]))

    def med(a, op): return statistics.median(data[(a, op)]["t"])
    def p99(a, op):
        xs = sorted(data[(a, op)]["t"]); return xs[min(len(xs) - 1, int(0.99 * len(xs)))]
    def buf(a, op): return statistics.median(data[(a, op)]["m"])

    rows = []
    tag = f"own liboqs 0.16.0 measurements, machine={'/'.join(sorted(machines))}, n=1000/op"
    for alg in S.KEM_SETS:
        rows.append(dict(family="KEM", algorithm=alg,
                         time_ms=sum(med(alg, op) for op in KEM_OPS),
                         tail_ms=sum(med(alg, op) for op in KEM_OPS),
                         stack_kib=None, ram_kib=None,
                         api_buffer_kib=max(buf(alg, op) for op in KEM_OPS),
                         wire_bytes=S.kem_wire_bytes(alg), provenance=tag))
    for alg in S.MLDSA_SETS:
        rows.append(dict(family="SIG", algorithm=alg,
                         time_ms=sum(med(alg, op) for op in SIG_OPS),
                         tail_ms=med(alg, "keygen") + p99(alg, "sign") + med(alg, "verify"),
                         stack_kib=None, ram_kib=None,
                         api_buffer_kib=max(buf(alg, op) for op in SIG_OPS),
                         wire_bytes=S.sig_wire_bytes(alg), provenance=tag))
    return rows


def lattice_cost_table(factor=FACTOR_DEFAULT):
    table = {"native": {}, "rp2040": {}, "m0plus_32cycle": {}}
    for r in native_costs():
        table["native"][r["algorithm"]] = dict(r, energy_mj=None, category=S.CATEGORY[r["algorithm"]])
    for r in rp2040_costs():
        r["category"] = S.CATEGORY[r["algorithm"]]
        table["rp2040"][r["algorithm"]] = dict(r, energy_mj=r["time_ms"] * RP2040_MW / 1000.0)
        slow = dict(r)
        slow["time_ms"] = r["time_ms"] * factor
        slow["tail_ms"] = r["tail_ms"] * factor
        slow["energy_mj"] = slow["time_ms"] * RP2040_MW / 1000.0
        slow["provenance"] = r["provenance"] + f"; time x{factor} (Sec. VI-E estimate, not measured); energy uses RP2040 power as a proxy"
        table["m0plus_32cycle"][r["algorithm"]] = slow
    return table


def main():
    Path("data/derived").mkdir(parents=True, exist_ok=True)
    write_published_ops("data/derived/mcu_published_ops.csv")
    table = lattice_cost_table()
    cols = ["tier", "family", "algorithm", "category", "time_ms", "tail_ms", "stack_kib",
            "ram_kib", "api_buffer_kib", "energy_mj", "wire_bytes", "provenance"]
    with open("data/derived/costs_lattice.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for tier, algs in table.items():
            for alg, c in algs.items():
                row = dict(c, tier=tier, category=S.CATEGORY[alg])
                for k in ("time_ms", "tail_ms", "energy_mj"):
                    if row.get(k) is not None:
                        row[k] = round(row[k], 4)
                w.writerow(row)
    print("wrote data/derived/costs_lattice.csv and data/derived/mcu_published_ops.csv")
    for tier, algs in table.items():
        for alg, c in algs.items():
            e = "" if c["energy_mj"] is None else f"{c['energy_mj']:.2f} mJ"
            ram = "n/a" if c["ram_kib"] is None else f"{c['ram_kib']:.1f} KiB"
            print(f"  {tier:15s} {alg:12s} time={c['time_ms']:9.3f} ms tail={c['tail_ms']:9.3f} ms RAM={ram:10s} {e}")


if __name__ == "__main__":
    main()
