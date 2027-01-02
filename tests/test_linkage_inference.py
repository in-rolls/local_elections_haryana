"""Rules behind the 2016-2022 links and the inferred winner sex."""

import gp_match
import pandas as pd

from local_elections_haryana.infer.kruti_names import kruti_text
from local_elections_haryana.infer.winner_sex import name_parts


def test_titles_are_removed_and_markers_read_from_the_last_word():
    assert name_parts("Smt. Sunita") == {
        "first_name": "sunita",
        "winner_woman_name_marker": 0,
        "winner_man_name_marker": 0,
        "winner_woman_name_title": 1,
    }
    assert name_parts("Jasbir Kaur")["winner_woman_name_marker"] == 1
    assert name_parts("Parveen Kumar")["winner_man_name_marker"] == 1
    assert name_parts("....")["first_name"] is None


def link(earlier, later):
    sides = [
        gp_match.read_names((n, "block", n, {}) for n in names)
        for names in (earlier, later)
    ]
    pairs = [(a, b) for a in earlier for b in later]
    links, _ = gp_match.link(pairs, *sides, "english_english")
    return dict(links.select("left", "right").iter_rows())


def test_twin_villages_numbers_and_directions_are_kept_apart():
    assert link(["Surpura Kalan"], ["Surpura Khurd"]) == {}
    assert link(["Ambala-II"], ["Ambala-I"]) == {}
    assert link(["Sanha Purvi"], ["Sanha Paschimi"]) == {}
    assert link(["Ambala-II", "Ambala-I"], ["Ambala 2", "Ambala 1"]) == {
        "Ambala-II": "Ambala 2",
        "Ambala-I": "Ambala 1",
    }


def test_kruti_dev_decodes_place_and_person_names():
    assert kruti_text("ekNjkSyh") == "माछरौली"
    assert kruti_text("<k.kh pkuujke") == "ढाणी चाननराम"


def test_crosswalk_decisions_are_explained_and_cover_2022():
    blocks = pd.read_csv("data/manual/crosswalks/block_2016_2022.csv")
    assert set(blocks["decision"]) <= {"linked", "excluded"}
    assert blocks["note"].notna().all()
    gp = pd.read_parquet(
        "data/release/2022/gram_panchayat_head_seat_reservation.parquet"
    )
    linked = blocks[blocks["decision"] == "linked"]
    covered = set(zip(linked["district_2022"], linked["block_2022"], strict=True))
    blocks_2022 = set(zip(gp["district"], gp["block"], strict=True))
    assert blocks_2022 - covered == {("Palwal", "Hodal")}


def test_links_are_one_to_one_within_linked_block_pairs():
    links = pd.read_parquet("data/release/linkage/gp_2016_2022.parquet")
    keys = ["district", "block", "sr_no", "gram_panchayat"]
    for year in (2016, 2022):
        assert not links.duplicated([f"{k}_{year}" for k in keys]).any()
    blocks = pd.read_csv("data/manual/crosswalks/block_2016_2022.csv")
    linked = blocks[blocks["decision"] == "linked"]
    allowed = set(
        zip(
            linked["district_2016"],
            linked["block_2016"],
            linked["district_2022"],
            linked["block_2022"],
            strict=True,
        )
    )
    pairs = zip(
        links["district_2016"],
        links["block_2016"],
        links["district_2022"],
        links["block_2022"],
        strict=True,
    )
    assert set(pairs) <= allowed


def test_2010_2016_links_stay_inside_linked_block_pairs():
    links = pd.read_parquet("data/release/linkage/gp_2010_2016.parquet")
    keys = ["district", "block", "sr_no", "gram_panchayat"]
    for year in (2010, 2016):
        assert not links.duplicated([f"{k}_{year}" for k in keys]).any()
    blocks = pd.read_csv("data/manual/crosswalks/block_2010_2016.csv")
    assert blocks["note"].notna().all()
    linked = blocks[blocks["decision"] == "linked"]
    allowed = set(
        zip(
            linked["district_2010"],
            linked["block_2010"],
            linked["district_2016"],
            linked["block_2016"],
            strict=True,
        )
    )
    pairs = zip(
        links["district_2010"],
        links["block_2010"],
        links["district_2016"],
        links["block_2016"],
        strict=True,
    )
    assert set(pairs) <= allowed


def test_2010_category_defects_are_reviewed():
    defects = pd.read_csv("data/manual/2010/category_defects.csv")
    assert set(defects["decision"]) <= {
        "reservation_unreliable",
        "keep",
        "parse_incomplete",
    }
    assert defects["reason"].notna().all()
    gp = pd.read_parquet(
        "data/release/2010/gram_panchayat_head_seat_reservation.parquet"
    )
    blocks = set(zip(gp["district"], gp["block"], strict=True))
    assert set(zip(defects["district"], defects["block"], strict=True)) <= blocks


def test_inferred_sex_columns_name_their_basis():
    for year in (2010, 2016, 2022):
        t = pd.read_parquet(
            f"data/release/inferred/winner_woman_probability_{year}.parquet"
        )
        assert "winner_woman_probability" in t
        assert "winner_woman_probability_method" in t
        assert not {"female_probability", "winner_woman", "gender"} & set(t)
        p = t["winner_woman_probability"].dropna()
        assert p.between(0, 1).all()


def test_ward_shuffle_keeps_same_named_blocks_in_separate_districts():
    from local_elections_haryana.linkage.gp_links import shuffled_wards

    named = pd.DataFrame(
        {
            "district_2022": ["A", "A", "B", "B"],
            "block_2022": ["Shared"] * 4,
            "wards_2022": [3, 4, 8, 9],
        }
    )
    shuffled = shuffled_wards(named, 2022)
    assert sorted(shuffled[:2]) == [3, 4]
    assert sorted(shuffled[2:]) == [8, 9]
