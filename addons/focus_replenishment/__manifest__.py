{
    "name": "Focus Pharma Replenishment",
    "summary": "Automated demand, stock target, and replenishment suggestions.",
    "version": "18.0.1.0.0",
    "category": "Focus Pharma/Replenishment",
    "author": "Focus Pharma",
    "license": "OEEL-1",
    "depends": ["focus_base", "focus_inventory", "focus_purchase", "stock", "sale_management"],
    "data": [
        "security/ir.model.access.csv",
        "views/focus_replenishment_views.xml",
    ],
    "application": False,
    "installable": True,
}
