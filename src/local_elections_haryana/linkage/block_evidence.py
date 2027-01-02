"""Candidate block pairs between two elections, for review by hand.

The block crosswalks in `data/manual/crosswalks/` are decisions, not outputs, so they
are never regenerated. This writes the evidence a reviewer reads before making
them: for every earlier and later block in the same blocking group (a district,
or districts whose blocks moved between them), how many folded GP names they
share. A pair is proposed `linked` when it shares at least five names or a fifth
of the later block's GPs, and `excluded` when it shares a few, which is what two
blocks sharing common village names look like.

    uv run python -m local_elections_haryana.linkage.block_evidence 2005 2010

Writes `data/build/crosswalk_evidence/block_<a>_<b>.csv`.
"""

import argparse
import re
from pathlib import Path

import gp_match
import pandas as pd

from local_elections_haryana.linkage.gp_links import CROSSWALKS, DATA, PAIRS
from local_elections_haryana.paths import SEAT_TABLES

FOLDS = [
    (r"[^a-z]", ""),
    (r"aa+", "a"),
    (r"ee+|ii+", "i"),
    (r"oo+|uu+", "u"),
    (r"w", "v"),
    (r"z", "j"),
    (r"ph", "f"),
    (r"q", "k"),
    (r"([bcdgjkpt])h", r"\1"),
    (r"sh", "s"),
    (r"rh", "r"),
    (r"y", "i"),
    (r"(.)\1", r"\1"),
]
MIN_SHARED, MIN_SHARE, MIN_LISTED = 5, 0.20, 3


def fold(name):
    text = (name or "").lower()
    for pattern, replacement in FOLDS:
        text = re.sub(pattern, replacement, text)
    return text


def names(year, to_later, family, later):
    d = pd.read_parquet(DATA / "release" / str(year) / SEAT_TABLES["gp"])
    # a GP whose heading was not read (2000) has no name to compare
    d = d[d.gram_panchayat.fillna("").str.strip() != ""]
    district = d["district"] if year == later else d["district"].map(to_later)
    if district.isna().any():
        missing = sorted(d.loc[district.isna(), "district"].unique())
        raise SystemExit(f"{year} districts missing from the crosswalk: {missing}")
    d["group"] = district.replace(family)
    read = gp_match.read_names((i, None, n, {}) for i, n in d["gram_panchayat"].items())
    d["folded"] = [fold("".join(read[i].words)) for i in d.index]
    return d


def evidence(a, b):
    label = f"{a}_{b}"
    family = PAIRS[label]["family"]
    districts = pd.read_csv(CROSSWALKS / f"district_{a}_{b}.csv")
    to_later = dict(
        zip(districts[f"district_{a}"], districts[f"district_{b}"], strict=True)
    )
    left, right = names(a, to_later, family, b), names(b, to_later, family, b)
    rows = []
    for group in sorted(set(left["group"]) & set(right["group"])):
        lg, rg = left[left["group"] == group], right[right["group"] == group]
        for (da, ba), x in lg.groupby(["district", "block"]):
            for (db, bb), y in rg.groupby(["district", "block"]):
                shared = len(set(x["folded"]) & set(y["folded"]))
                if shared < MIN_LISTED:
                    continue
                share = shared / len(y)
                rows.append(
                    {
                        f"district_{a}": da,
                        f"block_{a}": ba,
                        f"district_{b}": db,
                        f"block_{b}": bb,
                        "proposed": "linked"
                        if shared >= MIN_SHARED or share >= MIN_SHARE
                        else "excluded",
                        "shared_gp_names": shared,
                        f"gps_{a}": len(x),
                        f"gps_{b}": len(y),
                        f"shared_share_of_{b}": round(share, 3),
                    }
                )
    out = DATA / "build" / "crosswalk_evidence" / f"block_{a}_{b}.csv"
    out.parent.mkdir(exist_ok=True)
    table = pd.DataFrame(rows)
    table.to_csv(out, index=False)
    return table, out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("earlier", type=int)
    ap.add_argument("later", type=int)
    args = ap.parse_args()
    table, out = evidence(args.earlier, args.later)
    print(f"{len(table)} candidate pairs -> {Path(out)}")


if __name__ == "__main__":
    main()
