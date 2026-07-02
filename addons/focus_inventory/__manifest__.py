{
    "name": "Focus Pharma Inventory",
    "summary": "Pharmaceutical inventory controls for branches and warehouses.",
    "version": "18.0.1.0.0",
    "category": "Focus Pharma/Inventory",
    "author": "Focus Pharma",
    "license": "OEEL-1",
    "depends": ["focus_base", "stock", "product", "product_expiry", "account"],
    "data": [
        "security/ir.model.access.csv",
        "views/focus_inventory_views.xml",
    ],
    "application": False,
    "installable": True,
}
