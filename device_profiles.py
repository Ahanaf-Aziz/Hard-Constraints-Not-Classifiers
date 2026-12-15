"""The 14 device classes. Each field is a datasheet value ("D") or a judgment ("J").

The first nine classes are the primary audit ("v1" in file and key names); the
last five were added so that every occupied (tier, floor) combination has two
classes. latency_budget_ms is compared with the p99 tail when realtime=True,
energy_budget_mj applies to the MCU tiers only, and min_security_level is the
NIST category floor.
"""

J, D = "J", "D"

DEVICE_PROFILES = [
    dict(device_id="low_power_sensor", tier="m0plus_32cycle", ram_kb=32,
         latency_budget_ms=500, energy_budget_mj=10, battery_powered=True,
         realtime=False, min_security_level=1, role="both",
         provenance=dict(ram_kb=J, latency_budget_ms=J, energy_budget_mj=J, min_security_level=J)),
    dict(device_id="smart_meter", tier="rp2040", ram_kb=264,
         latency_budget_ms=200, energy_budget_mj=50, battery_powered=False,
         realtime=False, min_security_level=3, role="both",
         provenance=dict(ram_kb=D, latency_budget_ms=J, energy_budget_mj=J, min_security_level=J)),
    dict(device_id="industrial_gateway", tier="rp2040", ram_kb=264,
         latency_budget_ms=100, energy_budget_mj=100, battery_powered=False,
         realtime=True, min_security_level=3, role="both",
         provenance=dict(ram_kb=D, latency_budget_ms=J, energy_budget_mj=J, min_security_level=J)),
    dict(device_id="medical_wearable", tier="m0plus_32cycle", ram_kb=50,
         latency_budget_ms=300, energy_budget_mj=5, battery_powered=True,
         realtime=False, min_security_level=3, role="both",
         provenance=dict(ram_kb=J, latency_budget_ms=J, energy_budget_mj=J, min_security_level=J)),
    dict(device_id="automotive_ecu", tier="rp2040", ram_kb=264,
         latency_budget_ms=50, energy_budget_mj=200, battery_powered=False,
         realtime=True, min_security_level=5, role="both",
         provenance=dict(ram_kb=D, latency_budget_ms=J, energy_budget_mj=J, min_security_level=J)),
    dict(device_id="mobile_phone", tier="native", ram_kb=4_000_000,
         latency_budget_ms=1000, energy_budget_mj=500, battery_powered=True,
         realtime=False, min_security_level=1, role="both",
         provenance=dict(ram_kb=J, latency_budget_ms=J, energy_budget_mj=J, min_security_level=J)),
    dict(device_id="edge_server", tier="native", ram_kb=8_000_000,
         latency_budget_ms=50, energy_budget_mj=1000, battery_powered=False,
         realtime=True, min_security_level=3, role="both",
         provenance=dict(ram_kb=J, latency_budget_ms=J, energy_budget_mj=J, min_security_level=J)),
    dict(device_id="enterprise_workstation", tier="native", ram_kb=16_000_000,
         latency_budget_ms=800, energy_budget_mj=2000, battery_powered=False,
         realtime=False, min_security_level=3, role="both",
         provenance=dict(ram_kb=J, latency_budget_ms=J, energy_budget_mj=J, min_security_level=J)),
    dict(device_id="cloud_server", tier="native", ram_kb=32_000_000,
         latency_budget_ms=5000, energy_budget_mj=10000, battery_powered=False,
         realtime=False, min_security_level=5, role="both",
         provenance=dict(ram_kb=J, latency_budget_ms=J, energy_budget_mj=J, min_security_level=J)),
    dict(device_id="asset_tracker", tier="m0plus_32cycle", ram_kb=24,
         latency_budget_ms=1000, energy_budget_mj=15, battery_powered=True,
         realtime=False, min_security_level=1, role="both",
         provenance=dict(ram_kb=J, latency_budget_ms=J, energy_budget_mj=J, min_security_level=J)),
    dict(device_id="smart_lock", tier="m0plus_32cycle", ram_kb=96,
         latency_budget_ms=800, energy_budget_mj=60, battery_powered=True,
         realtime=False, min_security_level=3, role="both",
         provenance=dict(ram_kb=J, latency_budget_ms=J, energy_budget_mj=J, min_security_level=J)),
    dict(device_id="protection_relay", tier="rp2040", ram_kb=264,
         latency_budget_ms=150, energy_budget_mj=150, battery_powered=False,
         realtime=True, min_security_level=5, role="both",
         provenance=dict(ram_kb=D, latency_budget_ms=J, energy_budget_mj=J, min_security_level=J)),
    dict(device_id="consumer_laptop", tier="native", ram_kb=16_000_000,
         latency_budget_ms=500, energy_budget_mj=1000, battery_powered=True,
         realtime=False, min_security_level=1, role="both",
         provenance=dict(ram_kb=J, latency_budget_ms=J, energy_budget_mj=J, min_security_level=J)),
    dict(device_id="archive_server", tier="native", ram_kb=64_000_000,
         latency_budget_ms=10000, energy_budget_mj=20000, battery_powered=False,
         realtime=False, min_security_level=5, role="both",
         provenance=dict(ram_kb=J, latency_budget_ms=J, energy_budget_mj=J, min_security_level=J)),
]

V1_CLASSES = [p["device_id"] for p in DEVICE_PROFILES[:9]]


def print_profiles():
    print(f"{'device_id':24s} {'tier':15s} {'RAM(KB)':>10s} {'lat(ms)':>8s} {'E(mJ)':>7s} {'RT':>5s} {'floor':>5s}")
    for p in DEVICE_PROFILES:
        print(f"{p['device_id']:24s} {p['tier']:15s} {p['ram_kb']:>10} {p['latency_budget_ms']:>8} "
              f"{p['energy_budget_mj']:>7} {str(p['realtime']):>5s} {p['min_security_level']:>5}")


if __name__ == "__main__":
    print_profiles()
