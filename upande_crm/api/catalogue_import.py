"""Read a seasonal offer sheet (.xlsx) into catalogue lines.

Shaped on Marginpar's FOB offer sheet, but found by labels rather than fixed
cells, so a re-arranged sheet still reads:

* one tab per currency (`USD`, `Euro`/`EUR`); tabs that are not a currency the
  catalogue uses are ignored;
* a group-header row holding `Product`, `VBN`, `Grade`, `Color`, then block
  headers — `Standard Box`, `1/8th box`, a second `Standard Box` for event
  prices, `Photos (Website)`;
* a sub-header row under it (`Packrate`, `Bunch`, `Price`, `Price >4 boxes`,
  `Weight`).

The first Standard block and the first 1/8 block after it are read; anything
after them (event and Christmas prices) is ignored, as the spec decides. Each
block becomes its own line, so a row priced for both box types gives two.
Rows from every currency tab join on (product, grade, box type).

A flat sheet is read too (Marginpar's proposed layout, 2026-11): one header
row holding `Box Type`, `Crop Name`, `VBN Code`, `Color`, `Length`, `Spec`,
`Bunching`, `Packrate`, `Price USD`, `Weight (KG)`, `Website link`,
`Box dimension`, `Volumetric weight` — one line per row, on any tab, with the
currency taken from each `Price <currency>` header. It is told apart by
`Packrate` sitting on the header row itself. A blank box type is Standard;
`Box dimension` defines that box type (volumetric weight is calculated, the
sheet's own figure is not read).

Matching to Items never creates one: unmatched rows go back to the user to map
by hand or skip.
"""

import json
import re

import frappe
from frappe import _
from frappe.utils import flt

from upande_crm.catalogue_setup import SETUP, normalise_box, normalise_bunch, normalise_length, parse_dims
from upande_crm.upande_crm.doctype.crm_catalogue.crm_catalogue import round_price

from upande_crm.api.crm import _guard
from upande_crm.modules import requires_module

TAB_CURRENCY = {"USD": "USD", "EUR": "EUR", "EURO": "EUR", "GBP": "GBP", "KES": "KES"}
STANDARD, EIGHTH = "Standard Box", "1/8th Box"  # Catalogue setup names


def _text(v):
    return re.sub(r"\s+", " ", str(v)).strip() if v not in (None, "") else ""


def _key(v):
    return _text(v).lower()


def _tab_currency(title, wanted):
    cur = TAB_CURRENCY.get(_text(title).upper()) or _text(title).upper()
    return cur if cur in wanted else None


def _header_row(ws):
    for row in ws.iter_rows(min_row=1, max_row=min(ws.max_row, 60)):
        labels = {_key(c.value): c.column for c in row if c.value is not None}
        if {"product", "grade"} <= set(labels):
            return row[0].row, labels
    return None, None


FLAT_FIELDS = (
    # (field, test on the lower-cased header) — first match wins per field
    ("product", lambda k: k in ("crop name", "product", "variety", "item", "item name")),
    ("vbn", lambda k: k.startswith("vbn")),
    ("grade", lambda k: k in ("length", "grade", "stem length")),
    ("color", lambda k: k in ("color", "colour")),
    ("bunch", lambda k: k.startswith("bunch")),
    ("pack_qty", lambda k: k.startswith("packrate") or k.startswith("pack rate")),
    ("weight", lambda k: k.startswith("weight")),
    ("box_type", lambda k: k in ("box type", "box")),
    ("box_dims", lambda k: k.startswith("box dim") or k.startswith("box size")),
    ("info_url", lambda k: k.startswith("website") or k.startswith("photo") or k in ("link", "url")),
)


def _flat_header(ws):
    """(row, {field: column}, {currency: {"price": col, "tier": col}}) for a flat
    sheet's header row, else None. Flat = a product column and `Packrate` on
    the same row."""
    for row in ws.iter_rows(min_row=1, max_row=min(ws.max_row, 60)):
        heads = [(c.column, _key(c.value)) for c in row if c.value is not None]
        cols = {}
        for field, test in FLAT_FIELDS:
            hit = next((col for col, k in heads if test(k) and col not in cols.values()), None)
            if hit:
                cols[field] = hit
        if "product" in cols and "pack_qty" in cols:
            return row[0].row, cols, heads
    return None


def _price_cols(heads, wanted, tab_currency):
    """{currency: {"price": col, "tier": col}} from `Price USD`, `Price EUR >4 boxes`, or a
    bare `Price` (the tab's currency, or the only currency wanted)."""
    out = {}
    for col, k in heads:
        if not k.startswith("price"):
            continue
        named = [TAB_CURRENCY.get(w.upper()) or w.upper() for w in re.findall(r"[a-z]+", k[5:])
                 if w.upper() in TAB_CURRENCY or len(w) == 3 and w.upper() not in ("BOX", "PER")]
        if named:  # "Price USD" is USD only, never read as another currency
            cur = next((c for c in named if c in wanted), None)
        else:
            cur = tab_currency or (wanted[0] if len(wanted) == 1 else None)
        if not cur:
            continue
        out.setdefault(cur, {}).setdefault("tier" if ">" in k else "price", col)
    return out


def _num(v):
    """A positive number from a cell: 0.19, "$0.19", "1,200", "12 kg"; else None."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v if v > 0 else None
    m = re.search(r"\d+(?:\.\d+)?", str(v or "").replace(",", ""))
    n = flt(m.group(0)) if m else 0
    return n if n > 0 else None


def _cell_text(v):
    """Text of a cell; whole-number floats lose their `.0` (25.0 -> "25")."""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return _text(v)


def _parse_flat(ws, hrow, cols, heads, wanted, tab_currency, spec_headers):
    prices = _price_cols(heads, wanted, tab_currency)
    labels = {k: col for col, k in heads}
    spec_cols = {key: next((labels[_key(h)] for h in hs if _key(h) in labels), None)
                 for key, hs in (spec_headers or {}).items()}
    rows = []
    for r in range(hrow + 1, ws.max_row + 1):
        get = lambda col: ws.cell(row=r, column=col).value if col else None  # noqa: E731
        product = _text(get(cols["product"]))
        if not product:
            continue
        line_prices = {}
        for cur, pc in prices.items():
            price = _num(get(pc.get("price")))
            if not price:
                continue
            entry = {"price": round_price(price)}
            tier = _num(get(pc.get("tier")))
            if tier:
                entry["tier"] = round_price(tier)
            line_prices[cur] = entry
        if not line_prices:
            continue
        pack, weight = _num(get(cols.get("pack_qty"))), _num(get(cols.get("weight")))
        url_cell = ws.cell(row=r, column=cols["info_url"]) if cols.get("info_url") else None
        rows.append({
            "product": product, "grade": _cell_text(get(cols.get("grade"))), "color": _cell_text(get(cols.get("color"))),
            "vbn": _cell_text(get(cols.get("vbn"))) or None, "info_url": _url(url_cell),
            "box_type": _cell_text(get(cols.get("box_type"))) or STANDARD,
            "box_dims": parse_dims(get(cols.get("box_dims"))),
            **({"specs": {k: _cell_text(get(c)) for k, c in spec_cols.items() if c and _cell_text(get(c))}}
               if spec_headers is not None else {}),
            "pack_qty": flt(pack) if pack else None, "bunch": _cell_text(get(cols.get("bunch"))) or None,
            "weight": flt(weight) if weight else None, "prices": line_prices,
        })
    return rows


def _blocks(ws, hrow, labels):
    """[(box_type, {field: column})] for the first Standard and 1/8 blocks."""
    heads = sorted((c.column, _key(c.value)) for c in ws[hrow] if c.value is not None)
    color_col = labels.get("color", labels["grade"])
    groups = [(col, txt) for col, txt in heads if col > color_col]
    out, seen = [], set()
    for i, (col, txt) in enumerate(groups):
        end = groups[i + 1][0] if i + 1 < len(groups) else ws.max_column + 1
        kind = STANDARD if "standard" in txt else EIGHTH if ("1/8" in txt or "eighth" in txt) else None
        if not kind:
            continue
        if kind in seen or (kind == STANDARD and EIGHTH in seen):
            break  # a second Standard block is the events price list
        seen.add(kind)
        cols = {}
        for c in range(col, end):
            sub = _key(ws.cell(row=hrow + 1, column=c).value)
            if sub.startswith("packrate"):
                cols.setdefault("pack_qty", c)
            elif sub.startswith("bunch"):
                cols.setdefault("bunch", c)
            elif sub.startswith("weight"):
                cols.setdefault("weight", c)
            elif sub.startswith("price") and ">" in sub:
                cols.setdefault("tier", c)
            elif sub == "price":
                cols.setdefault("price", c)
        out.append((kind, cols))
    return out


def _terms(ws, hrow):
    lines = []
    for row in ws.iter_rows(min_row=1, max_row=hrow - 1):
        for c in row:
            t = _text(c.value)
            if t and not t.lower().startswith("version date") and isinstance(c.value, str) and len(t) > 12:
                lines.append(t)
    return "".join(f"<p>{frappe.utils.escape_html(t)}</p>" for t in dict.fromkeys(lines))


def _url(cell):
    if cell is None:
        return None
    if cell.hyperlink and cell.hyperlink.target:
        return cell.hyperlink.target
    t = _text(cell.value)
    return t if t.startswith("http") else None


def parse_offer_sheet(content, currencies, spec_headers=None):
    """{"lines": [...], "terms": html} from the workbook bytes, with box type,
    length and bunching written the Catalogue setup way ("Standard" → "Standard
    Box", "60 cm" → "60cm", "x25" → "25"). Reads only the setup's box names.
    """
    out = _parse_offer_sheet(content, currencies, spec_headers)
    for l in out["lines"]:
        l["box_type"] = normalise_box(l.get("box_type")) or STANDARD
        l["grade"] = normalise_length(l.get("grade"))
        l["bunch"] = normalise_bunch(l.get("bunch")) or None
    return out


def _parse_offer_sheet(content, currencies, spec_headers=None):
    """The sheet as written. Pure: no DB.

    `spec_headers` ({spec key: [sheet header, ...]}) reads a template's spec
    columns too, from the group-header row; each line then carries `specs`.
    """
    import openpyxl
    from io import BytesIO

    wanted = [c.upper() for c in currencies]
    wb = openpyxl.load_workbook(BytesIO(content), data_only=True)
    lines, order, terms = {}, [], ""
    flat_rows = []
    for ws in wb.worksheets:
        found = _flat_header(ws)
        if found:
            hrow, cols, heads = found
            terms = terms or _terms(ws, hrow)
            flat_rows += _parse_flat(ws, hrow, cols, heads, wanted, _tab_currency(ws.title, wanted), spec_headers)
    if flat_rows:
        merged, keys = {}, []
        for row in flat_rows:  # a product repeated on a second tab adds its prices
            k = (row["product"], row["grade"], row["box_type"])
            if k in merged:
                merged[k]["prices"].update(row["prices"])
            else:
                merged[k] = row
                keys.append(k)
        return {"lines": [merged[k] for k in keys], "terms": terms}
    tabs = [(ws, _tab_currency(ws.title, wanted)) for ws in wb.worksheets]
    tabs = [(ws, cur) for ws, cur in tabs if cur]
    if not tabs:
        frappe.throw(_("No tab in this workbook is named after {0}, and no tab has a Crop Name / Packrate "
                       "header row.").format(", ".join(wanted)))
    for ws, cur in tabs:
        hrow, labels = _header_row(ws)
        if not hrow:
            continue
        terms = terms or _terms(ws, hrow)
        blocks = _blocks(ws, hrow, labels)
        photo_col = next((c for k, c in labels.items() if k.startswith("photo")), None)
        spec_cols = {key: next((labels[_key(h)] for h in heads if _key(h) in labels), None)
                     for key, heads in (spec_headers or {}).items()}
        for r in range(hrow + 2, ws.max_row + 1):
            product = _text(ws.cell(row=r, column=labels["product"]).value)
            if not product:
                continue
            get = lambda col: ws.cell(row=r, column=col).value if col else None  # noqa: E731
            vbn = get(labels.get("vbn"))
            base = {"product": product, "grade": _text(get(labels["grade"])), "color": _text(get(labels.get("color"))),
                    "vbn": _text(int(vbn) if isinstance(vbn, float) and vbn.is_integer() else vbn) or None,
                    "info_url": _url(ws.cell(row=r, column=photo_col)) if photo_col else None}
            std_bunch = None
            for kind, cols in blocks:
                price = get(cols.get("price"))
                if kind == STANDARD:
                    std_bunch = _text(get(cols.get("bunch"))) or None
                if not isinstance(price, (int, float)) or price <= 0:
                    continue
                key = (product, base["grade"], kind)
                line = lines.get(key)
                if not line:
                    pack = get(cols.get("pack_qty"))
                    weight = get(cols.get("weight"))
                    line = {**base, "box_type": kind,
                            **({"specs": {k: _text(get(c)) for k, c in spec_cols.items() if c and _text(get(c))}}
                               if spec_headers is not None else {}),
                            "pack_qty": flt(pack) if isinstance(pack, (int, float)) else None,
                            "bunch": _text(get(cols.get("bunch"))) or std_bunch,
                            "weight": flt(weight) if isinstance(weight, (int, float)) else None,
                            "prices": {}}
                    lines[key] = line
                    order.append(key)
                entry = {"price": round_price(price)}
                tier = get(cols.get("tier"))
                if isinstance(tier, (int, float)) and tier > 0:
                    entry["tier"] = round_price(tier)
                line["prices"][cur] = entry
    return {"lines": [lines[k] for k in order], "terms": terms}


def _norm(name):
    return re.sub(r"\s+", " ", re.sub(r"[\"'‘’“”()]", " ", (name or "").lower())).strip()


def match_items(rows):
    """Add `item` and `match` ("vbn" | "name" | "normalised" | None) to each row."""
    meta = frappe.get_meta("Item")
    vbn_field = next((f for f in ("vbn", "vbn_code", "custom_vbn", "custom_vbn_code") if meta.has_field(f)), None)
    fields = ["name", "item_name"] + ([vbn_field] if vbn_field else [])
    items = frappe.get_all("Item", filters={"disabled": 0}, fields=fields, limit=0)
    by_vbn = {_text(i.get(vbn_field)): i.name for i in items if vbn_field and i.get(vbn_field)}
    by_name, by_norm = {}, {}
    for i in items:
        for n in {i.name, i.item_name}:
            if n:
                by_name.setdefault(_key(n), i.name)
                by_norm.setdefault(_norm(n), i.name)
    codes = {i.name for i in items}
    for row in rows:
        vbn = _text(row.get("vbn"))
        if vbn and vbn in by_vbn:
            row["item"], row["match"] = by_vbn[vbn], "vbn"
        elif vbn and vbn in codes:  # Marginpar's item codes are the VBN codes
            row["item"], row["match"] = vbn, "vbn"
        elif _key(row["product"]) in by_name:
            row["item"], row["match"] = by_name[_key(row["product"])], "name"
        elif _norm(row["product"]) in by_norm:
            row["item"], row["match"] = by_norm[_norm(row["product"])], "normalised"
        else:
            row["item"], row["match"] = None, None
    return rows


@frappe.whitelist(methods=["POST"])
@requires_module("cat")
def crm_catalogue_import(file_url, currencies, catalogue=None, template=None):
    """Preview an uploaded offer sheet as catalogue lines. No catalogue is
    changed; box types the sheet sizes are added to Catalogue setup (see ensure_box_types).

    With a template (or a catalogue, whose template is used) the template's
    spec columns are read from the sheet headers named in `import_headers`:
    Column specs stay on the lines, Badge/Subtitle specs come back per item in
    `products`.
    """
    _guard()
    if isinstance(currencies, str):
        currencies = json.loads(currencies) if currencies.startswith("[") else currencies.split(",")
    currencies = [c.strip().upper() for c in currencies if c.strip()]
    f = frappe.get_doc("File", {"file_url": file_url})
    f.check_permission("read")
    template = template or (frappe.db.get_value("CRM Catalogue", catalogue, "template") if catalogue else None)
    specs = frappe.get_doc("CRM Catalogue Template", template).spec_columns if template else []
    headers = {s.key: [h.strip() for h in (s.import_headers or s.label).split(",") if h.strip()] for s in specs}
    out = parse_offer_sheet(f.get_content(), currencies, spec_headers=headers if template else None)
    rows = match_items(out["lines"])
    box_types = ensure_box_types(rows)
    products = {}
    if template:
        product_keys = {s.key for s in specs if s.display != "Column"}
        for r in rows:
            found = r.get("specs") or {}
            r["specs"] = {k: v for k, v in found.items() if k not in product_keys}
            if r["item"]:
                products.setdefault(r["item"], {}).update({k: v for k, v in found.items() if k in product_keys})
    return {"lines": [r for r in rows if r["item"]], "unmatched": [r for r in rows if not r["item"]],
            "terms": out["terms"], "box_types": box_types,
            "products": [{"item": k, "specs": v} for k, v in products.items() if v]}


def ensure_box_types(rows):
    """Add each box type the sheet sizes to Catalogue setup, or size a setup box
    that has no dimensions yet; an already-sized box is never changed by an
    import. Returns the box types the sheet sized: [{name, created}]."""
    out, seen = [], set()
    setup = frappe.get_single(SETUP)
    boxes = {b.box_name: b for b in setup.box_types}
    for r in rows:
        dims, name = r.pop("box_dims", None), r.get("box_type")
        if not dims or not name or name in seen:
            continue
        seen.add(name)
        box = boxes.get(name)
        if box and box.length_cm and box.width_cm and box.height_cm:
            continue
        if not box:
            box = boxes[name] = setup.append("box_types", {"box_name": name})
        box.length_cm, box.width_cm, box.height_cm = dims
        out.append({"name": name, "created": 0 if box.name else 1})
    if out:
        setup.flags.ignore_permissions = True
        setup.save()
    for r in rows:
        r.pop("box_dims", None)
    return out
