"""Cortex-M4 cost table from pqm4 (commit 5e5cc76d, NUCLEO-L4R5ZI), cycles converted to ms at 24 MHz.

Rows: ML-DSA-44/65/87 in clean, m4f and m4fstack, and SPHINCS+-SHA2 simple
(clean). SPHINCS+ v3.1 is the scheme FIPS 205 was derived from; these rows are
not SLH-DSA measurements.
time = keygen + sign + verify; RAM = worst-operation peak stack + pk + sk + sig;
wire = signature bytes.

Output: data/derived/costs_m4.csv
"""
import csv
from pathlib import Path

import pqc_sizes as S

PQM4_CSV = "data/raw/pqm4_benchmarks.csv"
PQM4_COMMIT = "5e5cc76d0b072ee7077e58afcbc619a1a67a53b4"
CLOCK_HZ = 24_000_000

SCHEMES = {
    "ml-dsa-44": ("ML-DSA-44", "ML-DSA-44"), "ml-dsa-65": ("ML-DSA-65", "ML-DSA-65"),
    "ml-dsa-87": ("ML-DSA-87", "ML-DSA-87"),
    "sphincs-sha2-128s-simple": ("SPHINCS+-128s", "SLH-DSA-128s"),
    "sphincs-sha2-128f-simple": ("SPHINCS+-128f", "SLH-DSA-128f"),
    "sphincs-sha2-192s-simple": ("SPHINCS+-192s", "SLH-DSA-192s"),
    "sphincs-sha2-192f-simple": ("SPHINCS+-192f", "SLH-DSA-192f"),
    "sphincs-sha2-256s-simple": ("SPHINCS+-256s", "SLH-DSA-256s"),
    "sphincs-sha2-256f-simple": ("SPHINCS+-256f", "SLH-DSA-256f"),
}
IMPLS = {"ML-DSA": ("clean", "m4f", "m4fstack"), "SPHINCS+": ("clean",)}


def parse_pqm4(path=PQM4_CSV):
    speed, stack, section = {}, {}, None
    for r in csv.reader(open(path)):
        if not r or not r[0]:
            continue
        if "Sign [cycles] (mean)" in r:
            section = "speed"; continue
        if "Sign [bytes]" in r:
            section = "stack"; continue
        if r[0] == "Scheme" or r[0].endswith("Schemes") or r[0].endswith("Evaluation"):
            if r[0] != "Scheme":
                section = None
            continue
        scheme = r[0].split(" (")[0]
        if scheme not in SCHEMES or len(r) < 5:
            continue
        key = (scheme, r[1])
        if section == "speed" and len(r) > 8 and r[8]:
            speed[key] = dict(keygen=float(r[2]), sign=float(r[5]), sign_max=float(r[7]),
                              verify=float(r[8]))
        elif section == "stack" and r[2] and r[3] and r[4]:
            stack[key] = dict(keygen=float(r[2]), sign=float(r[3]), verify=float(r[4]))
    return speed, stack


def m4_costs():
    speed, stack = parse_pqm4()
    rows = []
    for scheme, (label, size_key) in SCHEMES.items():
        fam = "ML-DSA" if label.startswith("ML-DSA") else "SPHINCS+"
        for impl in IMPLS[fam]:
            sp, st = speed[(scheme, impl)], stack[(scheme, impl)]
            ms = lambda c: c / CLOCK_HZ * 1000
            peak = max(st.values())
            rows.append(dict(
                family=fam, algorithm=label, implementation=impl, category=S.CATEGORY[size_key],
                keygen_ms=ms(sp["keygen"]), sign_ms=ms(sp["sign"]), sign_max_ms=ms(sp["sign_max"]),
                verify_ms=ms(sp["verify"]),
                time_ms=ms(sp["keygen"] + sp["sign"] + sp["verify"]),
                peak_stack_kib=peak / 1024,
                ram_kib=(peak + S.sig_buffer_bytes(size_key, "both")) / 1024,
                wire_bytes=S.sig_wire_bytes(size_key),
                provenance=f"pqm4 {PQM4_COMMIT[:8]}, NUCLEO-L4R5ZI, {impl}, cycles at 24 MHz"))
    return rows


def main():
    Path("data/derived").mkdir(parents=True, exist_ok=True)
    rows = m4_costs()
    with open("data/derived/costs_m4.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})
    print("wrote data/derived/costs_m4.csv")
    for r in rows:
        print(f"  {r['algorithm']:14s} {r['implementation']:9s} cat{r['category']} "
              f"time={r['time_ms']:11.1f} ms  RAM={r['ram_kib']:6.1f} KiB  sig={r['wire_bytes']} B")


if __name__ == "__main__":
    main()
