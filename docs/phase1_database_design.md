# Phase 1 Database Design

## Objective

Define the domain boundaries, primary entities, and cross-module relationships for Focus Pharma on Odoo 18 Enterprise.

## Module Boundaries

| Module | Ownership |
| --- | --- |
| `focus_base` | Shared groups, branch master data, common configuration |
| `focus_pos` | POS workflows, shifts, customer lookup, payment extensions |
| `focus_insurance` | Company, scheme, member, coverage, claims, collections |
| `focus_inventory` | Pharmaceutical stock controls, FEFO, expiry, batches, counts |
| `focus_purchase` | Supplier comparison, approvals, budgets, returns |
| `focus_replenishment` | Demand calculation, reorder suggestions, budget optimization |
| `focus_redistribution` | Excess stock detection, redistribution recommendations, returns, expiry prioritization |
| `focus_distribution` | Routes, drivers, vehicles, deliveries, scorecards |
| `focus_wholesale` | Wholesale accounts, credit, tier pricing, collections |
| `focus_crm` | Customer profile, loyalty, campaigns, triggers |
| `focus_helpdesk` | Customer 360, complaints, SLA, exports |
| `focus_reports` | Exportable reports, schedules, comparison, drilldown |
| `focus_kpi` | Weighted scoring for people, branches, warehouse, management |
| `focus_audit` | Immutable audit trail, before/after values, tamper checks |
| `focus_notifications` | Email, SMS, WhatsApp, push, Odoo activities |
| `focus_dashboard` | OWL dashboards, charts, status indicators |
| `focus_api` | REST API controllers for external channels |

## Core Shared Entities

### Branch

Model: `focus.branch`

Purpose: Represents every operating branch. It links to Odoo companies, warehouses, users, contacts, and future branch KPIs.

Important constraints:

- Branch code is unique per company.
- Closing date cannot be earlier than opening date.
- Every branch belongs to a company.

## Security Model

The base security hierarchy starts with `Focus User` and expands into cashier, warehouse, helpdesk, auditor, branch manager, manager, and administrator groups.

Later modules must attach permissions to these groups instead of creating isolated role systems.

## Performance Design

- High-cardinality lookup fields use `index=True`.
- Transactional modules must use Odoo batch ORM APIs for bulk operations.
- Heavy calculations will be delegated to scheduled jobs and queue workers in later phases.
- Report modules must store snapshot tables for historical comparison instead of recalculating all history live.

## Next Phase

Phase 2 will add core master data extensions, configuration settings, audit mixins, approval foundations, and module-level installation tests.
