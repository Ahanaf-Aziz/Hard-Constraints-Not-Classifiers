"""Robustness of the feasibility audit (paper Section IV-B).

Counts come from the solver on the 14 nominal classes: "v1" is the nine primary
classes (18 cases) and "all" is the 14 classes (28 cases).
Roles: SIG signer = sign, verifier = verify; KEM responder = encapsulate,
initiator = keygen + decapsulate. RAM stays Total RAM for every role.
The lean-RAM rows are a proxy (pqm4 m4fstack Total RAM and its M4 slowdown over
clean), not an M0+ port.

Output: results/audit_sensitivity.json
"""
import copy
import csv
import json
import random
import statistics

import build_cost_tables as B
from device_profiles import DEVICE_PROFILES, V1_CLASSES
from select_pqc import select, lattice_candidates, violations, UNSAT

FAM = ("KEM", "SIG")
OPS = {"KEM": ("keygen", "encapsulate", "decapsulate"), "SIG": ("keygen", "sign", "verify")}
ROLE_OPS = {"full": None,
            "SIG": {"signer": ("sign",), "verifier": ("verify",)},
            "KEM": {"responder": ("encapsulate",), "initiator": ("keygen", "decapsulate")}}
SCALES = [0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0]


def count(table, profiles=DEVICE_PROFILES, use=("latency", "RAM", "energy"), fams=FAM):
    res = []
    for p in profiles:
        for fam in fams:
            lab = select(p, lattice_candidates(table[p["tier"]], fam), "fastest", use=use)[0]
            res.append((p["device_id"], fam, lab))
    v1 = [r for r in res if r[0] in V1_CLASSES]
    return {"unsat_v1": sum(r[2] == UNSAT for r in v1), "n_v1": len(v1),
            "unsat_all": sum(r[2] == UNSAT for r in res), "n_all": len(res),
            "unsat_cases": [f"{a}/{b}" for a, b, c in res if c == UNSAT]}


def per_op_tables():
    ops = {(a, op): m for a, op, m, _, _ in B.RP2040_OPS}
    native = {}
    with open("data/raw/benchmarks_native.csv", newline="") as f:
        for r in csv.DictReader(f):
            native.setdefault((r["algorithm"], r["operation"]), []).append(float(r["time_ms"]))
    return ops, native


def role_table(role_ops_by_fam, factor=B.FACTOR_DEFAULT):
    base = B.lattice_cost_table(factor)
    ops, native = per_op_tables()
    t = copy.deepcopy(base)
    for tier, algs in t.items():
        for a, c in algs.items():
            role = role_ops_by_fam[c["family"]]
            if tier == "native":
                xs = {op: sorted(native[(a, op)]) for op in role}
                med = sum(statistics.median(v) for v in xs.values())
                tail = sum(v[int(0.99 * len(v))] if op == "sign" else statistics.median(v)
                           for op, v in xs.items())
            else:
                mult = 1.0 if tier == "rp2040" else factor
                med = sum(ops[(a, op)] for op in role) * mult
                tail = sum((B.RP2040_SIGN_P99[a][0] if op == "sign" else ops[(a, op)]) for op in role) * mult
            c["time_ms"], c["tail_ms"] = med, tail
            if c["energy_mj"] is not None:
                c["energy_mj"] = med * B.RP2040_MW / 1000.0
    return t


def min_ratios(table):
    out = {}
    for tier, algs in table.items():
        for fam in FAM:
            rows = sorted([c for c in algs.values() if c["family"] == fam], key=lambda c: c["category"])
            for axis in ("time_ms", "tail_ms", "ram_kib", "energy_mj", "wire_bytes"):
                vals = [c[axis] for c in rows]
                if None in vals:
                    continue
                out[f"{tier}/{fam}/{axis}"] = min(b / a for a, b in zip(vals, vals[1:]))
    return out


def scaled_profiles(s):
    out = []
    for p in DEVICE_PROFILES:
        q = dict(p)
        for k in ("ram_kb", "latency_budget_ms", "energy_budget_mj"):
            q[k] = p[k] * s
        out.append(q)
    return out


def main():
    table = B.lattice_cost_table(B.FACTOR_DEFAULT)
    out = {"baseline": count(table)}

    base = set(out["baseline"]["unsat_cases"])
    out["multiplier_new_unsat"] = {
        str(f): sorted(set(count(B.lattice_cost_table(f))["unsat_cases"]) - base) for f in B.FACTOR_SENSITIVITY}

    roles, role_margin = {}, {}
    for sig_role in ("signer", "verifier", "full"):
        for kem_role in ("responder", "initiator", "full"):
            r = {"SIG": OPS["SIG"] if sig_role == "full" else ROLE_OPS["SIG"][sig_role],
                 "KEM": OPS["KEM"] if kem_role == "full" else ROLE_OPS["KEM"][kem_role]}
            c = count(role_table(r))
            roles[f"SIG={sig_role}/KEM={kem_role}"] = c
            role_margin[f"SIG={sig_role}/KEM={kem_role}"] = round(min(min_ratios(role_table(r)).values()), 3)
    out["roles"] = roles
    fam_role = {}
    for fam, rr in (("SIG", ("signer", "verifier")), ("KEM", ("responder", "initiator"))):
        for role in rr:
            r = {"SIG": OPS["SIG"], "KEM": OPS["KEM"]}
            r[fam] = ROLE_OPS[fam][role]
            fam_role[f"{fam}/{role}"] = count(role_table(r), fams=(fam,))
        fam_role[f"{fam}/full"] = count(table, fams=(fam,))
    out["roles_by_family"] = fam_role

    out["budget_scaling"] = {str(s): {k: v for k, v in count(table, scaled_profiles(s)).items()
                                      if k != "unsat_cases"} | {"unsat_cases": count(table, scaled_profiles(s))["unsat_cases"]}
                             for s in SCALES}

    half = [dict(p, ram_kb=132) if p["tier"] == "rp2040" else p for p in DEVICE_PROFILES]
    out["rp2040_ram_132"] = count(table, half)

    o3 = copy.deepcopy(table)
    ops, _ = per_op_tables()
    for tier in ("rp2040", "m0plus_32cycle"):
        mult = 1.0 if tier == "rp2040" else B.FACTOR_DEFAULT
        c = o3[tier]["ML-DSA-44"]
        c["tail_ms"] = (ops[("ML-DSA-44", "keygen")] + 489.4 + ops[("ML-DSA-44", "verify")]) * mult
    out["o3_tail_mldsa44"] = count(o3)

    m4 = {(r["algorithm"], r["implementation"]): r for r in csv.DictReader(open("data/derived/costs_m4.csv"))}
    lean = copy.deepcopy(table)
    ratios = {}
    for a in ("ML-DSA-44", "ML-DSA-65", "ML-DSA-87"):
        tr = float(m4[(a, "m4fstack")]["time_ms"]) / float(m4[(a, "clean")]["time_ms"])
        ratios[a] = {"time_ratio_m4fstack_over_clean": round(tr, 3),
                     "ram_kib_m4fstack": round(float(m4[(a, "m4fstack")]["ram_kib"]), 1)}
        for tier in ("rp2040", "m0plus_32cycle"):
            c = lean[tier][a]
            c["ram_kib"] = float(m4[(a, "m4fstack")]["ram_kib"])
            c["time_ms"] *= tr; c["tail_ms"] *= tr
            c["energy_mj"] = c["time_ms"] * B.RP2040_MW / 1000.0
    out["lean_ram_whatif"] = {"ratios": ratios, **count(lean)}
    lean_roles, lean_margin = {}, {"full": round(min(min_ratios(lean).values()), 3)}
    for sig_role in ("signer", "verifier"):
        r = {"SIG": ROLE_OPS["SIG"][sig_role], "KEM": OPS["KEM"]}
        t = role_table(r)
        for a in ("ML-DSA-44", "ML-DSA-65", "ML-DSA-87"):
            tr = ratios[a]["time_ratio_m4fstack_over_clean"]
            for tier in ("rp2040", "m0plus_32cycle"):
                c = t[tier][a]
                c["ram_kib"] = ratios[a]["ram_kib_m4fstack"]
                c["time_ms"] *= tr; c["tail_ms"] *= tr
                c["energy_mj"] = c["time_ms"] * B.RP2040_MW / 1000.0
        lean_roles[sig_role] = count(t)
        lean_margin[sig_role] = round(min(min_ratios(t).values()), 3)
    out["lean_ram_whatif_sig_roles"] = lean_roles

    margins = {}
    for tier, algs in table.items():
        for fam in FAM:
            rows = sorted([c for c in algs.values() if c["family"] == fam], key=lambda c: c["category"])
            for axis in ("time_ms", "tail_ms", "ram_kib", "energy_mj", "wire_bytes"):
                vals = [c[axis] for c in rows]
                if None in vals:
                    continue
                margins[f"{tier}/{fam}/{axis}"] = round(min(b / a for a, b in zip(vals, vals[1:])), 3)
    _, native = per_op_tables()
    rng = random.Random(0)
    boot = {}
    for fam in FAM:
        sets = sorted([a for a, c in table["native"].items() if c["family"] == fam],
                      key=lambda a: table["native"][a]["category"])
        mins, fails = [], 0
        for _ in range(1000):
            tot = []
            for a in sets:
                tot.append(sum(statistics.median(rng.choices(native[(a, op)], k=len(native[(a, op)])))
                               for op in OPS[fam]))
            m = min(b / x for x, b in zip(tot, tot[1:]))
            mins.append(m); fails += m <= 1.0
        mins.sort()
        boot[fam] = {"min_ratio_p2.5": round(mins[25], 3), "min_ratio_median": round(mins[500], 3),
                     "n_boot": 1000, "n_nonmonotone": fails}
    out["monotonicity"] = {"min_consecutive_ratio": margins, "native_time_bootstrap": boot,
                           "overall_min_ratio": min(margins.values()),
                           "min_ratio_by_role": role_margin, "min_ratio_lean_ram": lean_margin}

    rows = []
    for p in DEVICE_PROFILES:
        for fam in FAM:
            cands = lattice_candidates(table[p["tier"]], fam)
            lf = select(p, cands, "floor")[0]
            lab = select(p, cands, "fastest")[0]
            c = table[p["tier"]][lf]
            rows.append(dict(device=p["device_id"], family=fam, floor_set=lf, label=lab,
                             mean_ratio=round(c["time_ms"] / p["latency_budget_ms"], 3),
                             tail_ratio=round(c["tail_ms"] / p["latency_budget_ms"], 3),
                             ram_ratio=None if c["ram_kib"] is None else round(c["ram_kib"] / p["ram_kb"], 3),
                             energy_ratio=None if c["energy_mj"] is None else round(c["energy_mj"] / p["energy_budget_mj"], 3),
                             violations="+".join(violations(p, c)) or "none"))
    out["table"] = rows

    sp = {}
    for (a, impl), r in m4.items():
        if a.startswith("SPHINCS"):
            sp[a] = {k: round(float(r[k]), 1) for k in ("keygen_ms", "sign_ms", "verify_ms")}
            sp[a] |= {k.replace("_ms", "_ms_at_125MHz"): round(float(r[k]) * 24 / 125, 1)
                      for k in ("sign_ms", "verify_ms")}
    out["sphincs_m4"] = sp
    out["sphincs_fastest_sign_over_mldsa44_clean_sign"] = round(
        min(float(r["sign_ms"]) for (a, _), r in m4.items() if a.startswith("SPHINCS"))
        / float(m4[("ML-DSA-44", "clean")]["sign_ms"]), 2)
    json.dump(out, open("results/audit_sensitivity.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "table"}, indent=1))


if __name__ == "__main__":
    main()
