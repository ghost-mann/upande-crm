"""Catalogue setup: the client's own box types, lengths, bunching and pack rates
(docs/superpowers/specs/2026-11-26-crm-catalogue-setup-design.md)."""

import json

import frappe
from frappe.tests.utils import FrappeTestCase

from upande_crm.catalogue_setup import (
    SEED_LENGTHS, ensure_setup, line_key, get_setup, normalise_box, normalise_bunch, normalise_length, pack_rate,
)

SETUP = "CRM Catalogue Setup"


def _item():
    return frappe.db.get_value("Item", {"disabled": 0}, "name")


def _clear():
    doc = frappe.get_single(SETUP)
    for t in ("box_types", "lengths", "bunching", "pack_rates"):
        doc.set(t, [])
    doc.save(ignore_permissions=True)


class TestCatalogueSetup(FrappeTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        _clear()  # each test starts from the seeds; rolled back after
        ensure_setup()

    def tearDown(self):
        frappe.db.rollback()

    def test_seeds_on_empty(self):
        _clear()
        ensure_setup()
        s = get_setup()
        self.assertEqual(s["lengths"], SEED_LENGTHS)
        self.assertEqual(SEED_LENGTHS, ["35cm", "40cm", "45cm", "50cm", "55cm", "56cm", "60cm", "70cm", "80cm"])
        self.assertEqual(s["bunching"], [str(i) for i in range(1, 31)])
        self.assertEqual([b["name"] for b in s["boxes"]], ["Standard Box", "1/8th Box", "Upright Box", "Cargolite Box"])
        std = s["boxes"][0]
        self.assertEqual((std["length_cm"], std["width_cm"], std["height_cm"]), (100, 33, 20))
        self.assertEqual(std["volumetric_weight"], 11.0)

    def test_ensure_setup_keeps_edits(self):
        _clear()
        doc = frappe.get_single(SETUP)
        doc.append("lengths", {"length": "60cm"})
        doc.save(ignore_permissions=True)
        ensure_setup()
        self.assertEqual(get_setup()["lengths"], ["60cm"])

    def test_normalise(self):
        ensure_setup()
        self.assertEqual(normalise_box("Standard"), "Standard Box")
        self.assertEqual(normalise_box("1/8 box"), "1/8th Box")
        self.assertEqual(normalise_box(" standard box "), "Standard Box")
        self.assertEqual(normalise_length("60"), "60cm")
        self.assertEqual(normalise_length("60 cm"), "60cm")
        self.assertEqual(normalise_length("57 cm"), "57cm")
        self.assertEqual(normalise_bunch("x25"), "25")
        self.assertEqual(normalise_bunch("25"), "25")
        self.assertEqual(normalise_length(""), "")

    def test_bare_number_only_becomes_cm_when_listed(self):
        self.assertEqual(normalise_length("60"), "60cm")  # 60cm is a seed
        self.assertEqual(normalise_length("12"), "12")  # avocado count, not a length
        self.assertEqual(normalise_length("AA"), "AA")

    def test_setup_values_saved_canonical(self):
        doc = frappe.get_single(SETUP)
        doc.append("lengths", {"length": "65 cm"})
        doc.set("bunching", [{"bunch": "x10"}])
        doc.save(ignore_permissions=True)
        s = get_setup()
        self.assertIn("65cm", s["lengths"])
        self.assertEqual(s["bunching"], ["10"])

    def test_setup_spelling_duplicate_rejected(self):
        doc = frappe.get_single(SETUP)
        doc.append("lengths", {"length": "60 cm"})  # 60cm is already a seed
        with self.assertRaises(frappe.ValidationError):
            doc.save(ignore_permissions=True)

    def test_line_key_matches_old_spellings(self):
        self.assertEqual(line_key("I1", "60 cm", "Standard"), line_key("I1", "60cm", "Standard Box"))
        self.assertEqual(line_key("I1", "60", "1/8 box"), line_key("I1", "60cm", "1/8th Box"))
        self.assertNotEqual(line_key("I1", "60cm", "Standard Box"), line_key("I1", "70cm", "Standard Box"))

    def test_pack_rate_lookup(self):
        ensure_setup()
        doc = frappe.get_single(SETUP)
        doc.append("pack_rates", {"item": _item(), "length": "60cm", "box_type": "Standard Box", "pack_qty": 700})
        doc.save(ignore_permissions=True)
        self.assertEqual(pack_rate(_item(), "60cm", "Standard Box"), 700)
        self.assertIsNone(pack_rate(_item(), "60cm", "1/8th Box"))

    def test_duplicate_pack_rate_rejected(self):
        ensure_setup()
        doc = frappe.get_single(SETUP)
        for _ in range(2):
            doc.append("pack_rates", {"item": _item(), "length": "60cm", "box_type": "Standard Box", "pack_qty": 700})
        with self.assertRaises(frappe.ValidationError):
            doc.save(ignore_permissions=True)

    def test_pack_rate_unknown_length_rejected(self):
        ensure_setup()
        doc = frappe.get_single(SETUP)
        doc.append("pack_rates", {"item": _item(), "length": "99cm", "box_type": "Standard Box", "pack_qty": 700})
        with self.assertRaises(frappe.ValidationError) as e:
            doc.save(ignore_permissions=True)
        self.assertIn("99cm", str(e.exception))

    def test_removing_used_length_rejected(self):
        ensure_setup()
        doc = frappe.get_single(SETUP)
        doc.append("pack_rates", {"item": _item(), "length": "60cm", "box_type": "Standard Box", "pack_qty": 700})
        doc.save(ignore_permissions=True)
        doc.set("lengths", [r for r in doc.lengths if r.length != "60cm"])
        with self.assertRaises(frappe.ValidationError):
            doc.save(ignore_permissions=True)

    def test_duplicate_length_rejected(self):
        ensure_setup()
        doc = frappe.get_single(SETUP)
        doc.append("lengths", {"length": "60cm"})
        with self.assertRaises(frappe.ValidationError):
            doc.save(ignore_permissions=True)


class TestSetupPatch(FrappeTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        from upande_crm.tests.test_catalogue_model import make_catalogue

        _clear()
        ensure_setup()
        self.doc = make_catalogue(lines=[
            {"item": _item(), "grade": "60 cm", "box_type": "Standard", "bunch": "x25", "pack_qty": 700,
             "prices": {"USD": {"price": 0.19, "tier": 0.17}}},
            {"item": _item(), "grade": "57 cm", "box_type": "1/8 box", "bunch": "x10", "pack_qty": 125,
             "prices": {"USD": {"price": 0.22}}},
        ])
        self.doc.append("mixes", {"title": "Mix", "items": json.dumps(
            [{"line": self.doc.lines[0].name, "boxes": 1, "item": _item(), "grade": "60 cm", "box_type": "Standard"}])})
        self.doc.save(ignore_permissions=True)

    def tearDown(self):
        frappe.db.rollback()

    def _run(self):
        from upande_crm.patches.catalogue_setup import execute

        execute()

    def _lines(self):
        return frappe.get_all("CRM Catalogue Line", filters={"parent": self.doc.name},
                              fields=["grade", "box_type", "bunch", "prices"], order_by="idx")

    def test_patch_migrates_lines(self):
        before = [l.prices for l in self._lines()]
        self._run()
        lines = self._lines()
        self.assertEqual((lines[0].grade, lines[0].box_type, lines[0].bunch), ("60cm", "Standard Box", "25"))
        self.assertEqual((lines[1].grade, lines[1].box_type, lines[1].bunch), ("57cm", "1/8th Box", "10"))
        self.assertEqual([l.prices for l in lines], before)
        mix = json.loads(frappe.db.get_value("CRM Catalogue Mix", {"parent": self.doc.name}, "items"))
        self.assertEqual((mix[0]["grade"], mix[0]["box_type"]), ("60cm", "Standard Box"))

    def test_patch_adds_unknown_values(self):
        self._run()
        self.assertIn("57cm", get_setup()["lengths"])
        self.assertEqual(get_setup()["lengths"].count("60cm"), 1)

    def test_patch_seeds_pack_rates(self):
        self._run()
        self.assertEqual(pack_rate(_item(), "60cm", "Standard Box"), 700)
        self.assertEqual(pack_rate(_item(), "57cm", "1/8th Box"), 125)

    def test_patch_keeps_existing_pack_rate(self):
        doc = frappe.get_single(SETUP)
        doc.append("pack_rates", {"item": _item(), "length": "60cm", "box_type": "Standard Box", "pack_qty": 650})
        doc.save(ignore_permissions=True)
        self._run()
        self.assertEqual(pack_rate(_item(), "60cm", "Standard Box"), 650)

    def test_patch_idempotent(self):
        self._run()
        first = (get_setup(), self._lines())
        self._run()
        self.assertEqual((get_setup(), self._lines()), first)
