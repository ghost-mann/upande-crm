"""The client's catalogue vocabulary — see upande_crm/catalogue_setup.py."""

from frappe.model.document import Document


class CRMCatalogueSetup(Document):
    def validate(self):
        from upande_crm.catalogue_setup import validate_setup

        validate_setup(self)
