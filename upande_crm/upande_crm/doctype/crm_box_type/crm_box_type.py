"""A box a catalogue line ships in. Defined once, so every line naming it
shares the same dimensions and volumetric weight (L × W × H ÷ divisor)."""

import re

from frappe.model.document import Document
from frappe.utils import cint, flt

DIMS = re.compile(r"(\d+(?:[.,]\d+)?)\s*[x×*]\s*(\d+(?:[.,]\d+)?)\s*[x×*]\s*(\d+(?:[.,]\d+)?)", re.I)


def parse_dims(text):
    """(l, w, h) in cm from text like "100 x 33 x 20" or "100x33x20 (cm)", else None."""
    m = DIMS.search(str(text or ""))
    return tuple(flt(g.replace(",", ".")) for g in m.groups()) if m else None


def volumetric(l, w, h, divisor=6000):
    return round(flt(l) * flt(w) * flt(h) / (cint(divisor) or 6000), 2) if l and w and h else 0


class CRMBoxType(Document):
    def validate(self):
        self.divisor = cint(self.divisor) or 6000
        self.volumetric_weight = volumetric(self.length_cm, self.width_cm, self.height_cm, self.divisor)
