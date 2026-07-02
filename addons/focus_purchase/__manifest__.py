{
    "name": "Focus Pharma Purchase",
    "summary": "Purchasing workflows, supplier comparison, and approvals.",
    "version": "18.0.1.0.0",
    "category": "Focus Pharma/Purchase",
    "author": "Focus Pharma",
    "license": "OEEL-1",
    "depends": ["focus_base", "focus_inventory", "focus_notifications", "purchase", "purchase_stock", "account", "stock"],
    "data": [
        "security/ir.model.access.csv",
        "views/focus_purchase_views.xml",
    ],
    "application": False,
    "installable": True,
}
