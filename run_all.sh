#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 build_cost_tables.py
python3 build_m4_tier.py
python3 device_profiles.py
python3 label_dataset.py
python3 generate_instances.py
rm -f results/evaluation.json results/ablation.json
python3 evaluate.py 20 A
python3 evaluate.py 20 B-KEM
python3 evaluate.py 20 B-SIG
python3 ablation.py 20 KEM full_features,no_min_security,no_tier
python3 ablation.py 20 KEM no_energy_budget,no_latency_budget,no_ram,no_battery_realtime
python3 ablation.py 20 SIG full_features,no_min_security,no_tier
python3 ablation.py 20 SIG no_energy_budget,no_latency_budget,no_ram,no_battery_realtime
python3 m4_analysis.py
python3 audit_sensitivity.py
python3 crosscheck_platforms.py
python3 controls.py 10 5
python3 make_tables.py
python3 make_figures.py
echo "Done: data/derived/, results/, results/tables/, figures/"
