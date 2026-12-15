"""Native timing of ML-KEM and ML-DSA with liboqs-python, plus ECDH P-256 and RSA-2048 baselines.

1,000 iterations per operation; time from time.perf_counter, memory from
tracemalloc (Python-level buffers only). This script produced
data/raw/benchmarks_native.csv. Needs: pip install liboqs-python cryptography
"""

import time
import csv
import tracemalloc
import platform
import statistics

import oqs

N_ITER = 1000
OUTPUT_CSV = "benchmarks_native.csv"

KEM_ALGORITHMS = [
    ("ML-KEM-512", "L1"),
    ("ML-KEM-768", "L3"),
    ("ML-KEM-1024", "L5"),
]

SIG_ALGORITHMS = [
    ("ML-DSA-44", "L2"),
    ("ML-DSA-65", "L3"),
    ("ML-DSA-87", "L5"),
]

MACHINE_TAG = platform.system() + "_" + platform.machine()


def timed_memory(fn, *args):
    tracemalloc.start()
    t0 = time.perf_counter()
    result = fn(*args)
    t1 = time.perf_counter()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    elapsed_ms = (t1 - t0) * 1000.0
    peak_kb = peak / 1024.0
    return result, elapsed_ms, peak_kb


def bench_kem(alg_name, sec_level, rows):
    print(f"\n[KEM] {alg_name} ({sec_level}) - {N_ITER} iterations")

    for i in range(N_ITER):
        kem = oqs.KeyEncapsulation(alg_name)
        tracemalloc.start()
        t0 = time.perf_counter()
        public_key = kem.generate_keypair()
        t1 = time.perf_counter()
        _, peak_kg = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rows.append({
            "algorithm": alg_name, "security_level": sec_level,
            "operation": "keygen", "time_ms": (t1 - t0) * 1000.0,
            "memory_kb": peak_kg / 1024.0, "source": "measured_native",
            "iteration": i, "machine": MACHINE_TAG,
        })

        tracemalloc.start()
        t0 = time.perf_counter()
        ciphertext, shared_secret_enc = kem.encap_secret(public_key)
        t1 = time.perf_counter()
        _, peak_enc = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rows.append({
            "algorithm": alg_name, "security_level": sec_level,
            "operation": "encapsulate", "time_ms": (t1 - t0) * 1000.0,
            "memory_kb": peak_enc / 1024.0, "source": "measured_native",
            "iteration": i, "machine": MACHINE_TAG,
        })

        tracemalloc.start()
        t0 = time.perf_counter()
        shared_secret_dec = kem.decap_secret(ciphertext)
        t1 = time.perf_counter()
        _, peak_dec = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        assert shared_secret_enc == shared_secret_dec
        rows.append({
            "algorithm": alg_name, "security_level": sec_level,
            "operation": "decapsulate", "time_ms": (t1 - t0) * 1000.0,
            "memory_kb": peak_dec / 1024.0, "source": "measured_native",
            "iteration": i, "machine": MACHINE_TAG,
        })

        if (i + 1) % 200 == 0:
            print(f"  {i + 1}/{N_ITER} done")


def bench_sig(alg_name, sec_level, rows):
    print(f"\n[SIG] {alg_name} ({sec_level}) - {N_ITER} iterations")
    message = b"NQComp2027 benchmark message payload for signing test"

    for i in range(N_ITER):
        sig = oqs.Signature(alg_name)
        tracemalloc.start()
        t0 = time.perf_counter()
        public_key = sig.generate_keypair()
        t1 = time.perf_counter()
        _, peak_kg = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rows.append({
            "algorithm": alg_name, "security_level": sec_level,
            "operation": "keygen", "time_ms": (t1 - t0) * 1000.0,
            "memory_kb": peak_kg / 1024.0, "source": "measured_native",
            "iteration": i, "machine": MACHINE_TAG,
        })

        tracemalloc.start()
        t0 = time.perf_counter()
        signature = sig.sign(message)
        t1 = time.perf_counter()
        _, peak_sign = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rows.append({
            "algorithm": alg_name, "security_level": sec_level,
            "operation": "sign", "time_ms": (t1 - t0) * 1000.0,
            "memory_kb": peak_sign / 1024.0, "source": "measured_native",
            "iteration": i, "machine": MACHINE_TAG,
        })

        tracemalloc.start()
        t0 = time.perf_counter()
        is_valid = sig.verify(message, signature, public_key)
        t1 = time.perf_counter()
        _, peak_verify = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        assert is_valid
        rows.append({
            "algorithm": alg_name, "security_level": sec_level,
            "operation": "verify", "time_ms": (t1 - t0) * 1000.0,
            "memory_kb": peak_verify / 1024.0, "source": "measured_native",
            "iteration": i, "machine": MACHINE_TAG,
        })

        if (i + 1) % 200 == 0:
            print(f"  {i + 1}/{N_ITER} done")


def bench_classical(rows):
    try:
        from cryptography.hazmat.primitives.asymmetric import ec, rsa, padding
        from cryptography.hazmat.primitives import hashes, serialization
    except ImportError:
        print("\n[WARN] 'cryptography' package not installed - skipping classical baselines.")
        print("       Run: pip install cryptography")
        return

    print(f"\n[ECDH] P-256 - {N_ITER} iterations")
    for i in range(N_ITER):
        tracemalloc.start()
        t0 = time.perf_counter()
        priv_key = ec.generate_private_key(ec.SECP256R1())
        pub_key = priv_key.public_key()
        t1 = time.perf_counter()
        _, peak_kg = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rows.append({
            "algorithm": "ECDH-P256", "security_level": "classical",
            "operation": "keygen", "time_ms": (t1 - t0) * 1000.0,
            "memory_kb": peak_kg / 1024.0, "source": "measured_native",
            "iteration": i, "machine": MACHINE_TAG,
        })

        peer_key = ec.generate_private_key(ec.SECP256R1())
        tracemalloc.start()
        t0 = time.perf_counter()
        shared_key = priv_key.exchange(ec.ECDH(), peer_key.public_key())
        t1 = time.perf_counter()
        _, peak_ex = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rows.append({
            "algorithm": "ECDH-P256", "security_level": "classical",
            "operation": "exchange", "time_ms": (t1 - t0) * 1000.0,
            "memory_kb": peak_ex / 1024.0, "source": "measured_native",
            "iteration": i, "machine": MACHINE_TAG,
        })

        if (i + 1) % 200 == 0:
            print(f"  {i + 1}/{N_ITER} done")

    print(f"\n[RSA] RSA-2048 - {N_ITER} iterations")
    message = b"NQComp2027 benchmark message payload for signing test"
    for i in range(N_ITER):
        tracemalloc.start()
        t0 = time.perf_counter()
        priv_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pub_key = priv_key.public_key()
        t1 = time.perf_counter()
        _, peak_kg = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rows.append({
            "algorithm": "RSA-2048", "security_level": "classical",
            "operation": "keygen", "time_ms": (t1 - t0) * 1000.0,
            "memory_kb": peak_kg / 1024.0, "source": "measured_native",
            "iteration": i, "machine": MACHINE_TAG,
        })

        tracemalloc.start()
        t0 = time.perf_counter()
        signature = priv_key.sign(
            message, padding.PKCS1v15(), hashes.SHA256()
        )
        t1 = time.perf_counter()
        _, peak_sign = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rows.append({
            "algorithm": "RSA-2048", "security_level": "classical",
            "operation": "sign", "time_ms": (t1 - t0) * 1000.0,
            "memory_kb": peak_sign / 1024.0, "source": "measured_native",
            "iteration": i, "machine": MACHINE_TAG,
        })

        tracemalloc.start()
        t0 = time.perf_counter()
        pub_key.verify(
            signature, message, padding.PKCS1v15(), hashes.SHA256()
        )
        t1 = time.perf_counter()
        _, peak_verify = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rows.append({
            "algorithm": "RSA-2048", "security_level": "classical",
            "operation": "verify", "time_ms": (t1 - t0) * 1000.0,
            "memory_kb": peak_verify / 1024.0, "source": "measured_native",
            "iteration": i, "machine": MACHINE_TAG,
        })

        if (i + 1) % 200 == 0:
            print(f"  {i + 1}/{N_ITER} done")


def print_summary(rows):
    print("\n" + "=" * 70)
    print("SUMMARY (median time_ms per algorithm/operation)")
    print("=" * 70)
    groups = {}
    for r in rows:
        key = (r["algorithm"], r["operation"])
        groups.setdefault(key, []).append(r["time_ms"])
    for (alg, op), times in sorted(groups.items()):
        med = statistics.median(times)
        print(f"  {alg:15s} {op:12s} median={med:8.4f} ms   n={len(times)}")


def main():
    rows = []

    print(f"Machine tag: {MACHINE_TAG}")
    print(f"Iterations per operation: {N_ITER}")

    for alg, sec in KEM_ALGORITHMS:
        bench_kem(alg, sec, rows)

    for alg, sec in SIG_ALGORITHMS:
        bench_sig(alg, sec, rows)

    bench_classical(rows)

    fieldnames = ["algorithm", "security_level", "operation", "time_ms",
                  "memory_kb", "source", "iteration", "machine"]
    with open(OUTPUT_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nSaved {len(rows)} rows to {OUTPUT_CSV}")
    print_summary(rows)


if __name__ == "__main__":
    main()
