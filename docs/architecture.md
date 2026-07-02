# Architecture Diagram

```mermaid
flowchart LR
    Users[Branch, warehouse, POS, managers, auditors] --> Nginx[Nginx / TLS]
    Nginx --> Odoo[Odoo 18 Enterprise]
    Odoo --> PostgreSQL[(PostgreSQL)]
    Odoo --> Filestore[(Odoo Filestore)]
    Odoo --> Enterprise[Enterprise Addons]
    Odoo --> Custom[Focus Custom Addons]
    Odoo --> Mail[Email Gateway]
    Odoo --> SMS[SMS Provider]
    Odoo --> WhatsApp[WhatsApp Provider]
    Odoo --> Push[Push Provider]
    Odoo --> Jobs[Scheduled Jobs / Queue Workers]
    Jobs --> PostgreSQL
```

## Design Rules

- Odoo core remains unchanged.
- Every Focus Pharma behavior is implemented in custom addons.
- Business domains are isolated by module and integrated through Odoo ORM contracts.
- Shared security and master data live in `focus_base`.
- Heavy reporting uses snapshots and scheduled calculations.
