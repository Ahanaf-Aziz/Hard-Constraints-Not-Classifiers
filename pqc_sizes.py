"""Object sizes in bytes from FIPS 203, 204 and 205, and the NIST category of each set."""

KEM_SIZES = {
    "ML-KEM-512":  {"pk": 800,  "sk": 1632, "ct": 768,  "ss": 32},
    "ML-KEM-768":  {"pk": 1184, "sk": 2400, "ct": 1088, "ss": 32},
    "ML-KEM-1024": {"pk": 1568, "sk": 3168, "ct": 1568, "ss": 32},
}

SIG_SIZES = {
    "ML-DSA-44": {"pk": 1312, "sk": 2560, "sig": 2420},
    "ML-DSA-65": {"pk": 1952, "sk": 4032, "sig": 3309},
    "ML-DSA-87": {"pk": 2592, "sk": 4896, "sig": 4627},
    "SLH-DSA-128s": {"pk": 32, "sk": 64,  "sig": 7856},
    "SLH-DSA-128f": {"pk": 32, "sk": 64,  "sig": 17088},
    "SLH-DSA-192s": {"pk": 48, "sk": 96,  "sig": 16224},
    "SLH-DSA-192f": {"pk": 48, "sk": 96,  "sig": 35664},
    "SLH-DSA-256s": {"pk": 64, "sk": 128, "sig": 29792},
    "SLH-DSA-256f": {"pk": 64, "sk": 128, "sig": 49856},
}

CATEGORY = {
    "ML-KEM-512": 1, "ML-KEM-768": 3, "ML-KEM-1024": 5,
    "ML-DSA-44": 2, "ML-DSA-65": 3, "ML-DSA-87": 5,
    "SLH-DSA-128s": 1, "SLH-DSA-128f": 1,
    "SLH-DSA-192s": 3, "SLH-DSA-192f": 3,
    "SLH-DSA-256s": 5, "SLH-DSA-256f": 5,
}

KEM_SETS = ["ML-KEM-512", "ML-KEM-768", "ML-KEM-1024"]
MLDSA_SETS = ["ML-DSA-44", "ML-DSA-65", "ML-DSA-87"]
SLHDSA_SETS = ["SLH-DSA-128s", "SLH-DSA-128f", "SLH-DSA-192s",
               "SLH-DSA-192f", "SLH-DSA-256s", "SLH-DSA-256f"]


def kem_buffer_bytes(alg):
    """Caller-held KEM buffers: pk + sk + ct + two shared secrets (Chhetri et al., Table IX)."""
    s = KEM_SIZES[alg]
    return s["pk"] + s["sk"] + s["ct"] + 2 * s["ss"]


def sig_buffer_bytes(alg, role="both"):
    """Caller-held signature buffers: both = pk + sk + sig, signer = sk + sig, verifier = pk + sig."""
    s = SIG_SIZES[alg]
    if role == "signer":
        return s["sk"] + s["sig"]
    if role == "verifier":
        return s["pk"] + s["sig"]
    return s["pk"] + s["sk"] + s["sig"]


def kem_wire_bytes(alg):
    """Bytes on the wire per KEM exchange: pk one way, ct the other."""
    s = KEM_SIZES[alg]
    return s["pk"] + s["ct"]


def sig_wire_bytes(alg):
    """Bytes on the wire per signed message (signature only)."""
    return SIG_SIZES[alg]["sig"]
