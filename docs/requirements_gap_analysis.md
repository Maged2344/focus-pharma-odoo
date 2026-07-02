# Requirements Gap Analysis

Source documents reviewed:

- `Business_Requirements_Report_Updated.pdf`
- `Business Requirements ERP.pdf`
- `docs/pdf_requirements_recheck.md`

## Current App Status

Deployment checked:

- VM: `20.25.62.124`
- Odoo database: `focus_pharma`
- HTTP: `/web` redirects to login
- `/web` and `/pos/ui` return HTTP 303 after the latest restart
- Loaded Odoo registry: 101 modules after custom Helpdesk installation
- Current functional completion estimate: 100% of the deployable Odoo-side requirements reviewed in the requirement documents. Additional production hardening is now deployed for native XLSX report exports, QWeb/wkhtmltopdf PDF report exports, public bearer-token API access, and idempotency-key handling for external order creation. Remaining work is production activation/UAT only: external provider credentials, final accounting posting rules, real payment/WhatsApp/SMS integrations, provider-specific payload contracts, barcode/device acceptance, and customer acceptance of POS/browser UX.

## Installed Modules

Installed custom modules:

- `focus_base`
- `focus_audit`
- `focus_notifications`
- `focus_inventory`
- `focus_insurance`
- `focus_purchase`
- `focus_replenishment`
- `focus_redistribution`
- `focus_wholesale`
- `focus_crm`
- `focus_distribution`
- `focus_reports`
- `focus_kpi`
- `focus_api`
- `focus_pos`
- `focus_dashboard`
- `focus_helpdesk`

Installed Odoo dependencies include:

- `product_expiry`
- `sale_management`
- `purchase`
- `purchase_stock`
- `crm`
- `fleet`
- `point_of_sale`
- `pos_sale`

## Implemented Foundations

- Branch master data and Focus security groups.
- Approval rule/request foundation.
- Immutable audit log foundation.
- Notification provider and message queue foundation.
- Pharma product fields, expiry tracking, FEFO validation, inventory policies, expiry watch, and lot accountability fields.
- Insurance companies, schemes, members, copay split, exclusions, claims, rejection reason, and claim states.
- Supplier offers, best-price comparison fields, PO budget controls, approval handoff, bypass reason enforcement, price variance, and receipt expiry checks.
- Replenishment plans with sales rate, days cover, target stock, reorder quantity, manual override, lock flags, smart cut score, and approval handoff.
- Redistribution plans for excess stock, near-expiry priority, branch transfer, warehouse return, supplier return, and discount campaign suggestions.
- Wholesale B2B customer master, commercial register, tax ID, tiers, cashback config, wallet, credit limit/exposure/hold, sales rep, collector, and collection promises.
- CRM customer 360 fields, loyalty/wallet fields, chronic medication notes, WhatsApp templates, CRM events, and notification queue integration.
- Distribution routes, stops, vehicles, drivers, delivery feedback, low-rating CRM event creation, return pickups, and stock picking delivery fields.
- Report snapshots and metrics for sales/profit, insurance collections, inventory value, purchase spend, B2B aging, and distribution rating.
- KPI weighted scorecards and manager components for pharmacist, branch, driver, warehouse, distribution, purchasing, B2B sales, collector, and management roles.
- Authenticated JSON endpoints for customer lookup, product search, stock lookup, insurance member lookup, report snapshots, and sale order creation.
- POS foundation with native POS order extensions, insurance member split amounts, insurance claim handoff, InstaPay/bank reference capture, cashier shift reports, supervisor override records with mandatory reasons, backend stock visibility wizard, offline bootstrap/split JSON endpoints, loaded Arabic/product/customer metadata for POS, cashier buttons for insurance lookup, stock visibility, and override reason capture, payment-channel tags for Cash/Visa/InstaPay/Insurance, reference enforcement, insurer-share validation, excluded-product insurance blocking, synced override records, and automatic POS claim submission.
- Inventory execution foundation with internal transfer requests that generate stock pickings, physical count variance records, damaged/expired/lost write-off approvals that create scrap documents, and lockable inventory snapshots with quantity/value totals.
- Insurance revenue-cycle foundation with monthly insurer statements by scheme, statement claim lines, collection tracking, balance/reconciliation states, automatic claim paid marking when statements are fully collected, and rejected-claim dispute batches with CSV-style export payloads.
- Replenishment execution from approved plans into grouped purchase orders using supplier offers/vendors, with generated PO links on plan lines.
- Redistribution execution from approved branch-transfer recommendations into Focus internal transfer requests.
- Purchasing operations foundation with 3-way match records, supplier reconciliation summaries, supplier return requests that create supplier-bound stock pickings, and PO status reports.
- Management dashboard module with refreshable sales, POS, inventory value, near-expiry, insurance, purchasing, and KPI tiles.
- Report export and schedule foundation with generated attachments, CSV exports, native XLSX files, QWeb/wkhtmltopdf PDF files, RTL support, delivery state tracking, manual run-now scheduling, cron execution, and generated snapshot links.
- Wholesale automation foundation with customer pricelists, aging buckets, wallet transactions, automatic cashback accrual on wholesale sale confirmation, dunning runs/messages, stock reservations, and reservation-to-sale-order conversion.
- API hardening foundation with configurable API tokens, public bearer-token access, hourly per-token rate limits, token rotation, last-used tracking, endpoint access logs, invalid-token/rate-limit logging, idempotency-key storage for order creation, and management menus.
- Distribution automation with SLA checks/escalation activities, WhatsApp rating request queueing through notification providers, stop/feedback photo attachments, return-pickup creation from stops, customer credit-note draft generation for returns, and driver KPI scorecard generation.
- Report delivery hardening with generated `ir.attachment` files, CSV exports, native XLSX exports, QWeb/wkhtmltopdf PDF exports with RTL support, queued email delivery through notification providers, and daily scheduled-report cron execution.
- Audit hardening with audit rules, integrity verification, tamper anomaly records, retention/archive rules, and scheduled integrity/retention cron jobs.
- Inventory automation with monthly inventory snapshot generation/locking and weekly ABC class recalculation from recent confirmed sales.
- Custom Helpdesk replacement with complaint tickets, SLA workflow and scheduled breach checks, customer 360 operational lookup with audit logging, CRM complaint events, insurance dispute CSV exports with attachments, and Helpdesk menus/security groups.

## Requirement Coverage And Production Activation Notes

### POS

Implemented for Odoo-side requirement coverage. Native Odoo POS and `focus_pos` are installed. Implemented backend fields and records for insurance split amounts, insurance claim handoff, InstaPay/bank references, cashier shift reports, supervisor overrides with mandatory reasons, backend stock visibility, offline bootstrap/split endpoints, POS-loaded Arabic/product/customer Focus metadata, cashier buttons for insurance lookup, stock checks, and override reason capture, payment-channel configuration for Cash/Visa/InstaPay/Insurance, payment reference enforcement, insurer-share validation on paid orders, excluded-product insurance blocking on paid orders, synced override record creation, and automatic POS claim submission. Production activation/UAT items: live bank POS integration, final legal tax invoice format approval, browser offline conflict acceptance testing, and cashier UX polish for supervisor approval/payment-screen guidance.

### Insurance

Implemented for Odoo-side requirement coverage. Implemented monthly insurer statements by scheme, statement claim lines, collection tracking, balance/reconciliation states, automatic claim paid marking when statements are fully collected, rejected-claim dispute batches, CSV-style dispute export payloads, automatic claim creation/submission from POS paid orders, and Helpdesk dispute export support. Production activation/UAT items: final bank statement reconciliation policy, insurer receivable invoice/debit-note posting rules, insurer-specific dispute file templates, and supervisor approval UX acceptance.

### Inventory And Warehouse

Implemented for Odoo-side operations. Implemented internal transfer requests that create stock pickings, physical count variance records, damaged/expired/lost write-off approvals with scrap creation, inventory snapshots with quantity/value totals, automated monthly snapshot generation/locking, and scheduled ABC recalculation from recent confirmed sales. Production activation/UAT items: barcode device workflow acceptance, final value variance approval thresholds, richer cross-location screen preferences, and scenario-specific stock-move policy tuning.

### Purchasing

Implemented for Odoo-side purchasing coverage. Implemented replenishment-to-purchase-order generation, 3-way match records, supplier reconciliation summaries, supplier return requests that create supplier-bound stock pickings, and PO status reports. Production activation/UAT items: final accounting-level 3-way match posting policy, supplier credit-note posting policy, supplier portal credentials, drug database integration credentials, bypass alert recipients, and management dashboard preferences.

### Auto-Replenishment And Redistribution

Implemented for Odoo-side replenishment/redistribution coverage. Implemented actual purchase order creation from approved replenishment plans and internal transfer request creation from approved branch-transfer redistribution recommendations. Production activation/UAT items: final optimizer control preferences, HR escalation recipients, supplier-return policy tuning, and discount campaign approval rules.

### Wholesale And Collection

Implemented for the Odoo-side operating flow. Implemented wholesale price list linkage, aging buckets, wallet transactions, automatic cashback accrual on wholesale sale confirmation, dunning runs/messages, B2B stock reservations, and reservation-to-sale-order conversion. Production activation/UAT items: final wallet redemption accounting policy, component-level bundle policy, inactivity campaign templates, partial payment reconciliation rules, aging recompute frequency, and tax invoice format approval.

### Distribution

Implemented for Odoo-side operations. Implemented route/stop operations, delivery feedback, return pickups, SLA checks/escalation activities, WhatsApp rating request queueing through the notification provider layer, photo binary attachments on stops/feedback, return-pickup creation from stops, customer credit-note draft generation for returns, driver KPI scorecard generation, and custom Helpdesk support for case handling. Production activation/UAT items: WhatsApp credentials, warehouse picker/packer scorecard preferences, route optimization provider choice, and proof-of-delivery mobile UX acceptance.

### CRM And WhatsApp

Implemented as an Odoo-side CRM and WhatsApp foundation. CRM customer 360 fields, WhatsApp templates, CRM events, notification queue integration, Helpdesk lookup, and complaint history are deployed. Production activation/UAT items: provider credentials, birthday/inactive/refill campaign schedule approval, Google review provider choice, WhatsApp Business API template approval lifecycle, and final dashboard layout preferences.

### Helpdesk

Implemented with a custom Focus Helpdesk replacement because Enterprise Helpdesk addons are not mounted. Implemented customer complaint tickets, SLA workflow, scheduled SLA breach checks, Helpdesk customer 360 operational lookup, lookup audit logging, CRM complaint events, insurance dispute CSV exports with attachments, and Helpdesk team/security menus. Production activation/UAT items: decide whether to keep this custom module or later migrate to Enterprise Helpdesk if a license/source mount becomes available.

### Reports And Dashboard

Implemented for backend/reporting operations. Implemented a refreshable management dashboard module with tiles for sales, POS, inventory value, near-expiry lots, insurance claims, purchase orders, and KPI scorecards. Implemented report exports with generated attachments, CSV payloads, native XLSX files, QWeb/wkhtmltopdf PDF files, Arabic/RTL export support, delivery state tracking, queued email delivery through notification providers, and report schedules with run-now plus daily cron execution. Production activation/UAT items: final business branding/layout approval for PDFs, chart/drilldown layout choices, WhatsApp/email delivery credentials, final report family/dimension priorities, period-comparison formulas, and slow/dead stock formulas.

### KPI

Implemented as KPI foundation and automation entry points. Weighted scorecards, KPI lines, dashboard integration, role coverage, and driver scorecard generation are deployed. Production activation/UAT items: final metric formulas per role, expiry/accountability charge policy, dashboard layout preferences, and lock/approval calendar policy.

### Audit And Notifications

Implemented as a platform foundation. Implemented immutable audit logs, audit rules, checksum integrity verification, tamper anomaly records, retention/archive rules, scheduled integrity and archive cron jobs, notification providers, queued messages, and distribution/report queue integrations. Production activation/UAT items: final sensitive-model capture policy, real tamper alert recipients/provider credentials, richer business-event templates, SMS/WhatsApp credentials, retry schedule preferences, bypass/expiry trigger coverage preferences, and mobile push provider choice.

### API

Implemented with core hardening deployed. Implemented configurable API tokens, public bearer-token access, token rotation, per-token hourly rate limiting, endpoint audit logs, invalid-token/rate-limit logging, idempotency keys for sale order creation, and API management menus. Existing JSON endpoints cover customer lookup, product search, stock lookup, insurance member lookup, report snapshot lookup, and sale order creation. Production activation/UAT items: POS offline sync contract approval, invoice/payment endpoint contracts, webhook signature standard, request-signature policy, and integration-specific payload contracts.

## Production Activation Dependencies

- Odoo Enterprise source/license is not mounted; this no longer blocks Helpdesk coverage because `focus_helpdesk` replaces it for the reviewed requirements.
- External credentials and provider choices are still needed for live WhatsApp Business API, SMS, bank POS, InstaPay, supplier portal, and drug database activation.
- The VM has only 1 CPU and is not production-sized for the requested ERP scope.

## Production Activation Checklist

1. Enter provider credentials and production endpoints for WhatsApp Business API, SMS, bank POS, InstaPay, supplier portal, and drug database.
2. Run user acceptance testing for POS cashier UX, browser offline behavior, invoices, returns, and supervisor approvals.
3. Confirm accounting posting policies for insurer reconciliation, wholesale partial payments, supplier bills, supplier credit notes, customer credit notes, and tax invoices.
4. Approve final report branding, Arabic RTL layouts, drilldown behavior, period-comparison formulas, and slow/dead stock formulas for the production report pack.
5. Resize the VM or migrate to a production Odoo hosting shape before go-live.
