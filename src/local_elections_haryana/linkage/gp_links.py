"""Link sarpanch seats between consecutive elections, 2000 to 2022.

No GP identifier survives between notifications, and blocks were split and
renamed in between. Districts and blocks are therefore matched through the
reviewed crosswalks in `data/manual/crosswalks/`, and a GP pair is a candidate only when
its two blocks form a `linked` row there. gp_match decides which names match.

The number of ward seats is the second fact. What it is worth is measured afresh for
each pair of elections, because a redrawing of wards between them makes a correct
pair more likely to differ.

Names the 2022 notifications printed in Kruti Dev are read in their romanized
form from `data/release/inferred/kruti_dev_names_2022.csv`.
"""

import argparse
import hashlib
import json
from importlib.metadata import version
from pathlib import Path

import gp_match
import pandas as pd

from local_elections_haryana.paths import SEAT_TABLES

DATA = Path("data")
OUT = DATA / "release" / "linkage"
REVIEW = DATA / "checks" / "gp_links_to_review.csv"
CROSSWALKS = DATA / "manual" / "crosswalks"
EXCEPTIONS = CROSSWALKS / "gp_exceptions.csv"
KRUTI = DATA / "release" / "inferred" / "kruti_dev_names_2022.csv"
KEY = ["district", "block", "sr_no", "gram_panchayat"]
SCRIPT = "english_english"
# Districts whose blocks moved between them share one blocking group.
PAIRS = {
    # Mewat district was formed in 2005 from Gurgaon's Nuh, Nagina, Punhana,
    # Firozpur Jhirka and Taoru blocks and Faridabad's Hathin.
    "2000_2005": {
        "years": (2000, 2005),
        "family": {"Mewat": "Gurgaon", "Faridabad": "Gurgaon"},
    },
    # Palwal district was formed in 2008 from Faridabad's Palwal, Hassanpur and
    # Hodal blocks and Mewat's Hathin.
    "2005_2010": {
        "years": (2005, 2010),
        "family": {"Palwal": "Faridabad", "Mewat": "Faridabad"},
    },
    "2010_2016": {"years": (2010, 2016), "family": {}},
    "2016_2022": {"years": (2016, 2022), "family": {"Charkhi Dadri": "Bhiwani"}},
}


def crosswalks(a, b):
    districts = pd.read_csv(CROSSWALKS / f"district_{a}_{b}.csv")
    blocks = pd.read_csv(CROSSWALKS / f"block_{a}_{b}.csv")
    linked = blocks[blocks["decision"] == "linked"]
    to_later = dict(
        zip(districts[f"district_{a}"], districts[f"district_{b}"], strict=True)
    )
    pairs = {
        ((getattr(r, f"district_{a}"), getattr(r, f"block_{a}")),
         (getattr(r, f"district_{b}"), getattr(r, f"block_{b}")))
        for r in linked.itertuples()
    }  # fmt: skip
    return to_later, pairs


def gps(year):
    # 2000 GPs whose printed serial was not read carry no sr_no
    d = pd.read_parquet(DATA / "release" / str(year) / SEAT_TABLES["gp"])
    d[KEY] = d[KEY].fillna("")
    wards = (
        pd.read_parquet(DATA / "release" / str(year) / SEAT_TABLES["ward"])
        .fillna(dict.fromkeys(KEY, ""))
        .groupby(KEY)
        .size()
        .rename("wards")
    )
    d = d.join(wards, on=KEY)
    # a GP whose heading was not read (2000) has no name to link on
    d = d[d.gram_panchayat.fillna("").str.strip() != ""]
    d = d[~d.duplicated(KEY, keep=False)].copy()
    d["name"] = d["gram_panchayat"]
    if year == 2022:
        kruti = pd.read_csv(KRUTI, dtype={"sr_no": str})
        latin = kruti.set_index(["district", "block", "sr_no", "gram_panchayat"])
        romanized = latin["gram_panchayat_latin"].reindex(d.set_index(KEY).index)
        d["name"] = romanized.where(romanized.notna(), d["name"].to_numpy()).to_numpy()
        # Bhattu Kalan is printed in both scripts; each GP counts once
        latin_seats = d.loc[d["script"] == "latin", KEY[:3]].drop_duplicates()
        again = d[KEY[:3]].merge(latin_seats, how="left", indicator=True)["_merge"]
        d = d[(d["script"] == "latin") | (again == "left_only").to_numpy()]
    d["key"] = d[KEY].astype(str).agg("|".join, axis=1)
    return d.set_index("key")


def names(frame):
    """A `gp_match.Name` for every GP, by key."""
    found = gp_match.read_names(
        (r.Index, (r.district, r.block), r.name, {"wards": wards})
        for r, wards in zip(
            frame.itertuples(name="GP"),
            frame["wards"].astype(object).where(frame["wards"].notna(), None),
            strict=True,
        )
    )
    return {k: n for k, n in found.items() if n.words}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def shuffled_wards(named, b):
    return named.groupby([f"district_{b}", f"block_{b}"])[f"wards_{b}"].transform(
        lambda s: s.sample(frac=1, random_state=1).to_numpy()
    )


def side_by_side(found, ga, gb, a, b):
    """Found pairs with both seats' columns, in the earlier seats' order."""
    cols = [*KEY, "name", "wards"]
    return (
        pd.concat(
            [
                ga.loc[found["left"].to_list(), cols]
                .add_suffix(f"_{a}")
                .reset_index(drop=True),
                gb.loc[found["right"].to_list(), cols]
                .add_suffix(f"_{b}")
                .reset_index(drop=True),
                found.drop("left", "right").to_pandas().round(3),
            ],
            axis=1,
        )
        .sort_values([f"{k}_{a}" for k in KEY])
        .reset_index(drop=True)
    )


def build_pair(label):
    a, b = PAIRS[label]["years"]
    _, blocks = crosswalks(a, b)
    ga, gb = gps(a), gps(b)
    left, right = names(ga), names(gb)
    later = {}
    for earlier_block, later_block in blocks:
        later.setdefault(earlier_block, set()).add(later_block)
    block_a = {r.Index: (r.district, r.block) for r in ga.itertuples()}
    block_b = {r.Index: (r.district, r.block) for r in gb.itertuples()}
    pairs = gp_match.candidates(
        {k: later.get(block_a[k], set()) for k in left},
        {k: {block_b[k]} for k in right},
    )
    wards = gp_match.Fact.from_names("wards", pairs, left, right, SCRIPT)
    same, different = gp_match.read_exceptions(
        EXCEPTIONS, label, dict(ga["name"]), dict(gb["name"])
    )
    links, review = gp_match.link(
        pairs, left, right, SCRIPT, facts=[wards], same=same, different=different
    )
    table = side_by_side(links, ga, gb, a, b)
    named = table[table["link_basis"] == "name"]
    scored = gp_match.score_pairs(pairs, left, right, SCRIPT, [wards])
    checks = {
        f"gps_{a}": len(ga),
        f"gps_{b}": len(gb),
        "linked": len(table),
        "linked_by_name": len(named),
        "linked_by_name_and_wards": int(
            (table["link_basis"] == "name_and_wards").sum()
        ),
        "to_review": review.height,
        "wards_agree_log_odds": round(wards.agree, 2),
        "wards_differ_log_odds": round(wards.differ, 2),
        "ward_count_agreement_name_links": round(
            float((named[f"wards_{a}"] == named[f"wards_{b}"]).mean()), 4
        ),
        "ward_count_agreement_shuffled_within_block": round(
            float((named[f"wards_{a}"] == shuffled_wards(named, b)).mean()), 4
        ),
        "half_hidden": gp_match.hold_out(scored),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"gp_{a}_{b}.parquet"
    table.to_parquet(path, index=False)
    inputs = [
        *(DATA / "release" / str(y) / SEAT_TABLES[t] for t in ("gp", "ward")
          for y in (a, b)),
        CROSSWALKS / f"block_{a}_{b}.csv",
        EXCEPTIONS,
        *([KRUTI] if 2022 in (a, b) else []),
    ]  # fmt: skip
    to_review = side_by_side(review, ga, gb, a, b)
    to_review.columns = [
        c.replace(f"_{a}", "_earlier").replace(f"_{b}", "_later") for c in to_review
    ]
    to_review.insert(0, "elections", label)
    return {
        "inputs": {str(p): sha(p) for p in inputs},
        "validation": checks,
        "file": {"path": path.name, "rows": len(table), "sha256": sha(path)},
    }, to_review


def build():
    built = {label: build_pair(label) for label in PAIRS}
    manifest = {
        "purpose": (
            "Research crosswalks between sarpanch seats of consecutive elections. "
            "A link states that names agree inside a reviewed block pair, not that "
            "boundaries are unchanged."
        ),
        "matcher": {
            "gp_match": version("gp-match"),
            "preclink": version("preclink"),
            "name_share": gp_match.NAME_SHARE,
        },
        "code_sha256": sha(__file__),
        "pairs": {label: entry for label, (entry, _) in built.items()},
    }
    REVIEW.parent.mkdir(parents=True, exist_ok=True)
    pd.concat([rows for _, rows in built.values()]).to_csv(REVIEW, index=False)
    (OUT / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(
        json.dumps({k: v["validation"] for k, v in manifest["pairs"].items()}, indent=2)
    )


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    build()
