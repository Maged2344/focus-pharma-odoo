{
    "name": "Focus Pharma Base",
    "summary": "Shared foundation for Focus Pharma ERP modules.",
    "version": "18.0.1.0.0",
    "category": "Focus Pharma/Core",
    "author": "Focus Pharma",
    "license": "OEEL-1",
    "depends": ["base", "mail", "product", "stock", "account"],
    "data": [
        "data/focus_sequences.xml",
        "security/focus_security.xml",
        "security/ir.model.access.csv",
        "views/focus_approval_views.xml",
        "views/focus_branch_views.xml",
    ],
    "application": True,
    "installable": True,
}
