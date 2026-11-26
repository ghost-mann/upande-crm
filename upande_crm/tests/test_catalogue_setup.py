"""Catalogue setup: the client's own box types, lengths, bunching and pack rates
(docs/superpowers/specs/2026-11-26-crm-catalogue-setup-design.md)."""

import frappe
from frappe.tests.utils import FrappeTestCase

from upande_crm.catalogue_setup import (
    SEED_LENGTHS, ensure_setup, get_setup, normalise_box, normalise_bunch, normalise_length, pack_rate,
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
