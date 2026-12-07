# treasury-auction-check

Check a saved U.S. Treasury auctions table (Fiscal Data `auctions_query`) for broken layout and amounts that do not add up the way Treasury defines them.

[![Checks](https://github.com/bde-labs/treasury-auction-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/treasury-auction-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/treasury-auction-check treasury-auction-check auctions.json

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/treasury-auction-check
treasury-auction-check auctions.json

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/treasury-auction-check.git && cd treasury-auction-check
python3 -B -m treasury_auction_check samples/auctions.json
python3 -B -m treasury_auction_check --json samples/bad-totals.json
bash check
```

Output of `python3 -B -m treasury_auction_check samples/bad-totals.json` (exit code 1):

```text
samples/bad-totals.json TESTCUSIP7 2025-12-30 total-accepted error: total_accepted is 500000 above comp_accepted + noncomp_accepted + fima_noncomp_accepted + soma_accepted (1000000000)
samples/bad-totals.json TESTCUSIP7 2025-12-30 bid-to-cover error: bid_to_cover_ratio 2.700000 but (total_tendered - soma_tendered) / (total_accepted - soma_accepted) rounds to 2.60
samples/bad-totals.json TESTCUSIP8 2026-02-10 dealer-split error: primary_dealer + direct_bidder + indirect_bidder accepted is 50000000 above comp_accepted
...
```

An offline checker for a saved copy of the U.S. Treasury "Treasury Securities Auctions Data" table (the Fiscal Data `auctions_query` endpoint, one row per auctioned security). It tests whether the file is intact and whether its amounts add up the way Treasury's own field definitions say they must, and prints each problem with the CUSIP, the auction date and a plain reason.

This is an engineering demo. It does arithmetic on a saved table only. It says nothing about any security, price, auction result or trade, and it is not investment advice. Treasury's published data are the authority; when this tool and Treasury disagree, Treasury wins. The exact rules were measured on the table as read on 2026-12-02.

It reads only the file you name, writes nothing, and never uses the network. Python 3.9 or later, standard library only.

## Run

```
python3 -B -m treasury_auction_check [--json] FILE.json|FILE.csv
```

- `FILE.json` is the API response (`{"data": [...], "meta": {...}}`) or a bare list of row objects. Every value must be a JSON string.
- `FILE.csv` is the CSV form with the 114 field names as its header, in the API's order.
- The text `null` means a missing value.
- Each finding is one line: `<file> <cusip> <auction_date> <check> <severity>: <message>`. Lines about the whole file use `-` for the CUSIP and date. A CUSIP that is not 1 to 12 capital letters or digits, or a date that is not a real `YYYY-MM-DD` date, prints as `?`.
- Then `result rows=<n> errors=<e> warnings=<w> infos=<i>`, a `counts` line with the number of findings per check, and a `not checked:` line.
- `--json` prints the same as one JSON object instead.
- Exit code: 2 when the file cannot be read or is not one of the two forms; else 1 when there is any error; else 0.

## Checks

- `layout` (error): a file that is not UTF-8, holds a NUL byte, is not valid JSON or CSV, or does not have exactly the 114 fields stops with one finding. In a row: a null `cusip`, `announcemt_date`, `auction_date`, `issue_date` or `maturity_date`; a value in one of the 62 number fields that is not a plain decimal (up to 20 digits on each side of the point, an optional leading minus); a value in one of the 14 date fields that is not a real `YYYY-MM-DD` date; dates out of order (`announcemt_date` <= `auction_date` <= `issue_date` <= `maturity_date`); a repeated (`cusip`, `issue_date`). A row with a layout error is not checked further. In the CSV form only, a number written with a leading apostrophe before the minus sign (`'-0.0150`) is read as negative, because Fiscal Data's CSV export writes negative numbers that way.
- `total-accepted`, `total-tendered` (error, detail rows only): `total_accepted` = `comp_accepted` + `noncomp_accepted` + `fima_noncomp_accepted` + `soma_accepted`, and `total_tendered` = `comp_tendered` + `noncomp_accepted` + `fima_noncomp_tendered` + `soma_tendered`, exactly. A detail row is a row whose `comp_accepted` is not null.
- `dealer-split` (error, detail rows only): the primary dealer, direct bidder and indirect bidder amounts must add up to `comp_accepted`, and to `comp_tendered` for the tendered side.
- `bid-to-cover` (error, detail rows only): `bid_to_cover_ratio` must equal (`total_tendered` - `soma_tendered`) / (`total_accepted` - `soma_accepted`), rounded half up to two decimals. `btc-zero-awards` (warning) when the divisor is 0. `btc-no-detail` (info) counts rows that carry a ratio but no components.
- `accepted-over-tendered` (warning): an accepted amount above its tendered amount, for the totals and for each bidder class.
- `max-comp-award` (warning): `max_comp_award` that is not exactly 35% of `offering_amt`. The data dictionary gives 35% as the current rule; earlier values are not known.
- `legacy-yield-order` (info): `low_yield` above `high_yield`. Reported, not judged.
- `skipped` (info): how many rows each rule skipped because a needed field is null or the row has a layout error. A null amount is never treated as 0.

All amounts and ratios are exact decimals; no floating point is used.

## Not checked

Price, yield and discount-rate math, CUSIP check digits, coupon rules, TIPS and floating-rate fields, the components of rows without `comp_accepted`, and what any auction means for markets.

## Tests

```
bash check
```

The tests build tiny made-up tables in memory (six invented rows with CUSIPs such as `TESTCUSIP1`). No real Treasury file is included.

## Samples

`samples/auctions.json` (three clean rows, exit 0) and `samples/bad-totals.json` (two rows with broken totals, exit 1) are synthetic API-shaped files built from the made-up test rows (`TESTCUSIP*`). They are not Treasury data.

## Contributing

Bug reports and ideas are welcome. Open an issue at https://github.com/bde-labs/treasury-auction-check/issues or start a thread at https://github.com/bde-labs/treasury-auction-check/discussions. Run `bash check` before you send a pull request.
