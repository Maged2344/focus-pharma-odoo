{
    "name": "Focus Pharma Distribution",
    "summary": "Distribution routing, delivery operations, and scorecards.",
    "version": "18.0.1.0.0",
    "category": "Focus Pharma/Distribution",
    "author": "Focus Pharma",
    "license": "OEEL-1",
    "depends": ["focus_base", "focus_crm", "focus_notifications", "stock", "fleet", "sale_management", "account"],
    "data": [
        "security/ir.model.access.csv",
        "views/focus_distribution_views.xml",
    ],
    "application": False,
    "installable": True,
}
