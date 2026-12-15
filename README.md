# Hard Constraints, Not Classifiers

**Feasibility-aware post-quantum parameter selection for constrained devices**

![NQComp 2027: accepted](https://img.shields.io/badge/NQComp%202027-accepted-2ea44f)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![License: MIT](https://img.shields.io/badge/code-MIT-lightgrey)

This repository holds the code, data and experiment results for our paper

> **Hard Constraints, Not Classifiers: Feasibility-Aware Post-Quantum Parameter Selection for Constrained Devices**
> Ahanaf Aziz (Andhra University, [ORCID 0009-0003-8212-0419](https://orcid.org/0009-0003-8212-0419)) and Md Sajeed Ahmed (Cochin University of Science and Technology, [ORCID 0009-0007-8781-5913](https://orcid.org/0009-0007-8781-5913)). Both authors contributed equally.

The paper has been **accepted at NQComp 2027**, the 2nd International Conference on Next-Gen Quantum and Advanced Computing: Algorithms, Security, and Beyond (Manipal Institute of Technology Bengaluru, India, 21 to 23 January 2027), in Track 2: Post-Quantum Cryptography. We will add the IEEE Xplore link here once the proceedings are online.

---

## The question

A constrained device that adopts post-quantum cryptography has to pick one ML-KEM parameter set (FIPS 203) and one ML-DSA parameter set (FIPS 204). Several recent papers train a machine-learning model (random forests, reinforcement learning, evolutionary search) to make that choice per device.

Before training a selector, we check **whether there is anything for it to learn**.

## The answer in one paragraph

If the security requirement is a hard floor (the device must reach a given NIST category) and cost does not go down as the category goes up, then the cheapest admissible parameter set is always the lowest one that clears the floor. If that set breaks the device's latency, RAM or energy budget, every higher set breaks it too, so the correct output is **UNSAT** (no feasible set), not a weaker set. Selection becomes an exact three-step check:

```
security floor  ->  feasibility (latency, RAM, energy)  ->  cost
     keep sets          drop sets that break                pick the cheapest,
     at or above        a budget                            or report UNSAT
     the floor
```

The monotone-cost condition is something we check on data, not something we assume. It holds on every tier we measured, and on two more platforms we used only as a check (Cortex-M4 and ESP32-C6).

## Main results

All numbers below are produced by the code in this repository.

| Finding | Result | File |
|---|---|---|
| Cost rises with category on every measured tier | smallest ratio 1.24× on the full exchange, 1.18× per role | `results/audit_sensitivity.json` |
| Same check on Cortex-M4 (pqm4) and ESP32-C6 (published means) | holds on both, smallest ratios 1.24× and 1.44× | `results/crosscheck.json` |
| Devices with no feasible ML-KEM or ML-DSA set (reference code) | 7 of 18 primary device-family cases, 9 of 28 overall | `results/audit_sensitivity.json` |
| Same count with every budget scaled from 0.5× to 10× | 8 down to 2 | `results/audit_sensitivity.json` |
| Random 80/20 split | every model scores 1.0, including 1-nearest-neighbour (median nearest-neighbour distance 0.009) | `results/evaluation.json` |
| Two-class holdout, Random Forest | 0.925 at seed 42, but 0.579 ± 0.274 over 50 seeds | `results/evaluation.json` |
| Leave-one-class-out, Random Forest | 0.445 ± 0.040, below a constant predictor (0.556); a floor-only tree scores 1.0 | `results/evaluation.json`, `results/controls.json` |
| Cortex-M4, ML-DSA `m4fstack` vs `m4f` | 4.5 to 5.9 times less RAM, 2.5 to 3.0 times slower | `results/m4_analysis.json` |
| Cortex-M4 budget sweep (99 cells per floor) | the reference build fails but another build of the same set fits in 42, 36 and 27 cells (floors 1, 3, 5) | `results/m4_analysis.json` |

The two points we think matter most for practice:

1. **Infeasibility is real.** With reference implementations and our stated budgets, several MCU-class devices have no standard ML-KEM or ML-DSA set that fits. Lowering the security floor is not the fix. The implementation, the device role, the budget or the microcontroller has to change.
2. **The choice that is not a lookup is the implementation.** On Cortex-M4 the parameter set picked by the solver is always the floor-rule set. What changes with the budget is which implementation of that set fits.

| Feasibility map (paper Fig. 2) | Leave-one-class-out accuracy (paper Fig. 1) |
|---|---|
| ![Feasibility map](figures/feasibility_map.png) | ![LOOCV accuracy](figures/loocv_vs_baselines.png) |

In the feasibility map, blue cells give the floor-rule parameter set and grey cells are UNSAT, marked with the binding constraints (L latency, R RAM, E energy) and the smallest budget scale that makes the case feasible.

## Reproduce everything

`requirements.txt` pins the versions the paper's results were produced with (Python 3.12.3). A full rerun from scratch with Python 3.13.18, NumPy 2.5.3, pandas 3.0.5, scikit-learn 1.9.1 and matplotlib 3.11.2 reproduced every committed result file, table and figure exactly. It took about 40 minutes on a two-core machine.

Clone the repository, then from its top folder:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./run_all.sh
```

`run_all.sh` is a bash script. On Windows, run it from Git Bash or WSL, or run the `python3 ...` lines in it one by one in the same order. Each step reads the files the previous step wrote, so any step can also be re-run on its own.

The run rebuilds `data/derived/`, `results/`, `results/tables/` and `figures/`. The versions of these files committed here are the ones behind the paper.

## What each script does

| Step | Script | Writes | Paper |
|---|---|---|---|
| 1 | `build_cost_tables.py` | per-tier ML-KEM/ML-DSA cost tables | Sec. III-A |
| 2 | `build_m4_tier.py` | Cortex-M4 table from pqm4 (ML-DSA builds, SPHINCS+) | Sec. III-A, IV-D |
| 3 | `device_profiles.py` | the 14 device classes and their budgets | Sec. III-B, Table I |
| 4 | `label_dataset.py` | floor-rule and feasibility labels per class, monotonicity check | Sec. III-C, IV-B |
| 5 | `generate_instances.py` | 840 jittered instances, each labelled by the solver | Sec. III-D |
| 6 | `evaluate.py` | random split, holdout, LOOCV and LOCO results | Sec. IV-A, IV-C |
| 7 | `ablation.py` | feature-group ablation | Sec. IV-A |
| 8 | `m4_analysis.py` | Pareto analysis and the RAM x latency budget sweep | Sec. IV-D, Fig. 3 |
| 9 | `audit_sensitivity.py` | robustness of the infeasible count | Sec. IV-B, Table III |
| 10 | `crosscheck_platforms.py` | monotone-cost check on Cortex-M4 and ESP32-C6 | Sec. IV-A |
| 11 | `controls.py` | floor-only tree, cost-margin forest, data-seed variation | Sec. IV-A, IV-C |
| 12 | `make_tables.py` | LaTeX rows of Tables I and III | Tables I, III |
| 13 | `make_figures.py` | every figure | Figs. 1 to 3 |

Shared modules: `select_pqc.py` (the exact solver), `pqc_sizes.py` (object sizes from FIPS 203/204/205).

`benchmarks/benchmark_native.py` is the script that produced `data/raw/benchmarks_native.csv`. It is not part of `run_all.sh`, because it needs liboqs and its timings depend on the machine.

## Data and where it comes from

| Tier or platform | Source | Measured or derived |
|---|---|---|
| Native (x86-64) | Our own runs: liboqs-python 0.16.0, liboqs commit `11ef9be0` built with MSVC 14.51 at `/O2`, Windows, Intel Core i5-14450HX, 1,000 iterations per operation | measured (medians) |
| RP2040 (Cortex-M0+, 125 MHz) | Chhetri, Dhakal and Gautam, arXiv:2603.19340v6, campaign A | measured by the source |
| Cortex-M0+ with a 32-cycle multiplier | RP2040 times x 1.5, the source's own estimate (range 1.31 to 4.10 tested) | derived |
| MCU energy | time x 79.2 mW (RP2040 datasheet figure) | derived |
| Stack-optimized M0+ ML-DSA | pqm4 `m4fstack` RAM and its M4 slowdown over `clean` | derived proxy, not a port |
| Cortex-M4 | pqm4, commit `5e5cc76d`, NUCLEO-L4R5ZI, cycle counts at 24 MHz | measured by pqm4 |
| ESP32-C6 (check only) | Karcz et al., PLOS ONE 21(8) e0355179, 2026, Tables 5 and 7 | published means |
| Key, ciphertext and signature sizes | FIPS 203, 204 and 205 | fixed by the standards |

The Cortex-M4 SPHINCS+ rows are SPHINCS+ v3.1, the scheme FIPS 205 (SLH-DSA) was derived from. They are not SLH-DSA measurements.

## Names used in the code and result files

- `L_floor`: the floor-rule label (lowest category that clears the floor, budgets ignored).
- `L_feas`: the feasibility label (floor plus budgets, with UNSAT allowed).
- `v1`: the nine primary device classes (18 device-family cases). `all`: all 14 classes (28 cases).
- Tiers: `native`, `rp2040`, `m0plus_32cycle`.
- LOOCV: leave one device class out. LOCO: leave one (tier, floor) combination out.

## Limitations

- Budgets and security floors are our judgments, anchored to public figures where one exists. Table III of the paper shows how the counts move when they change.
- The two MCU tiers rest on one published RP2040 campaign with reference C code. The 32-cycle tier and all MCU energy figures are derived.
- The 840 instances are jittered copies of 14 device classes, so the effective sample for class-level evaluation is 9 or 14 classes.
- Bandwidth and flash (code size) are recorded but not used as constraints.
- Our conclusions about learning apply to the models we tested.

## Citation

If you use this code or data, please cite the paper. We will update this entry with the IEEE Xplore details after publication.

```bibtex
@inproceedings{aziz2027hardconstraints,
  title     = {Hard Constraints, Not Classifiers: Feasibility-Aware Post-Quantum Parameter Selection for Constrained Devices},
  author    = {Aziz, Ahanaf and Ahmed, Md Sajeed},
  booktitle = {2nd International Conference on Next-Gen Quantum and Advanced Computing: Algorithms, Security, and Beyond (NQComp 2027)},
  address   = {Bengaluru, India},
  year      = {2027},
  note      = {Accepted}
}
```

## Acknowledgment

The authors used an AI assistant (Claude, Anthropic) for coding, debugging and language editing. The authors reviewed the code, verified the results against the released outputs and take full responsibility for the content. All experiments ran on CPUs; no GPU was used.

## License

The code is released under the MIT License (see `LICENSE`). Our own data and results (native benchmarks, device profiles, derived tables, `results/` and `figures/`) are released under CC BY 4.0. `data/raw/pqm4_benchmarks.csv` comes from the [pqm4](https://github.com/mupq/pqm4) project and keeps that project's license. The RP2040 and ESP32-C6 values are transcribed from the papers cited above; please cite them if you reuse those numbers.
