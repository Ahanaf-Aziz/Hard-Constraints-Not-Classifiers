"""Constrained selection: security floor, then feasibility, then cost.

select(profile, candidates, policy) -> (label, detail)
  1. keep candidates whose category is at least the device floor
  2. keep candidates that meet every declared budget (latency: p99 tail if
     realtime, else mean; RAM; energy; wire bytes)
  3. pick by policy: 'fastest' (time, then RAM), 'leanest' (RAM, then time) or
     'floor' (lowest category, ignoring feasibility; a baseline)
The label is 'UNSAT' if step 2 leaves nothing; nothing falls back below a hard
constraint. Candidate keys: name, category, time_ms, tail_ms, ram_kib,
energy_mj, wire_bytes (None = not modelled).
"""

UNSAT = "UNSAT"


def violations(profile, c):
    v = []
    lat = c["tail_ms"] if profile.get("realtime") else c["time_ms"]
    if lat > profile["latency_budget_ms"]:
        v.append("latency")
    if c.get("ram_kib") is not None and c["ram_kib"] > profile["ram_kb"]:
        v.append("RAM")
    if c.get("energy_mj") is not None and profile.get("energy_budget_mj") is not None \
            and c["energy_mj"] > profile["energy_budget_mj"]:
        v.append("energy")
    if profile.get("max_wire_bytes") is not None and c["wire_bytes"] > profile["max_wire_bytes"]:
        v.append("wire")
    return v


def select(profile, candidates, policy="fastest", use=("latency", "RAM", "energy", "wire")):
    eligible = [c for c in candidates if c["category"] >= profile["min_security_level"]]
    if not eligible:
        return UNSAT, {"reason": {"floor": "no candidate meets the security floor"}}
    if policy == "floor":
        best = min(eligible, key=lambda c: (c["category"], c["time_ms"]))
        return best["name"], {"reason": {}}
    feasible, why = [], {}
    for c in eligible:
        v = [x for x in violations(profile, c) if x in use]
        if v:
            why[c["name"]] = v
        else:
            feasible.append(c)
    if not feasible:
        return UNSAT, {"reason": why}
    if policy == "fastest":
        best = min(feasible, key=lambda c: (c["time_ms"], c.get("ram_kib") or 0))
    elif policy == "leanest":
        best = min(feasible, key=lambda c: (c.get("ram_kib") or 0, c["time_ms"]))
    else:
        raise ValueError(policy)
    return best["name"], {"reason": why, "n_feasible": len(feasible)}


def lattice_candidates(tier_table, family):
    return [dict(name=a, category=c["category"], time_ms=c["time_ms"], tail_ms=c["tail_ms"],
                 ram_kib=c["ram_kib"], energy_mj=c["energy_mj"], wire_bytes=c["wire_bytes"])
            for a, c in tier_table.items() if c["family"] == family]
