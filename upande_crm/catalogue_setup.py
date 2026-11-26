"""Catalogue setup: the client's own box types, lengths, bunching and pack rates.

See docs/superpowers/specs/2026-11-26-crm-catalogue-setup-design.md. Held on the
Single "CRM Catalogue Setup" and edited in Settings → Catalogue setup. The
catalogue editor's Box / Length / Bunching dropdowns and its Packrate auto-fill
read from here; the sheet import, the buyer page and the migration patch go
through the same helpers so every path names things the same way.
"""

import re

import frappe
from frappe import _
from frappe.utils import cint, flt

SETUP = "CRM Catalogue Setup"
SEED_BOXES = [
    {"box_name": "Standard Box"},  # Marginpar's four box types, no sizes (user's decision 2026-11-26)
    {"box_name": "1/8th Box"},
    {"box_name": "Upright Box"},
    {"box_name": "Cargolite Box"},
]
SEED_LENGTHS = ["35cm", "40cm", "45cm", "50cm", "55cm", "56cm", "60cm", "70cm", "80cm"]
SEED_BUNCHING = [str(i) for i in range(1, 31)]

# Older names (the first offer-sheet import, before Marginpar's flat sheet).
BOX_ALIASES = {"standard": "Standard Box", "1/8 box": "1/8th Box", "1/8": "1/8th Box", "1/8th": "1/8th Box",
               "eighth box": "1/8th Box"}

DIMS = re.compile(r"(\d+(?:[.,]\d+)?)\s*[x×*]\s*(\d+(?:[.,]\d+)?)\s*[x×*]\s*(\d+(?:[.,]\d+)?)", re.I)


def parse_dims(text):
    """(l, w, h) in cm from text like "100 x 33 x 20" or "100x33x20 (cm)", else None."""
    m = DIMS.search(str(text or ""))
    return tuple(flt(g.replace(",", ".")) for g in m.groups()) if m else None


def volumetric(l, w, h, divisor=6000):
    return round(flt(l) * flt(w) * flt(h) / (cint(divisor) or 6000), 2) if l and w and h else 0


def _key(v):
    return re.sub(r"\s+", " ", str(v or "").strip()).lower()


def ensure_setup():
    """Fill any empty table with the seeds. A table with rows is the client's
    and is never touched."""
    doc = frappe.get_single(SETUP)
    changed = False
    for table, rows in (("box_types", SEED_BOXES), ("lengths", [{"length": v} for v in SEED_LENGTHS]),
                        ("bunching", [{"bunch": v} for v in SEED_BUNCHING])):
        if not doc.get(table):
            for r in rows:
                doc.append(table, dict(r))
            changed = True
    if changed:
        doc.flags.ignore_permissions = True
        doc.save()


def get_setup():
    doc = frappe.get_single(SETUP)
    return {
        "boxes": [{"name": b.box_name, "length_cm": flt(b.length_cm), "width_cm": flt(b.width_cm),
                   "height_cm": flt(b.height_cm), "volumetric_weight": flt(b.volumetric_weight)}
                  for b in doc.box_types],
        "lengths": [r.length for r in doc.lengths],
        "bunching": [r.bunch for r in doc.bunching],
        "pack_rates": [{"item": p.item, "item_name": p.item_name, "length": p.length, "box_type": p.box_type,
                        "pack_qty": flt(p.pack_qty)} for p in doc.pack_rates],
    }


def _match(value, options):
    k = _key(value)
    return next((o for o in options if _key(o) == k), None)


def _lists():
    """Box names and lengths, read once per request (a save normalises every
    line). Cleared whenever the setup is saved."""
    cached = getattr(frappe.local, "catalogue_setup_lists", None)
    if cached is None:
        doc = frappe.get_single(SETUP)
        cached = frappe.local.catalogue_setup_lists = {
            "boxes": [b.box_name for b in doc.box_types], "lengths": [r.length for r in doc.lengths]}
        frappe.db.after_rollback.add(clear_cache)  # what this read saw may be undone
    return cached


def clear_cache():
    frappe.local.catalogue_setup_lists = None


def normalise_box(v):
    v = str(v or "").strip()
    if not v:
        return ""
    return _match(v, _lists()["boxes"]) or BOX_ALIASES.get(_key(v)) or v


def canon_length(v):
    """"60 cm" / "60CM" → "60cm". A bare number is left alone. No DB."""
    v = str(v or "").strip()
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*cm", v, re.I)
    return f"{m.group(1).replace(',', '.')}cm" if m else v


def normalise_length(v):
    """A length written the setup way. A bare number ("60") becomes "60cm" only
    when "60cm" is in the lengths list — an avocado count of 12 stays 12."""
    v = canon_length(v)
    if not v:
        return ""
    lengths = _lists()["lengths"]
    if re.fullmatch(r"\d+(?:[.,]\d+)?", v):
        return _match(f"{v.replace(',', '.')}cm", lengths) or v
    return _match(v, lengths) or v


def normalise_bunch(v):
    v = str(v or "").strip()
    m = re.fullmatch(r"[x×]\s*(\d+)", v, re.I)
    return m.group(1) if m else v


def line_key(item, grade, box_type):
    """(item, length, box) for matching a line across spellings — "60 cm" and
    "60cm", "Standard" and "Standard Box" are the same line. No DB."""
    box = _key(box_type)
    return (item, _key(normalise_length(grade)), _key(BOX_ALIASES.get(box, box)))


def pack_rate(item, length, box_type):
    for p in frappe.get_single(SETUP).pack_rates:
        if p.item == item and p.length == length and p.box_type == box_type:
            return flt(p.pack_qty)
    return None


def validate_setup(doc):
    """Controller validate for CRM Catalogue Setup."""
    clear_cache()
    canon = {"box_name": lambda v: str(v or "").strip(), "length": canon_length, "bunch": normalise_bunch}
    for p in doc.pack_rates:
        p.length = canon_length(p.length)
    for table, field, label in (("box_types", "box_name", _("Box type")), ("lengths", "length", _("Length")),
                                ("bunching", "bunch", _("Bunching"))):
        seen = set()
        for r in doc.get(table):
            r.set(field, canon[field](r.get(field)))
            if _key(r.get(field)) in seen:
                frappe.throw(_("{0} \"{1}\" is listed twice").format(label, r.get(field)))
            seen.add(_key(r.get(field)))
    for b in doc.box_types:
        b.volumetric_weight = volumetric(b.length_cm, b.width_cm, b.height_cm)
    boxes, lengths = {b.box_name for b in doc.box_types}, {r.length for r in doc.lengths}
    seen = set()
    for p in doc.pack_rates:
        crop = p.item_name or p.item
        if p.length not in lengths:
            frappe.throw(_("Pack rate for {0}: length \"{1}\" is not in the lengths list").format(crop, p.length))
        if p.box_type not in boxes:
            frappe.throw(_("Pack rate for {0}: box type \"{1}\" is not in the box types list").format(crop, p.box_type))
        k = (p.item, p.length, p.box_type)
        if k in seen:
            frappe.throw(_("Pack rate for {0} · {1} · {2} is listed twice").format(crop, p.length, p.box_type))
        seen.add(k)
