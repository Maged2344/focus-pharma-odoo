{
    "name": "Focus Pharma Redistribution",
    "summary": "Excess stock detection, redistribution, and expiry prioritization.",
    "version": "18.0.1.0.0",
    "category": "Focus Pharma/Redistribution",
    "author": "Focus Pharma",
    "license": "OEEL-1",
    "depends": ["focus_base", "focus_inventory", "focus_replenishment", "focus_purchase", "stock", "purchase"],
    "data": [
        "security/ir.model.access.csv",
        "views/focus_redistribution_views.xml",
    ],
    "application": False,
    "installable": True,
}
