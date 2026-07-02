{
    "name": "Focus Pharma Audit",
    "summary": "Immutable audit logs and anomaly detection foundations.",
    "version": "18.0.1.0.0",
    "category": "Focus Pharma/Audit",
    "author": "Focus Pharma",
    "license": "OEEL-1",
    "depends": ["focus_base", "mail"],
    "data": [
        "data/focus_audit_sequences.xml",
        "security/ir.model.access.csv",
        "views/focus_audit_log_views.xml",
    ],
    "application": False,
    "installable": True,
}
