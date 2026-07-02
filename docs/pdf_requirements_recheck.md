# PDF Requirements Recheck

Date: 2026-07-02

## Source PDFs Found

- `Business_Requirements_Report_Updated.pdf`
- `Business Requirements ERP.pdf`

## Review Method

Text was extracted from both PDFs using `pypdf`. The second PDF contains compact/vertically encoded text in places, so extraction was normalized before review. The extracted requirements were compared against the deployed Odoo modules, the current gap analysis, and the acceptance smoke tests.

## Test Evidence Reused

The latest acceptance smoke suite passed 12/12 representative workflow checks against the deployed VM and was rollback-safe.

Covered workflows:

- Installed Focus module registry
- Registered Focus models
- Active Focus cron jobs
- CRM customer lookup
- Notification queue
- Audit log/rule/integrity
- Insurance claim lifecycle
- Inventory snapshot and ABC recalculation
- Report export and schedule execution
- Custom Helpdesk workflow
- Distribution route workflow and driver scorecard
- API token rotation

## PDF Fit Summary

The deployed application fits the main Odoo-side structure required by the PDFs: POS extensions, insurance, inventory, purchase controls, replenishment, redistribution, B2B wholesale, distribution, CRM/WhatsApp foundation, reports, KPI, audit, API, and custom Helpdesk.

However, the PDFs include several requirements that are not fully production-complete until external integrations, final business-specific formulas, or business UAT are completed.

## Requirements Needing Production Customization Or UAT

### POS

PDF requirements include barcode scan/search under 2 seconds at 20K+ SKUs, 30-60 minute offline mode with auto-sync, bank POS integration, legal tax invoice, and clear payment-screen insurance split.

Current fit: backend and POS foundations are implemented, including payment channels, references, insurance split records, claim handoff, stock/insurance/override buttons, and offline/bootstrap endpoints.

Needs customization/UAT:

- Browser/device performance test with real 20K+ product catalog.
- Final cashier payment-screen UX approval.
- Real bank POS integration credentials/device workflow.
- Legal tax invoice template sign-off.
- Offline sync conflict UAT in browser/POS devices.

### Purchasing And Supplier Cycle

PDF requirements include best-price engine, PO approval alerts, restricted/bypass PO workflow, PO status report, 3-way match, supplier portal, drug database integration, supplier reconciliation, and supplier returns with credit note.

Current fit: Odoo-side supplier offers, best-price fields, PO controls, approval handoff, bypass reasons, price variance, 3-way match records, supplier reconciliation summaries, supplier returns, and PO status reports are implemented.

Needs customization/UAT:

- Supplier portal credentials and endpoint contract.
- Drug database provider/API contract.
- Final accounting posting rules for supplier credit notes and vendor-bill matching.
- Email/mobile alert provider recipients and credentials.

### Inventory And Warehouse

PDF requirements include multi-warehouse, single catalog, batch/expiry/FEFO, internal transfers, stock visibility, write-offs, barcode physical counts, min/max, ABC classification, goods receipt controls, opening/closing balances, near-expiry reports, and month start/end inventory value/count.

Current fit: multi-location Odoo stock, product pharma fields, expiry/lot tracking, FEFO validation, internal transfers, snapshots, write-offs, policies, expiry watch, monthly snapshot cron, and ABC recalculation are implemented.

Needs customization/UAT:

- Barcode physical count with actual scanner/device flow.
- Goods receipt scanning workflow with warehouse devices.
- Final variance thresholds and approval policy.
- Final report format for opening/closing balance by branch/warehouse.

### Replenishment And Redistribution

PDF requirements include auto-replenishment, smart redistribution, excess/near-expiry movement, supplier returns, and discount campaigns.

Current fit: replenishment plans can create grouped purchase orders, and redistribution plans can create internal transfer requests.

Needs customization/UAT:

- Final optimizer sliders/control values.
- Supplier-return execution policy from redistribution scenarios.
- Discount campaign execution/approval rules.

### Wholesale And Collection

PDF requirements include B2B pricing, bundles, cashback wallet, aging, credit, bundle performance, inactive customers, collection promises, DSO, collection percentage, and overdue exposure.

Current fit: wholesale customer master, tiers, pricelist linkage, credit exposure/hold, wallet transactions, cashback accrual, dunning, aging buckets, reservations, and reservation-to-sale-order conversion are implemented.

Needs customization/UAT:

- Wallet redemption accounting behavior.
- Bundle/component deduction policy.
- DSO and collection performance report formulas.
- Inactivity campaign templates and schedule.
- Partial payment reconciliation rules.

### Distribution

PDF requirements include drivers, routes, ratings, complaints by route/driver, delivery returns, SLA, photo/proof, and scorecards.

Current fit: routes/stops, delivery feedback, return pickups, SLA checks, WhatsApp rating queueing, photo attachments, return credit-note drafts, custom Helpdesk case handling, and driver scorecards are implemented.

Needs customization/UAT:

- WhatsApp provider credentials.
- Route optimization provider/algorithm decision.
- Proof-of-delivery mobile UX sign-off.
- Warehouse picker/packer scorecards if required by final operations.

### CRM, WhatsApp, And Helpdesk

PDF requirements include customer 360, insurance dispensing history, lookup by mobile/national ID/card/name, quick answers, refill suggestions, complaint SLA tickets, dispute export, read-only helpdesk, and audit logging.

Current fit: CRM fields/events, WhatsApp templates, notification queue, custom Helpdesk tickets, SLA cron, customer lookup, complaint events, dispute CSV export, and lookup audit logging are implemented.

Needs customization/UAT:

- Final quick-answer screens for helpdesk agents.
- Refill suggestion rules using real chronic-medication data.
- WhatsApp template approval lifecycle with provider credentials.
- Read-only group policy review for helpdesk users.

### Reports And Dashboard

PDF requirements include many branch/pharmacy/warehouse/P&L/purchase/inventory/insurance/B2B/collection/distribution reports, Excel and PDF exports, Arabic RTL rendering, drilldown to invoice line/SKU/batch, daily pre-aggregated snapshots, period compare, slow/dead stock, and profitability dimensions.

Current fit: report snapshots, dashboard tiles, metrics, generated attachments, CSV payloads, native XLSX files, QWeb/wkhtmltopdf PDF files, RTL flag, schedule cron, and export delivery queue are implemented.

Needs customization/UAT:

- Arabic RTL visual template approval.
- Drilldown UI to invoice line/SKU/batch.
- Full report family expansion for every listed pharmacy/warehouse/collection/P&L report.
- Period comparison and slow/dead stock report final formulas.

### KPI

PDF requirements include KPI scorecards for pharmacists, branches, drivers, warehouse, distribution, purchasing, B2B sales, collectors, and management.

Current fit: KPI scorecard and KPI line foundation is implemented, with driver scorecard generation and dashboard integration.

Needs customization/UAT:

- Final formulas and weights per role.
- Automatic population for every role.
- Period lock/approval policy.

### Audit, Notifications, And API

PDF requirements include immutable audit trail, before/after capture, notifications, exports, and integrations.

Current fit: immutable audit logs, rules, checksum verification, anomalies, retention, notifications, API tokens, public bearer-token access, rate limits, endpoint logs, and idempotency-key handling for order creation are implemented.

Needs customization/UAT:

- Final sensitive-model list for automatic before/after capture.
- Real outbound provider credentials for alerts.
- Public integration payload contracts and webhook/request signatures.

## Final Finding

The system is not missing a major Odoo module for the PDF requirements. The main ERP structure is implemented and deployed.

The remaining work is production customization and acceptance, especially around external integrations, business-specific report formulas/layout approval, final invoice templates, POS device/browser behavior, and exact accounting posting policies. These should be treated as go-live readiness tasks rather than missing base modules.
