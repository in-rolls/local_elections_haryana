# Sarpanch seat links between consecutive elections

| File | Row |
| --- | --- |
| `gp_2000_2005.parquet` | A 2000 sarpanch seat paired with its 2005 seat |
| `gp_2005_2010.parquet` | A 2005 sarpanch seat paired with its 2010 seat |
| `gp_2010_2016.parquet` | A 2010 sarpanch seat paired with its 2016 seat |
| `gp_2016_2022.parquet` | A 2016 sarpanch seat paired with its 2022 seat |

Each side carries its source key (`district`, `block`, `sr_no`,
`gram_panchayat`), suffixed with its year, together with the name used for
matching and its number of ward seats. A link states that two GP names agree
inside a reviewed block pair. It is not an official identifier or proof of
unchanged boundaries.

A pair is a candidate only when its blocks form a `linked` row in
`data/manual/crosswalks/block_<earlier>_<later>.csv`.
[gp_match](https://github.com/in-rolls/gp_match) then decides which names match:
numbers, directions and twin-village words (Kalan, Khurd, Buzurg) must agree, other
letters are scored by how often such spellings swap them, and each GP must be the
other's best candidate by a clear margin. `name_share` is the score as a share of the
best the shorter name could reach.

- `link_basis = "name"`: `name_share` is at least 0.5, and neither name has a word,
  number or direction that the other lacks.
- `link_basis = "name_and_wards"`: the name alone falls short, and both elections have
  the same number of wards. About one unrelated pair in six shares a ward count, so a
  link here with a low `name_share` is the least certain kind.

Two GPs with one name in the same blocks stay unlinked, since nothing tells them
apart. They and other near misses are in `data/checks/gp_links_to_review.csv`.
[gp_exceptions.csv](../../manual/crosswalks/gp_exceptions.csv) lists pairs that
were read and rejected. Bhattu Kalan's 2022 GPs are printed in two scripts. Each links
once, to the Latin row.

| Pair | Linked | By name | By name and wards | To review | Wrong, half hidden |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2000→2005 | 5,574 | 5,489 | 85 | 155 | 4.2% |
| 2005→2010 | 5,766 | 5,626 | 140 | 13 | 3.5% |
| 2010→2016 | 5,600 | 5,565 | 35 | 83 | 4.2% |
| 2016→2022 | 5,734 | 5,662 | 72 | 23 | 4.2% |

The last column hides half the GPs on each side, so many have no true partner left, and
counts links that the full lists don't make. It compares matchers. It is not the error
rate of these files, where nearly every GP has a partner.

## Checks

| Pair | Same ward count, links by name | Same ward count, shuffled in block | Same winner name, linked | Same winner name, shuffled |
| --- | ---: | ---: | ---: | ---: |
| 2000→2005 | 39.5% | 16.3% | 0.93% | 0.13% |
| 2005→2010 | 97.0% | 16.4% | 1.18% | 0.21% |
| 2010→2016 | 48.4% | 14.3% | 0.79% | 0.07% |
| 2016→2022 | 92.1% | 15.2% | — | — |

The shuffle reorders the later seats once within each later district and block, with
seed 1. Winner names are compared by their letters alone and play no part in the links.

Wards were redrawn after the 2011 census, between 2010 and 2016, and again after the
2020 amendment. So a correct link can carry a different ward count, and what the count
is worth is measured separately for each pair of elections (`MANIFEST.json`).

Records whose key repeats within a year are left unlinked. Blocks that a
crosswalk excludes stay unlinked; their reasons are in the crosswalk. For 2010,
these are Palwal/Hassanpur, Karnal/Nissing and Fatehabad/Bhuna, whose 2010 rows
are missing or incomplete. `MANIFEST.json` records input and output hashes,
thresholds and these checks for each pair.

```sh
uv run python -m local_elections_haryana.linkage.gp_links
```
