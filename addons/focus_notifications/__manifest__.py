{
    "name": "Focus Pharma Notifications",
    "summary": "Email, SMS, WhatsApp, push, and Odoo activity notifications.",
    "version": "18.0.1.0.0",
    "category": "Focus Pharma/Notifications",
    "author": "Focus Pharma",
    "license": "OEEL-1",
    "depends": ["focus_base", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "views/focus_notification_views.xml",
    ],
    "application": False,
    "installable": True,
}
