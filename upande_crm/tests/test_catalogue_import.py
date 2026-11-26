"""Tests for the offer-sheet import (api/catalogue_import.py).

The sample workbook is built here, shaped like Marginpar's Oct–Dec 2026 offer
sheet: terms above the table, a group-header row (Product / VBN / Grade / Color /
Standard Box / 1/8th box / an events block / Photos), a sub-header row, merged
group headers, hyperlinked photo cells, and a summary row that is not a single
variety.
"""

import os
from io import BytesIO

import frappe
import openpyxl
from frappe.tests.utils import FrappeTestCase

from upande_crm.api import catalogue_import as I
from upande_crm.catalogue_setup import ensure_setup, get_setup

REAL_SHEET = "/home/austin/Downloads/Marginpar FOB Combined pricelist Oct-Dec 2026 final.xlsx"

ROWS = [
    # product, vbn, grade, color, std pack, bunch, price, tier, weight, eighth pack, eighth price, xmas, url
    ("Agapanthus 'Gletsjer'", 114199, "50 cm", "White", 320, "x10", 0.1856, 0.174, 11.28, None, None, 0.232,
     "https://www.marginpar.com/flowers/agapanthus-gletsjer"),
    ("Agapanthus 'Gletsjer'", 114199, "60 cm", "White", 300, "x10", 0.232, 0.2204, 11.28, 50, 0.2668, 0.29,
     "https://www.marginpar.com/flowers/agapanthus-gletsjer"),
    ("Aster (5 varieties)", None, "50 cm", "All", 800, "x25", 0.1392, 0.1276, 9.7, None, None, None,
     "https://www.marginpar.com/flowers"),
    ("Aster (Novi Belgii Grp) Dark Milka", 15557, "70 cm", "Purple", 400, "x25", 0.2088, 0.1972, 10.7, 50,
     0.2436, 0.3045, "https://www.marginpar.com/flowers/aster-dark-milka"),
]


def _tab(wb, title, factor):
    ws = wb.create_sheet(title)
    ws["B3"] = "Basic Lead Time:   5 Days From Day of Order"
    ws["B8"] = "Boxes we use: We use Marginpar branded boxes only"
    ws["B13"] = "Version date: 25 August 2026"
    ws["F13"] = "Fob Prices Sept-Dec 2026"
    ws["M13"] = "events prices"
    for col, val in {"B": "Product", "C": "VBN", "D": "Grade", "E": "Color", "F": "Standard Box",
                     "K": " 1/8th box", "M": "Standard Box", "N": " 1/8th box", "O": "Photos (Website)"}.items():
        ws[f"{col}14"] = val
    ws.merge_cells("F14:J14")
    ws.merge_cells("K14:L14")
    for col, val in {"F": "Packrate ", "G": "Bunch ", "H": " Price ", "I": "Price >4 boxes", "J": "Weight ",
                     "K": "Packrate", "L": "Price", "M": "Xmass/Saints Prices"}.items():
        ws[f"{col}15"] = val
    ws["J16"] = "100x33x20 (cm)"
    for i, r in enumerate(ROWS):
        n = 17 + i
        prod, vbn, grade, color, pack, bunch, price, tier, weight, epack, eprice, xmas, url = r
        for col, val in zip("BCDEFGHIJKLM", (prod, vbn, grade, color, pack, bunch,
                                              price * factor, tier * factor, weight, epack,
                                              eprice * factor if eprice else None, xmas)):
            ws[f"{col}{n}"] = val
        ws[f"O{n}"] = prod + " | Marginpar"
        ws[f"O{n}"].hyperlink = url


def sample_sheet():
    wb = openpyxl.Workbook()
    wb.active.title = "FOB Offersheet Oct-Dec 2026 fin"
    _tab(wb, "USD", 1)
    _tab(wb, "Euro", 0.86)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _line(lines, product, grade, box_type="Standard Box"):
    return next(l for l in lines if l["product"] == product and l["grade"] == grade and l["box_type"] == box_type)


class TestParse(FrappeTestCase):
    def test_parses_standard_and_eighth_box_lines(self):
        lines = I.parse_offer_sheet(sample_sheet(), ["USD", "EUR"])["lines"]
        std = _line(lines, "Agapanthus 'Gletsjer'", "60cm")
        eighth = _line(lines, "Agapanthus 'Gletsjer'", "60cm", "1/8th Box")
        self.assertEqual((std["pack_qty"], std["bunch"], std["weight"], std["color"]), (300, "10", 11.28, "White"))
        self.assertEqual(std["prices"]["USD"]["price"], 0.23)
        self.assertEqual(std["prices"]["USD"]["tier"], 0.22)
        self.assertEqual(eighth["pack_qty"], 50)
        self.assertEqual(eighth["bunch"], "10")
        self.assertEqual(eighth["prices"]["USD"]["price"], 0.27)
        self.assertNotIn("tier", eighth["prices"]["USD"])
        self.assertEqual(std["info_url"], "https://www.marginpar.com/flowers/agapanthus-gletsjer")
        self.assertEqual(std["vbn"], "114199")

    def test_no_eighth_line_without_eighth_price(self):
        lines = I.parse_offer_sheet(sample_sheet(), ["USD"])["lines"]
        self.assertFalse([l for l in lines if l["grade"] == "50cm" and l["box_type"] == "1/8th Box"])

    def test_events_block_is_ignored(self):
        lines = I.parse_offer_sheet(sample_sheet(), ["USD"])["lines"]
        std = _line(lines, "Aster (Novi Belgii Grp) Dark Milka", "70cm")
        self.assertEqual(std["prices"]["USD"]["price"], 0.21)  # not the 0.3045 Xmas price

    def test_joins_usd_and_eur_tabs(self):
        lines = I.parse_offer_sheet(sample_sheet(), ["USD", "EUR"])["lines"]
        std = _line(lines, "Agapanthus 'Gletsjer'", "60cm")
        self.assertEqual(std["prices"]["EUR"]["price"], 0.2)
        self.assertEqual(len(lines), 6)  # 4 standard + 2 eighth, not doubled by the second tab

    def test_only_requested_currencies(self):
        lines = I.parse_offer_sheet(sample_sheet(), ["USD"])["lines"]
        self.assertTrue(all(set(l["prices"]) == {"USD"} for l in lines))

    def test_terms_come_from_above_the_table(self):
        terms = I.parse_offer_sheet(sample_sheet(), ["USD"])["terms"]
        self.assertIn("5 Days From Day of Order", terms)
        self.assertIn("branded boxes", terms)
        self.assertNotIn("Version date", terms)

    def test_no_currency_tab_raises(self):
        with self.assertRaises(frappe.ValidationError):
            I.parse_offer_sheet(sample_sheet(), ["GBP"])

    def test_real_sheet_smoke(self):
        if not os.path.exists(REAL_SHEET):
            self.skipTest("real offer sheet not on this machine")
        with open(REAL_SHEET, "rb") as fh:
            out = I.parse_offer_sheet(fh.read(), ["USD", "EUR"])
        self.assertGreater(len(out["lines"]), 100)
        self.assertTrue(all(l["prices"] for l in out["lines"]))


class TestMatch(FrappeTestCase):
    def tearDown(self):
        frappe.db.rollback()

    def _item(self, name):
        group = frappe.db.get_value("Item Group", {"is_group": 0}, "name")
        return frappe.get_doc({"doctype": "Item", "item_code": name, "item_name": name, "item_group": group,
                               "stock_uom": "Nos", "is_stock_item": 0}).insert(ignore_permissions=True).name

    def test_exact_and_normalised_names_match(self):
        milka = self._item("Aster (Novi Belgii Grp) Dark Milka TEST")
        glet = self._item("Agapanthus Gletsjer TEST")
        rows = [{"product": "Aster (Novi Belgii Grp) Dark Milka TEST", "vbn": None},
                {"product": "Agapanthus 'Gletsjer' test", "vbn": None}]
        out = I.match_items(rows)
        self.assertEqual((out[0]["item"], out[0]["match"]), (milka, "name"))
        self.assertEqual((out[1]["item"], out[1]["match"]), (glet, "normalised"))

    def test_summary_row_unmatched(self):
        out = I.match_items([{"product": "Aster (5 varieties) nowhere", "vbn": None}])
        self.assertIsNone(out[0]["item"])
        self.assertIsNone(out[0]["match"])


class TestSpecImport(FrappeTestCase):
    def test_import_fills_spec_columns(self):
        wb = openpyxl.load_workbook(BytesIO(sample_sheet()))
        for title in ("USD", "Euro"):
            ws = wb[title]
            ws["P14"] = "Vase life"
            ws["P17"] = "14 days"
        buf = BytesIO()
        wb.save(buf)
        lines = I.parse_offer_sheet(buf.getvalue(), ["USD"], spec_headers={"vase_life": ["vase life"]})["lines"]
        std = _line(lines, "Agapanthus 'Gletsjer'", "50cm")
        self.assertEqual(std["specs"], {"vase_life": "14 days"})
        self.assertEqual(_line(lines, "Agapanthus 'Gletsjer'", "60cm")["specs"], {})

    def test_without_spec_headers_unchanged(self):
        lines = I.parse_offer_sheet(sample_sheet(), ["USD"])["lines"]
        self.assertNotIn("specs", lines[0])


# Marginpar's proposed flat sheet (2026-11): one header row, one row per line.
FLAT_HEAD = ["Box Type", "Crop Name", "VBN Code", "Color", "Length", "Spec", "Bunching", "Packrate", "Price USD",
             "Weight (KG)", "Website link", "Box dimension", "Volumetric weight"]
FLAT_ROWS = [
    [None, "Solidago Carzan Glory", 110402, "Yellow", "70cm", "30gram", 25, 300, "$0.19", 12, None,
     "100 x 33 x 20", 11],
    [None, "Eryngium Supernova", 15693, "Blue", "50cm", "A3", 10, 320, 0.20, 12.3, None, None, None],
    [None, "Agapanthus Gletsjer", 114199, "White", "60cm", None, 25, 300, 0.15, 11,
     "https://www.marginpar.com/flowers/agapanthus-gletsjer", None, None],
    [None, None, None, None, None, None, None, None, None, None, None, None, None],
]


def flat_sheet(head=FLAT_HEAD, rows=FLAT_ROWS, title="Catalogue"):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = title
    ws.append([])
    ws.append([None] + head)  # starts in B2, like a pasted table
    for r in rows:
        ws.append([None] + r)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


class TestFlatSheet(FrappeTestCase):
    def tearDown(self):
        frappe.db.rollback()

    def test_reads_one_line_per_row(self):
        lines = I.parse_offer_sheet(flat_sheet(), ["USD"])["lines"]
        self.assertEqual([l["product"] for l in lines],
                         ["Solidago Carzan Glory", "Eryngium Supernova", "Agapanthus Gletsjer"])
        sol = lines[0]
        self.assertEqual((sol["vbn"], sol["color"], sol["grade"], sol["bunch"], sol["pack_qty"], sol["weight"]),
                         ("110402", "Yellow", "70cm", "25", 300, 12))
        self.assertEqual(sol["prices"], {"USD": {"price": 0.19}})  # "$0.19" text reads as a number
        self.assertEqual(sol["box_type"], "Standard Box")  # blank box type
        self.assertEqual(sol["box_dims"], (100, 33, 20))
        self.assertIsNone(lines[1]["box_dims"])
        self.assertEqual(lines[2]["info_url"], "https://www.marginpar.com/flowers/agapanthus-gletsjer")

    def test_spec_column_by_header(self):
        lines = I.parse_offer_sheet(flat_sheet(), ["USD"], spec_headers={"spec": ["Spec"]})["lines"]
        self.assertEqual([l["specs"] for l in lines], [{"spec": "30gram"}, {"spec": "A3"}, {}])

    def test_currency_from_price_header_and_not_wanted(self):
        with self.assertRaises(frappe.ValidationError):
            I.parse_offer_sheet(flat_sheet(), ["EUR"])  # a USD-only flat sheet has nothing in EUR

    def test_named_box_type_kept(self):
        rows = [["1/8 box"] + FLAT_ROWS[0][1:]]
        lines = I.parse_offer_sheet(flat_sheet(rows=rows), ["USD"])["lines"]
        self.assertEqual(lines[0]["box_type"], "1/8th Box")  # old name → setup name

    def test_box_types_created_once_never_overwritten(self):
        name = "Flat test box"
        rows = [{"box_type": name, "box_dims": (100, 33, 20)}, {"box_type": name, "box_dims": (1, 1, 1)}]
        out = I.ensure_box_types(rows)
        self.assertEqual(out, [{"name": name, "created": 1}])
        box = next(b for b in get_setup()["boxes"] if b["name"] == name)
        self.assertEqual((box["length_cm"], box["width_cm"], box["height_cm"], box["volumetric_weight"]), (100, 33, 20, 11))
        self.assertNotIn("box_dims", rows[0])
        self.assertEqual(I.ensure_box_types([{"box_type": name, "box_dims": (50, 50, 50)}]), [])
        box = next(b for b in get_setup()["boxes"] if b["name"] == name)
        self.assertEqual(box["length_cm"], 100)

    def test_unsized_setup_box_gets_sized(self):
        ensure_setup()
        out = I.ensure_box_types([{"box_type": "Upright Box", "box_dims": (80, 40, 30)}])
        self.assertEqual(out, [{"name": "Upright Box", "created": 0}])
        box = next(b for b in get_setup()["boxes"] if b["name"] == "Upright Box")
        self.assertEqual(box["volumetric_weight"], 16)

    def test_old_layout_still_wins_when_no_flat_header(self):
        lines = I.parse_offer_sheet(sample_sheet(), ["USD"])["lines"]
        self.assertEqual(len(lines), 6)

    def test_vbn_matches_item_code(self):
        group = frappe.db.get_value("Item Group", {"is_group": 0}, "name")
        code = frappe.get_doc({"doctype": "Item", "item_code": "9911402", "item_name": "Some Other Name TEST",
                               "item_group": group, "stock_uom": "Nos",
                               "is_stock_item": 0}).insert(ignore_permissions=True).name
        out = I.match_items([{"product": "Solidago Nowhere TEST", "vbn": "9911402"}])
        self.assertEqual((out[0]["item"], out[0]["match"]), (code, "vbn"))
