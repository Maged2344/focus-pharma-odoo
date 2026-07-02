{
    "name": "Focus Pharma API",
    "summary": "REST APIs for POS, inventory, insurance, customers, products, orders, reports, and authentication.",
    "version": "18.0.1.0.0",
    "category": "Focus Pharma/API",
    "author": "Focus Pharma",
    "license": "OEEL-1",
    "depends": ["focus_base", "focus_inventory", "focus_insurance", "focus_crm", "focus_reports", "sale_management"],
    "data": [
        "security/ir.model.access.csv",
        "views/focus_api_views.xml",
    ],
    "application": False,
    "installable": True,
}
