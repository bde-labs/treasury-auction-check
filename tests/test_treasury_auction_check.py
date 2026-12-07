"""Offline tests for treasury_auction_check. Every table is made up in memory."""

import csv
import io
import json
import unittest

from treasury_auction_check.cli import FOOTER, USAGE, InputError, main
from treasury_auction_check.fields import FIELDS

BILL = {
    "record_date": "2026-01-02", "cusip": "TESTCUSIP1", "security_type": "Bill", "security_term": "13-Week",
    "announcemt_date": "2025-12-29", "auction_date": "2025-12-30", "issue_date": "2026-01-02",
    "maturity_date": "2026-04-02", "offering_amt": "1000000000", "max_comp_award": "350000000",
    "comp_tendered": "2500000000", "comp_accepted": "900000000", "noncomp_accepted": "80000000",
    "fima_noncomp_accepted": "20000000", "fima_noncomp_tendered": "20000000",
    "soma_accepted": "0", "soma_tendered": "0", "total_accepted": "1000000000", "total_tendered": "2600000000",
    "bid_to_cover_ratio": "2.600000",
    "primary_dealer_accepted": "500000000", "direct_bidder_accepted": "100000000",
    "indirect_bidder_accepted": "300000000", "primary_dealer_tendered": "1500000000",
    "direct_bidder_tendered": "200000000", "indirect_bidder_tendered": "800000000",
}
NOTE = {
    "record_date": "2026-02-17", "cusip": "TESTCUSIP2", "security_type": "Note", "security_term": "10-Year",
    "announcemt_date": "2026-02-05", "auction_date": "2026-02-10", "issue_date": "2026-02-17",
    "maturity_date": "2036-02-15", "offering_amt": "2000000000", "max_comp_award": "700000000",
    "comp_tendered": "5000000000", "comp_accepted": "1900000000", "noncomp_accepted": "90000000",
    "fima_noncomp_accepted": "10000000", "fima_noncomp_tendered": "10000000",
    "soma_accepted": "500000000", "soma_tendered": "500000000", "total_accepted": "2500000000",
    "total_tendered": "5600000000", "bid_to_cover_ratio": "2.550000",
    "primary_dealer_accepted": "1000000000", "direct_bidder_accepted": "300000000",
    "indirect_bidder_accepted": "600000000", "primary_dealer_tendered": "2500000000",
    "direct_bidder_tendered": "700000000", "indirect_bidder_tendered": "1800000000",
    "low_yield": "4.100000", "high_yield": "4.2500", "spread": "-0.0150",
}
BOND = {
    "record_date": "2026-02-17", "cusip": "TESTCUSIP3", "security_type": "Bond", "security_term": "30-Year",
    "announcemt_date": "2026-02-05", "auction_date": "2026-02-12", "issue_date": "2026-02-17",
    "maturity_date": "2056-02-15", "offering_amt": "500000000", "max_comp_award": "175000000",
    "comp_tendered": "1207500000", "comp_accepted": "495000000", "noncomp_accepted": "4000000",
    "fima_noncomp_accepted": "1000000", "fima_noncomp_tendered": "1000000",
    "soma_accepted": "0", "soma_tendered": "0", "total_accepted": "500000000", "total_tendered": "1212500000",
    "bid_to_cover_ratio": "2.430000",
    "primary_dealer_accepted": "200000000", "direct_bidder_accepted": "95000000",
    "indirect_bidder_accepted": "200000000", "primary_dealer_tendered": "600000000",
    "direct_bidder_tendered": "200000000", "indirect_bidder_tendered": "407500000",
    "low_yield": "4.500000", "high_yield": "4.6100",
}
OLD_NOTE = {
    "record_date": "1985-05-15", "cusip": "TESTCUSIP4", "security_type": "Note", "security_term": "3-Year",
    "announcemt_date": "1985-05-01", "auction_date": "1985-05-07", "issue_date": "1985-05-15",
    "maturity_date": "1988-05-15", "offering_amt": "9000000000", "total_accepted": "9000000000",
    "total_tendered": "20000000000", "bid_to_cover_ratio": "2.220000",
    "low_yield": "10.500000", "high_yield": "10.6000",
}
OLD_BOND = {
    "record_date": "1980-05-15", "cusip": "TESTCUSIP5", "security_type": "Bond", "security_term": "30-Year",
    "announcemt_date": "1980-04-30", "auction_date": "1980-05-07", "issue_date": "1980-05-15",
    "maturity_date": "2010-05-15", "offering_amt": "2000000000", "total_accepted": "2000000000",
    "total_tendered": "4000000000", "low_yield": "9.950000", "high_yield": "9.7500",
}
NO_RESULTS = {
    "record_date": "2026-10-19", "cusip": "TESTCUSIP6", "security_type": "Bill", "security_term": "6-Week",
    "announcemt_date": "2026-10-16", "auction_date": "2026-10-20", "issue_date": "2026-10-22",
    "maturity_date": "2026-12-03", "offering_amt": "3000000000", "max_comp_award": "1050000000",
}
BASE = (BILL, NOTE, BOND, OLD_NOTE, OLD_BOND, NO_RESULTS)

INFO_LINES = [
    "{f} TESTCUSIP5 1980-05-07 legacy-yield-order info: low_yield 9.950000 is above high_yield 9.7500; "
    "reported, not judged",
    "{f} - - layout info: 6 rows, {nulls} null cells, 3 detail rows (comp_accepted not null)",
    "{f} - - btc-no-detail info: 1 rows have a bid_to_cover_ratio but no components; not checked",
    "{f} - - skipped info: rows not checked by a rule because a needed field is null or the row has a layout "
    "error: layout=0 total-accepted=0 total-tendered=0 dealer-split=0 bid-to-cover=0 "
    "accepted-over-tendered=1 max-comp-award=2 legacy-yield-order=2",
]
BASE_NULLS = 6 * 114 - sum(len(row) for row in BASE)


def rows(*changes):
    """The six base rows as full 114-field dicts, with (index, field, value) changes applied."""
    table = []
    for row in BASE:
        full = {name: "null" for name in FIELDS}
        full.update(row)
        table.append(full)
    for index, name, value in changes:
        table[index][name] = value
    return table


def as_json(table, api=True):
    doc = {"data": table, "meta": {"count": len(table)}} if api else table
    return json.dumps(doc).encode("utf-8")


def as_csv(table, header=FIELDS):
    out = io.StringIO()
    writer = csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\n")
    writer.writerow(header)
    for row in table:
        writer.writerow([row.get(name, "") for name in header])
    return out.getvalue().encode("utf-8")


def run(argv, files):
    def reader(path):
        if path not in files:
            raise InputError("cannot read the file")
        return files[path]

    stdout, stderr = io.StringIO(), io.StringIO()
    code = main(argv, stdout, stderr, reader=reader)
    return code, stdout.getvalue().splitlines(), stderr.getvalue()


def findings(lines):
    """Finding lines only: no info lines and no result, counts or footer lines."""
    return [line for line in lines if " info: " not in line and not line.startswith(("result ", "counts "))
            and line != FOOTER]


class LayoutTests(unittest.TestCase):
    def test_clean_table_only_info(self):
        code, out, err = run(["t.json"], {"t.json": as_json(rows())})
        expected = [line.format(f="t.json", nulls=BASE_NULLS) for line in INFO_LINES]
        expected += [
            "result rows=6 errors=0 warnings=0 infos=4",
            "counts btc-no-detail=1 layout=1 legacy-yield-order=1 skipped=1",
            FOOTER,
        ]
        self.assertEqual((code, out, err), (0, expected, ""))

    def test_bare_list_and_csv_forms(self):
        table = rows((1, "spread", "'-0.0150"))
        for path, data in (("b.json", as_json(rows(), api=False)), ("t.csv", as_csv(table))):
            code, out, err = run([path], {path: data})
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(out[:4], [line.format(f=path, nulls=BASE_NULLS) for line in INFO_LINES])

    def test_apostrophe_only_in_csv_numbers(self):
        table = rows((1, "spread", "'-0.0150"))
        code, out, _ = run(["t.json"], {"t.json": as_json(table)})
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), ["t.json TESTCUSIP2 2026-02-10 layout error: spread is not a decimal number"])
        table = rows((1, "spread", "'0.0150"))
        code, out, _ = run(["t.csv"], {"t.csv": as_csv(table)})
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), ["t.csv TESTCUSIP2 2026-02-10 layout error: spread is not a decimal number"])

    def test_repeated_key_and_date_order(self):
        table = rows((2, "cusip", "TESTCUSIP2"), (0, "maturity_date", "2025-12-31"),
                     (4, "announcemt_date", "1980-05-07"))
        code, out, _ = run(["t.json"], {"t.json": as_json(table)})
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "t.json TESTCUSIP1 2025-12-30 layout error: issue_date is after maturity_date",
            "t.json TESTCUSIP2 2026-02-12 layout error: cusip and issue_date repeat data row 2",
        ])
        self.assertIn("layout=2 total-accepted=0", out[-4])
        table = rows((1, "announcemt_date", "2026-02-11"), (3, "issue_date", "1985-05-06"))
        code, out, _ = run(["t.json"], {"t.json": as_json(table)})
        self.assertEqual(findings(out), [
            "t.json TESTCUSIP2 2026-02-10 layout error: announcemt_date is after auction_date",
            "t.json TESTCUSIP4 1985-05-07 layout error: auction_date is after issue_date",
        ])

    def test_bad_values(self):
        table = rows((0, "comp_tendered", "abc"), (0, "announcemt_date", "2026-01-01"),
                     (1, "auction_date", "2026-13-01"), (1, "dated_date", "2026-02-30"), (2, "cusip", "null"), (3, "total_tendered", "1e9"),
                     (4, "high_yield", "+9.7500"), (5, "offering_amt", "3000000000."))
        code, out, _ = run(["t.json"], {"t.json": as_json(table)})
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "t.json TESTCUSIP1 2025-12-30 layout error: comp_tendered is not a decimal number",
            "t.json TESTCUSIP2 ? layout error: auction_date is not a YYYY-MM-DD date",
            "t.json TESTCUSIP2 ? layout error: dated_date is not a YYYY-MM-DD date",
            "t.json ? 2026-02-12 layout error: cusip is null",
            "t.json TESTCUSIP4 1985-05-07 layout error: total_tendered is not a decimal number",
            "t.json TESTCUSIP5 1980-05-07 layout error: high_yield is not a decimal number",
            "t.json TESTCUSIP6 2026-10-20 layout error: offering_amt is not a decimal number",
        ])
        self.assertIn("6 rows, %d null cells, 3 detail rows" % BASE_NULLS, out[-6])
        self.assertIn("0 rows have a bid_to_cover_ratio", out[-5])
        self.assertIn("layout=6 total-accepted=0", out[-4])

    def test_csv_layout_stops(self):
        header = [name for name in FIELDS if name != "soma_tendered"]
        code, out, err = run(["t.csv"], {"t.csv": as_csv(rows(), header=header)})
        self.assertEqual((code, err), (2, ""))
        self.assertEqual(out, [
            "t.csv - - layout error: the CSV header is not the 114 auctions_query fields in order "
            "(first difference at column 98: expected soma_tendered)",
            "result rows=0 errors=1 warnings=0 infos=0",
            "counts layout=1",
            FOOTER,
        ])
        cases = [
            (as_csv(rows()) + b'"x"\n', "CSV data row 7 has 1 cells, not 114"),
            (as_csv(rows()) + b'"1",' * 114 + b'"1"\n', "CSV data row 7 has 115 cells, not 114"),
            (b"", "the CSV file has no header row"),
            (as_csv(rows(), header=FIELDS + ("extra",)),
             "the CSV header is not the 114 auctions_query fields in order "
             "(first difference at column 115: expected the end of the header)"),
        ]
        for data, message in cases:
            code, out, _ = run(["t.csv"], {"t.csv": data})
            self.assertEqual((code, out[0]), (2, "t.csv - - layout error: " + message))

    def test_json_stops(self):
        missing = rows()
        del missing[2]["soma_tendered"]
        missing[2]["Soma_Tendered"] = "0"
        not_text = rows()
        not_text[0]["total_accepted"] = 1000000000
        cases = [
            (b"{", "the file is not valid JSON"),
            (b'{"meta": {}}', 'the JSON is neither {"data": [...]} nor a list of rows'),
            (b'{"data": [1]}', "data row 1 is not a JSON object"),
            (as_json(missing), "data row 3 does not have exactly the 114 auctions_query fields "
                               "(missing: soma_tendered; unknown: 1)"),
            (as_json(not_text), "data row 1 field total_accepted is not a JSON string"),
            (b'{"data": [], "data": []}', "the JSON repeats a field name in an object"),
            (b'{"data": []}\x00', "the file contains a NUL byte"),
            (b'{"data": ["\xff"]}', "the file is not UTF-8 text"),
        ]
        for data, message in cases:
            code, out, err = run(["t.json"], {"t.json": data})
            self.assertEqual((code, out[0], err), (2, "t.json - - layout error: " + message, ""))


class TotalsTests(unittest.TestCase):
    def test_total_accepted_one_dollar_high(self):
        code, out, _ = run(["t.json"], {"t.json": as_json(rows((0, "total_accepted", "1000000001")))})
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "t.json TESTCUSIP1 2025-12-30 total-accepted error: total_accepted is 1 above comp_accepted + "
            "noncomp_accepted + fima_noncomp_accepted + soma_accepted (1000000000)",
        ])

    def test_total_tendered_one_dollar_low(self):
        code, out, _ = run(["t.json"], {"t.json": as_json(rows((1, "total_tendered", "5599999999")))})
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "t.json TESTCUSIP2 2026-02-10 total-tendered error: total_tendered is 1 below comp_tendered + "
            "noncomp_accepted + fima_noncomp_tendered + soma_tendered (5600000000)",
        ])

    def test_dealer_split_ten_million_low(self):
        code, out, _ = run(["t.json"], {"t.json": as_json(rows((1, "direct_bidder_accepted", "290000000")))})
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "t.json TESTCUSIP2 2026-02-10 dealer-split error: primary_dealer + direct_bidder + indirect_bidder "
            "accepted is 10000000 below comp_accepted",
        ])
        table = rows((2, "indirect_bidder_accepted", "200000005"), (2, "primary_dealer_tendered", "600000007"))
        code, out, _ = run(["t.json"], {"t.json": as_json(table)})
        self.assertEqual(findings(out), [
            "t.json TESTCUSIP3 2026-02-12 dealer-split error: primary_dealer + direct_bidder + indirect_bidder "
            "accepted is 5 above comp_accepted; primary_dealer + direct_bidder + indirect_bidder tendered is "
            "7 above comp_tendered",
        ])

    def test_null_term_skips_rule(self):
        table = rows((0, "fima_noncomp_accepted", "null"), (1, "direct_bidder_tendered", "null"))
        code, out, _ = run(["t.json"], {"t.json": as_json(table)})
        self.assertEqual((code, findings(out)), (0, []))
        self.assertIn("layout=0 total-accepted=1 total-tendered=0 dealer-split=1 bid-to-cover=0 "
                      "accepted-over-tendered=1 max-comp-award=2", out[-4])


class BidToCoverTests(unittest.TestCase):
    def test_ratio_one_hundredth_off(self):
        code, out, _ = run(["t.json"], {"t.json": as_json(rows((0, "bid_to_cover_ratio", "2.610000")))})
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "t.json TESTCUSIP1 2025-12-30 bid-to-cover error: bid_to_cover_ratio 2.610000 but "
            "(total_tendered - soma_tendered) / (total_accepted - soma_accepted) rounds to 2.60",
        ])

    def test_ratio_with_soma_included(self):
        code, out, _ = run(["t.json"], {"t.json": as_json(rows((1, "bid_to_cover_ratio", "2.240000")))})
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "t.json TESTCUSIP2 2026-02-10 bid-to-cover error: bid_to_cover_ratio 2.240000 but "
            "(total_tendered - soma_tendered) / (total_accepted - soma_accepted) rounds to 2.55 "
            "(the stored value is the ratio with SOMA included)",
        ])

    def test_half_up_rounding(self):
        code, out, _ = run(["t.json"], {"t.json": as_json(rows((2, "bid_to_cover_ratio", "2.420000")))})
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "t.json TESTCUSIP3 2026-02-12 bid-to-cover error: bid_to_cover_ratio 2.420000 but "
            "(total_tendered - soma_tendered) / (total_accepted - soma_accepted) rounds to 2.43",
        ])

    def test_zero_awards_warning(self):
        table = rows((1, "comp_accepted", "0"), (1, "noncomp_accepted", "0"), (1, "fima_noncomp_accepted", "0"),
                     (1, "total_accepted", "500000000"), (1, "primary_dealer_accepted", "0"),
                     (1, "direct_bidder_accepted", "0"), (1, "indirect_bidder_accepted", "0"),
                     (1, "comp_tendered", "5090000000"),
                     (1, "primary_dealer_tendered", "2590000000"))
        code, out, _ = run(["t.json"], {"t.json": as_json(table)})
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "t.json TESTCUSIP2 2026-02-10 btc-zero-awards warning: total_accepted - soma_accepted is 0; "
            "bid-to-cover not computed",
        ])


class PlausibleTests(unittest.TestCase):
    def test_accepted_over_tendered(self):
        table = rows((3, "total_tendered", "8999999999"), (0, "direct_bidder_tendered", "99999999"),
                     (0, "primary_dealer_tendered", "1600000001"), (4, "total_tendered", "2000000000"))
        code, out, _ = run(["t.json"], {"t.json": as_json(table)})
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "t.json TESTCUSIP1 2025-12-30 accepted-over-tendered warning: direct_bidder_accepted 100000000 is "
            "above direct_bidder_tendered 99999999",
            "t.json TESTCUSIP4 1985-05-07 accepted-over-tendered warning: total_accepted 9000000000 is above "
            "total_tendered 8999999999",
        ])

    def test_max_comp_award_34_percent(self):
        code, out, _ = run(["t.json"], {"t.json": as_json(rows((5, "max_comp_award", "1020000000")))})
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "t.json TESTCUSIP6 2026-10-20 max-comp-award warning: max_comp_award 1020000000 is not 35% of "
            "offering_amt 3000000000 (1050000000.00); the data dictionary gives 35% as the current rule and "
            "earlier values are not known",
        ])


class CliTests(unittest.TestCase):
    def test_usage_errors(self):
        cases = [
            ([], "exactly one FILE is required"),
            (["a.json", "b.json"], "exactly one FILE is required"),
            (["--json", "--json", "a.json"], "--json given twice"),
            (["-v", "a.json"], 'unexpected option "-v"'),
        ]
        for argv, problem in cases:
            self.assertEqual(run(argv, {}), (2, [], "error: %s\n%s\n" % (problem, USAGE)))

    def test_input_errors(self):
        self.assertEqual(run(["t.txt"], {"t.txt": b""}),
                         (2, [], "t.txt: input error: the file name does not end in .json or .csv\n"))
        code, out, err = run(["\udcff.json"], {"\udcff.json": b"[]"})
        self.assertEqual((code, out[0], err), (0, "\\udcff.json - - layout info: 0 rows, 0 null cells, 0 detail "
                                                   "rows (comp_accepted not null)", ""))
        self.assertEqual(run(["gone.csv"], {}), (2, [], "gone.csv: input error: cannot read the file\n"))

    def test_json_output(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        code = main(["--json", "t.json"], stdout, stderr,
                    reader=lambda path: as_json(rows((1, "total_tendered", "5599999999"))))
        doc = json.loads(stdout.getvalue())
        self.assertEqual((code, stderr.getvalue()), (1, ""))
        self.assertEqual(sorted(doc), ["counts", "errors", "file", "findings", "infos", "input_error",
                                       "not_checked", "rows", "stopped", "warnings"])
        self.assertEqual((doc["file"], doc["input_error"], doc["stopped"], doc["rows"]), ("t.json", None, False, 6))
        self.assertEqual((doc["errors"], doc["warnings"], doc["infos"]), (1, 0, 4))
        self.assertEqual(doc["counts"], {"btc-no-detail": 1, "layout": 1, "legacy-yield-order": 1,
                                         "skipped": 1, "total-tendered": 1})
        self.assertEqual(doc["findings"][0], {"cusip": "TESTCUSIP2", "auction_date": "2026-02-10",
                                              "check": "total-tendered", "severity": "error",
                                              "message": "total_tendered is 1 below comp_tendered + "
                                                         "noncomp_accepted + fima_noncomp_tendered + "
                                                         "soma_tendered (5600000000)"})
        self.assertEqual(doc["not_checked"], FOOTER)
        stdout = io.StringIO()
        code = main(["--json", "gone.json"], stdout, io.StringIO(), reader=lambda path: (_ for _ in ()).throw(
            InputError("cannot read the file")))
        doc = json.loads(stdout.getvalue())
        self.assertEqual((code, doc["input_error"], doc["findings"], doc["rows"]), (2, "cannot read the file", [], 0))
        stdout = io.StringIO()
        code = main(["--json", "t.json"], stdout, io.StringIO(), reader=lambda path: b"{")
        doc = json.loads(stdout.getvalue())
        self.assertEqual((code, doc["stopped"], doc["errors"], doc["rows"]), (2, True, 1, 0))
        self.assertEqual(doc["findings"], [{"cusip": "-", "auction_date": "-", "check": "layout",
                                            "severity": "error", "message": "the file is not valid JSON"}])


if __name__ == "__main__":
    unittest.main()
