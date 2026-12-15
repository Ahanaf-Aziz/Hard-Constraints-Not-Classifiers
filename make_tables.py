"""Writes the LaTeX rows of Table I and Table III and the data-seed macros to results/tables/."""
import json
import os
from decimal import Decimal, ROUND_HALF_UP

from device_profiles import DEVICE_PROFILES

TIER = {"native": "native", "rp2040": "RP2040", "m0plus_32cycle": "M0+/32c"}


def r2(x):
    if x is None:
        return "--"
    if x < 0.005:
        return "$<$.01"
    return str(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def cell(x, binding):
    s = r2(x)
    return f"\\textbf{{{s}}}" if binding else s


def main():
    os.makedirs("results/tables", exist_ok=True)
    A = json.load(open("results/audit_sensitivity.json"))
    rows = {(r["device"], r["family"]): r for r in A["table"]}
    lines = []
    for i, p in enumerate(DEVICE_PROFILES):
        if i == 9:
            lines.append("\\midrule")
        k, s = rows[(p["device_id"], "KEM")], rows[(p["device_id"], "SIG")]
        rt = p["realtime"]
        native = p["tier"] == "native"

        def fam_cells(r, with_tail):
            v = r["violations"]
            name = r["floor_set"].split("-")[-1] + ("$^\\dagger$" if r["label"] == "UNSAT" else "")
            lat_bind_mean = ("latency" in v) and not rt
            lat_bind_tail = ("latency" in v) and rt
            out = [name]
            if with_tail:
                out += [cell(r["mean_ratio"], lat_bind_mean), cell(r["tail_ratio"], lat_bind_tail)]
            else:
                out += [cell(r["mean_ratio"], "latency" in v)]
            out += [cell(r["ram_ratio"], "RAM" in v), cell(r["energy_ratio"], "energy" in v)]
            return out

        ram = "--" if native else f"{p['ram_kb']}"
        en = "--" if native else f"{p['energy_budget_mj']}"
        c = [p["device_id"].replace("_", "\\_"), TIER[p["tier"]], str(p["min_security_level"]),
             ram, str(p["latency_budget_ms"]), en, "Y" if rt else "N"]
        c += fam_cells(k, False) + fam_cells(s, True)
        lines.append(" & ".join(c) + " \\\\")
    open("results/tables/table1_audit_rows.tex", "w").write("\n".join(lines) + "\n")

    def u(d):
        return f"{d['unsat_v1']} & {d['unsat_all']}"

    def v(d1, d2):
        return f"{d1['unsat_v1']} / {d2['unsat_v1']} & {d1['unsat_all']} / {d2['unsat_all']}"
    R = A["roles"]
    F = json.load(open("results/feasibility.json"))["sensitivity"]
    B = A["budget_scaling"]
    L = A["lean_ram_whatif"]
    LR = A["lean_ram_whatif_sig_roles"]
    rob = [
        ("Reference implementations, full exchange", u(A["baseline"])),
        ("ML-DSA-44 tail cost from the ${-}$O3 campaign", u(A["o3_tail_mldsa44"])),
        ("RP2040 RAM budget 132~KiB (half the SRAM)", u(A["rp2040_ram_132"])),
        ("\\midrule 32-cycle multiplier (derived) $1.31$--$1.6\\times$",
         f"{F['factor=1.31/all']['n_unsat_v1_18']} & {F['factor=1.31/all']['n_unsat_all28']}"),
        ("\\quad $2.55\\times$ / $4.10\\times$",
         f"{F['factor=2.55/all']['n_unsat_v1_18']} / {F['factor=4.1/all']['n_unsat_v1_18']} & "
         f"{F['factor=2.55/all']['n_unsat_all28']} / {F['factor=4.1/all']['n_unsat_all28']}"),
        ("\\midrule All budgets $\\times0.5$ / $\\times0.75$",
         f"{B['0.5']['unsat_v1']} / {B['0.75']['unsat_v1']} & {B['0.5']['unsat_all']} / {B['0.75']['unsat_all']}"),
        ("\\quad $\\times1.5$ / $\\times2$",
         f"{B['1.5']['unsat_v1']} / {B['2.0']['unsat_v1']} & {B['1.5']['unsat_all']} / {B['2.0']['unsat_all']}"),
        ("\\quad $\\times3$ / $\\times5$ / $\\times10$",
         f"{B['3.0']['unsat_v1']} / {B['5.0']['unsat_v1']} / {B['10.0']['unsat_v1']} & "
         f"{B['3.0']['unsat_all']} / {B['5.0']['unsat_all']} / {B['10.0']['unsat_all']}"),
        ("\\midrule SIG signer only / verifier only", v(R["SIG=signer/KEM=full"], R["SIG=verifier/KEM=full"])),
        ("KEM responder only / initiator only", v(R["SIG=full/KEM=responder"], R["SIG=full/KEM=initiator"])),
        ("SIG verifier and KEM responder", u(R["SIG=verifier/KEM=responder"])),
        ("\\midrule Stack-optimized ML-DSA (derived proxy)", u(L)),
        ("\\quad and SIG signer only / verifier only",
         f"{LR['signer']['unsat_v1']} / {LR['verifier']['unsat_v1']} & "
         f"{LR['signer']['unsat_all']} / {LR['verifier']['unsat_all']}"),
    ]
    open("results/tables/table3_robustness_rows.tex", "w").write("\n".join(f"{a} & {b} \\\\" for a, b in rob) + "\n")
    S = json.load(open("results/controls.json"))["data_seed_variation"]["summary"]
    def pm(k):
        return f"${S[k]['mean']:.3f}\\pm{S[k]['sd']:.3f}$"
    mac = {"DSAKEM": pm("A_KEM_loocv"), "DSASIG": pm("A_SIG_loocv"),
           "DSBKEM": pm("B_KEM_loocv"), "DSBSIG": pm("B_SIG_loocv"),
           "DSCKEM": pm("B_KEM_loco"), "DSCSIG": pm("B_SIG_loco"),
           "DSAMAX": f"{max(S['A_KEM_loocv']['max'], S['A_SIG_loocv']['max']):.3f}"}
    open("results/tables/data_seed_macros.tex", "w").write(
        "".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in mac.items()))
    print(open("results/tables/data_seed_macros.tex").read())
    print("wrote results/tables/")


if __name__ == "__main__":
    main()
