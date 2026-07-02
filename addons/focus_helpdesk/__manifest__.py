{
    "name": "Focus Pharma Helpdesk",
    "summary": "Customer complaints, SLA workflow, operational lookup, and insurance dispute support.",
    "version": "18.0.1.0.0",
    "category": "Focus Pharma/Helpdesk",
    "author": "Focus Pharma",
    "license": "OEEL-1",
    "depends": ["focus_base", "focus_crm", "focus_insurance", "focus_audit", "sale_management", "account", "mail"],
    "data": [
        "data/focus_helpdesk_sequences.xml",
        "security/ir.model.access.csv",
        "views/focus_helpdesk_views.xml",
    ],
    "application": False,
    "installable": True,
}
