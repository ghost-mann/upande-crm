"""Move saved catalogues onto Catalogue setup values (2026-11-26).

Box type, length and bunching on every catalogue line (and the copies kept on
mixes and buyer interests) are rewritten the setup way — "Standard" → "Standard
Box", "1/8 box" → "1/8th Box", "60 cm" → "60cm", "x25" → "25". A value still not
in a setup list is appended to it, so no old catalogue fails the strict check on
its next save. Pack rates are seeded from the lines (most recently changed
catalogue wins); a pack rate already in the setup is never replaced. Prices and
`modified` are untouched. Safe to run again.
"""

import json

import frappe

from upande_crm.catalogue_setup import SETUP, ensure_setup, normalise_box, normalise_bunch, normalise_length

LINE = "CRM Catalogue Line"


def _norm(row):
    return {"grade": normalise_length(row.get("grade")), "box_type": normalise_box(row.get("box_type")),
            **({"bunch": normalise_bunch(row.get("bunch"))} if "bunch" in row else {})}


def execute():
    if frappe.db.exists("DocType", "CRM Box Type"):  # replaced by the setup's box table, never deployed
        frappe.delete_doc("DocType", "CRM Box Type", ignore_missing=True, force=True)
    ensure_setup()

    lines = frappe.get_all(LINE, filters={"parenttype": "CRM Catalogue"},
                           fields=["name", "parent", "item", "grade", "box_type", "bunch", "pack_qty", "modified"])
    for l in lines:
        new = _norm(l)
        changed = {k: v for k, v in new.items() if (l.get(k) or "") != v}
        if changed:
            frappe.db.set_value(LINE, l.name, changed, update_modified=False)
            l.update(changed)

    for row in frappe.get_all("CRM Catalogue Interest Item", fields=["name", "grade", "box_type"]):
        changed = {k: v for k, v in _norm(row).items() if (row.get(k) or "") != v}
        if changed:
            frappe.db.set_value("CRM Catalogue Interest Item", row.name, changed, update_modified=False)

    for mix in frappe.get_all("CRM Catalogue Mix", fields=["name", "items"]):
        try:
            items = json.loads(mix["items"] or "[]")
        except ValueError:
            continue
        fixed = [{**i, **_norm(i)} if isinstance(i, dict) else i for i in items]
        if fixed != items:
            frappe.db.set_value("CRM Catalogue Mix", mix.name, "items", json.dumps(fixed), update_modified=False)

    setup = frappe.get_single(SETUP)
    lists = {"box_types": ("box_name", {b.box_name for b in setup.box_types}),
             "lengths": ("length", {r.length for r in setup.lengths}),
             "bunching": ("bunch", {r.bunch for r in setup.bunching})}
    for l in lines:
        for table, value in (("box_types", l.box_type), ("lengths", l.grade), ("bunching", l.bunch)):
            field, have = lists[table]
            if value and value not in have:
                setup.append(table, {field: value})
                have.add(value)

    catalogue_modified = dict(frappe.get_all("CRM Catalogue", fields=["name", "modified"], as_list=True))
    have = {(p.item, p.length, p.box_type) for p in setup.pack_rates}
    for l in sorted(lines, key=lambda l: catalogue_modified.get(l.parent) or l.modified, reverse=True):
        k = (l.item, l.grade, l.box_type)
        if l.item and l.grade and l.box_type and l.pack_qty and k not in have:
            setup.append("pack_rates", {"item": l.item, "length": l.grade, "box_type": l.box_type,
                                        "pack_qty": l.pack_qty})
            have.add(k)
    setup.flags.ignore_permissions = True
    setup.save()
