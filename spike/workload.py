"""Fixed-work CPU-bound workload for the measurement spike.

Fixed WORK (not fixed time) so that energy differences between runs
reflect measurement noise, not workload variance.
"""
import sys
import time

N = 500_000_000  # iterations; ~20 s of single-core pure-Python work on the 8845HS


def burn(n: int) -> int:
    s = 0
    for i in range(n):
        s += i * i
    return s


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else N
    t0 = time.perf_counter()
    result = burn(n)
    t1 = time.perf_counter()
    print(f"WORKLOAD_DONE iterations={n} elapsed_s={t1 - t0:.3f} checksum={result % 97}")
