from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase


class TestFocusBranch(TransactionCase):
    """Validate Focus Pharma branch master data rules."""

    def test_branch_closing_date_cannot_precede_opening_date(self) -> None:
        with self.assertRaises(ValidationError):
            self.env["focus.branch"].create(
                {
                    "name": "Test Branch",
                    "code": "TEST-001",
                    "company_id": self.env.company.id,
                    "opening_date": "2026-07-02",
                    "closing_date": "2026-07-01",
                }
            )
