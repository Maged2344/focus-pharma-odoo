{
    "name": "Focus Pharma Reports",
    "summary": "Operational reports, exports, schedules, and comparisons.",
    "version": "18.0.1.0.0",
    "category": "Focus Pharma/Reporting",
    "author": "Focus Pharma",
    "license": "OEEL-1",
    "depends": ["focus_base", "focus_insurance", "focus_wholesale", "focus_distribution", "account", "stock", "sale_management", "web"],
    "data": [
        "security/ir.model.access.csv",
        "views/focus_report_views.xml",
        "reports/focus_report_templates.xml",
    ],
    "application": False,
    "installable": True,
}
