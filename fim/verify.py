"""Correctness check across BOTH tiers: for every (level, support), all saved
outputs (Apriori, PCY, FP-Growth, SON at every p, MLlib) must be identical.

Usage:  python -m fim.verify --results results
"""
import argparse
import glob
import os
import pickle
import re
from collections import defaultdict


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    a = ap.parse_args()
    groups = defaultdict(dict)
    for path in sorted(glob.glob(os.path.join(a.results, "itemsets", "*.pkl"))):
        m = re.match(r"(product|aisle)_s([0-9.e-]+)_(.+)\.pkl", os.path.basename(path))
        if m:
            with open(path, "rb") as f:
                groups[(m[1], float(m[2]))][m[3]] = pickle.load(f)
    ok = True
    for (level, s), outs in sorted(groups.items()):
        names = sorted(outs)
        ref = outs[names[0]]
        bad = [k for k in names if outs[k] != ref]
        ok &= not bad
        status = "OK  " if not bad else "DIFF"
        print(f"{status} {level:7s} s={s:<7} {len(ref):6d} itemsets  [{', '.join(names)}]"
              + (f"  mismatch: {bad}" if bad else ""))
    print("ALL IDENTICAL" if ok else "MISMATCHES FOUND")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
