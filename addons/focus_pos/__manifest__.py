{
    "name": "Focus Pharma POS",
    "summary": "POS extensions for pharmaceutical retail operations.",
    "version": "18.0.1.0.0",
    "category": "Focus Pharma/POS",
    "author": "Focus Pharma",
    "license": "OEEL-1",
    "depends": ["focus_base", "focus_inventory", "focus_insurance", "focus_crm", "focus_notifications", "point_of_sale", "account", "stock"],
    "data": [
        "data/focus_pos_sequences.xml",
        "security/ir.model.access.csv",
        "views/focus_pos_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "focus_pos/static/src/app/focus_pos_buttons.js",
            "focus_pos/static/src/app/focus_pos_buttons.xml",
            "focus_pos/static/src/app/focus_pos.scss",
        ],
    },
    "application": False,
    "installable": True,
}
