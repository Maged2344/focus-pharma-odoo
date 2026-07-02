# Focus Pharma Odoo 18 ERP

Production-oriented Odoo 18 implementation for Focus Pharma. The repository contains Docker deployment files plus custom Odoo addons for pharmacy POS, insurance, inventory, purchasing, replenishment, redistribution, wholesale, distribution, CRM, Helpdesk, reports, KPI, audit, notifications, API, and dashboards.

Odoo core is not modified. All business behavior lives under `addons/`.

## Current Status

The application has been deployed and validated on the VM `20.25.62.124` with database `focus_pharma`.

Current deployed coverage is 100% of the deployable Odoo-side requirements reviewed from:

- `Business_Requirements_Report_Updated.pdf`
- `Business Requirements ERP.pdf`
- `docs/pdf_requirements_recheck.md`
- `docs/requirements_gap_analysis.md`

Remaining production work is go-live activation: real provider credentials, final accounting policies, POS/device UAT, final report formulas/layout approval, and production infrastructure sizing.

## What This Application Contains

### Runtime

- Odoo `18.0` Docker service
- PostgreSQL `16` Docker service
- Persistent PostgreSQL volume
- Persistent Odoo filestore volume
- Custom addons mounted from `./addons`
- Optional Enterprise addons mounted from `./enterprise`
- Odoo config in `config/odoo.conf`

### Custom Addons

- `focus_base`: shared security groups, branches, approval foundations, common master data.
- `focus_audit`: immutable audit logs, checksum integrity checks, anomaly records, retention/archive rules, scheduled integrity jobs.
- `focus_notifications`: notification providers, queued messages, email/WhatsApp/SMS-ready message flow.
- `focus_inventory`: pharma product fields, expiry/lot/FEFO controls, physical counts, write-offs, inventory snapshots, ABC automation.
- `focus_insurance`: insurance companies, schemes, members, coverage rules, claims, statements, collections, disputes.
- `focus_purchase`: supplier offers, best-price controls, PO approval/bypass flow, 3-way match, supplier reconciliation, supplier returns, PO status reports.
- `focus_replenishment`: min/max and demand-based replenishment plans that create grouped purchase orders.
- `focus_redistribution`: excess/near-expiry redistribution recommendations that create internal transfer requests.
- `focus_wholesale`: B2B customer master, pricing tiers, cashback wallet, credit exposure, aging, dunning, reservations.
- `focus_crm`: customer 360 fields, WhatsApp templates, CRM events, birthday/inactive/refill campaign foundations.
- `focus_distribution`: drivers, vehicles, routes, stops, delivery feedback, SLA checks, proof photos, returns, driver scorecards.
- `focus_reports`: report snapshots, metrics, schedules, CSV exports, native XLSX exports, QWeb/wkhtmltopdf PDF exports, RTL support.
- `focus_kpi`: weighted KPI scorecards for pharmacists, branches, drivers, warehouse, distribution, purchasing, B2B, collectors, and management.
- `focus_api`: bearer-token API, token rotation, rate limiting, endpoint logs, customer/product/stock/insurance/report/order endpoints, order idempotency keys.
- `focus_pos`: POS insurance split, payment-channel tags, InstaPay/bank references, cashier shift reports, stock visibility, override records, POS claim handoff.
- `focus_dashboard`: management dashboard tiles for sales, POS, inventory, expiry, insurance, purchasing, and KPI.
- `focus_helpdesk`: custom Helpdesk replacement with tickets, SLA workflow, customer lookup, complaint history, dispute exports, audit logging.

### Main Odoo Dependencies

These Odoo modules are expected to be available and installed as dependencies:

- `account`
- `crm`
- `fleet`
- `mail`
- `point_of_sale`
- `pos_sale`
- `product`
- `product_expiry`
- `purchase`
- `purchase_stock`
- `sale_management`
- `stock`
- `web`

## Localhost Deployment

### 1. Requirements

Install these on the local machine:

- Docker Desktop or Docker Engine with Docker Compose
- Git
- Optional: Odoo Enterprise addons if you have a valid Enterprise license

The project runs without modifying Odoo core. Enterprise source is not included in this repository.

### 2. Prepare Environment File

From the project root:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set secure values:

```env
ODOO_VERSION=18.0
ODOO_PORT=8069
ODOO_LONGPOLLING_PORT=8072
POSTGRES_DB=focus_pharma
POSTGRES_USER=odoo
POSTGRES_PASSWORD=change-this-password
ODOO_ADMIN_PASSWORD=change-this-master-password
CUSTOM_ADDONS_PATH=./addons
ENTERPRISE_ADDONS_PATH=./enterprise
ODOO_CONFIG_PATH=./config/odoo.conf
```

Notes:

- `POSTGRES_PASSWORD` is the database password used by Odoo.
- `ODOO_ADMIN_PASSWORD` is the Odoo database manager master password, not an Odoo user login.
- Odoo web users are created inside Odoo after database setup.
- If you do not have Enterprise addons, keep `ENTERPRISE_ADDONS_PATH=./enterprise` and create an empty `enterprise` folder.

### 3. Prepare Enterprise Folder

Community/local custom-only run:

```powershell
New-Item -ItemType Directory -Force enterprise
```

Enterprise run:

```powershell
New-Item -ItemType Directory -Force enterprise
```

Then copy or mount your licensed Odoo Enterprise addons into `enterprise`.

### 4. Start Services

```powershell
docker compose pull
docker compose up -d
```

Open:

```text
http://localhost:8069/web
```

Create or select database `focus_pharma`.

### 5. Install Focus Modules

After Odoo is running, install or upgrade the Focus modules from the command line:

```powershell
docker compose run --rm odoo odoo -d focus_pharma --addons-path=/usr/lib/python3/dist-packages/odoo/addons,/mnt/enterprise-addons,/mnt/custom-addons -i focus_base,focus_audit,focus_notifications,focus_inventory,focus_insurance,focus_purchase,focus_replenishment,focus_redistribution,focus_wholesale,focus_crm,focus_distribution,focus_reports,focus_kpi,focus_api,focus_pos,focus_dashboard,focus_helpdesk --stop-after-init
```

For updates after code changes:

```powershell
docker compose run --rm odoo odoo -d focus_pharma --addons-path=/usr/lib/python3/dist-packages/odoo/addons,/mnt/enterprise-addons,/mnt/custom-addons -u focus_base,focus_audit,focus_notifications,focus_inventory,focus_insurance,focus_purchase,focus_replenishment,focus_redistribution,focus_wholesale,focus_crm,focus_distribution,focus_reports,focus_kpi,focus_api,focus_pos,focus_dashboard,focus_helpdesk --stop-after-init
docker compose restart odoo
```

### 6. Check Local Health

```powershell
docker compose ps
curl.exe -I http://localhost:8069/web
```

Expected web response is usually `303` redirecting to `/web/login`.

## Production Deployment

### 1. Server Requirements

Minimum technical requirements for a real production go-live should be sized by transaction volume, but the current 1 CPU VM is not enough for this ERP scope.

Recommended starting point:

- 4 or more vCPU
- 8-16 GB RAM minimum
- SSD storage
- Daily database and filestore backups
- HTTPS reverse proxy with valid TLS certificate
- SMTP/WhatsApp/SMS/payment provider access
- Monitoring for CPU, RAM, disk, PostgreSQL, Odoo logs, and HTTP health

### 2. Deploy Files To Server

Example using the existing VM/key:

```powershell
scp -i "c:\Users\LENOVO\Desktop\CloudStacks\Devops-Academy-VM_key.pem" -r "c:\Users\LENOVO\Desktop\CloudStacks\focus-pharma-odoo" maged@20.25.62.124:~/focus-pharma-odoo
```

On the server:

```bash
cd ~/focus-pharma-odoo
cp .env.example .env
mkdir -p enterprise
chmod -R a+rX addons
```

Edit `.env` with production passwords and paths. Do not commit or share `.env`.

### 3. Start Production Containers

```bash
docker compose pull
docker compose up -d
```

### 4. Install Or Upgrade Modules

```bash
docker compose run --rm odoo odoo -d focus_pharma --addons-path=/usr/lib/python3/dist-packages/odoo/addons,/mnt/enterprise-addons,/mnt/custom-addons -u focus_base,focus_audit,focus_notifications,focus_inventory,focus_insurance,focus_purchase,focus_replenishment,focus_redistribution,focus_wholesale,focus_crm,focus_distribution,focus_reports,focus_kpi,focus_api,focus_pos,focus_dashboard,focus_helpdesk --stop-after-init
docker compose restart odoo
```

Important: after copying addon folders with `scp -r`, run:

```bash
chmod -R a+rX addons
```

If the Odoo container cannot read an addon folder, Odoo may report the module as `not installable` even when the manifest is correct.

### 5. Production Health Checks

```bash
docker compose ps
docker compose logs --tail=100 odoo
curl -I http://localhost:8069/web
```

Expected `/web` behavior is HTTP `303` redirect to login.

## Using These Plugins In Another Odoo

You can use this project as a custom-addons source for another Odoo 18 instance.

### Option A: Copy All Focus Addons

Copy the full `addons/` folder into the other Odoo server, for example:

```text
/opt/odoo/custom-addons/focus_base
/opt/odoo/custom-addons/focus_inventory
/opt/odoo/custom-addons/focus_reports
...
```

Add the path to the other Odoo `addons_path`:

```ini
addons_path = /usr/lib/python3/dist-packages/odoo/addons,/opt/odoo/custom-addons
```

Restart Odoo, update the apps list, then install the modules from Apps or from command line:

```bash
odoo -d your_database --addons-path=/usr/lib/python3/dist-packages/odoo/addons,/opt/odoo/custom-addons -i focus_base,focus_audit,focus_notifications,focus_inventory,focus_insurance,focus_purchase,focus_replenishment,focus_redistribution,focus_wholesale,focus_crm,focus_distribution,focus_reports,focus_kpi,focus_api,focus_pos,focus_dashboard,focus_helpdesk --stop-after-init
```

### Option B: Copy Only Selected Plugins

Many modules depend on each other. Always copy the requested module plus its dependencies from its `__manifest__.py`.

Common examples:

- Reports only: copy `focus_base`, `focus_insurance`, `focus_wholesale`, `focus_distribution`, `focus_reports`, plus Odoo dependencies.
- API only: copy `focus_base`, `focus_inventory`, `focus_insurance`, `focus_crm`, `focus_reports`, `focus_api`, plus Odoo dependencies.
- Helpdesk only: copy `focus_base`, `focus_audit`, `focus_crm`, `focus_insurance`, `focus_helpdesk`, plus Odoo dependencies.
- POS customizations: copy `focus_base`, `focus_insurance`, `focus_inventory`, `focus_pos`, plus Odoo POS dependencies.

If the other Odoo is not version 18, review and test the modules before installing. These addons were built and validated for Odoo 18.

### Integration Notes

- Do not copy database data blindly from one Odoo to another unless both databases have the same modules and compatible master data.
- Install dependencies first, then the target Focus module.
- Run module upgrades with the full custom addons path.
- Check Odoo logs for missing dependency or access-right errors.
- For external systems, use `focus_api` bearer tokens instead of exposing normal Odoo user sessions.

## API Usage

Create API tokens from the Focus API menus in Odoo.

Supported token headers:

```http
Authorization: Bearer <token>
```

Legacy header also works:

```http
X-Focus-Api-Token: <token>
```

For external order creation, send an idempotency key:

```http
X-Focus-Idempotency-Key: unique-request-id
```

Main endpoints:

- `/focus/api/customer/lookup`
- `/focus/api/product/search`
- `/focus/api/inventory/stock`
- `/focus/api/insurance/member`
- `/focus/api/reports/snapshot`
- `/focus/api/orders/create`

## What The User Must Provide For Production

The code-deployable ERP modules are present. The deployment owner or business user must still provide the following before real go-live.

### Access And Licensing

- Odoo Enterprise addons path or confirmation that the deployment will run custom/community-only.
- Odoo production admin users and role assignments.
- Domain name and DNS access.
- TLS certificate or certificate automation method.

### Provider Credentials

- WhatsApp Business API provider credentials and approved templates.
- SMS provider credentials.
- SMTP/email provider credentials.
- Bank POS integration details and device/API documentation.
- InstaPay integration/reference validation rules.
- Supplier portal endpoint/API documentation.
- Drug database provider/API documentation.
- Optional route optimization provider credentials.

### Business Policies

- Final accounting posting rules for insurer reconciliation, supplier bills, supplier credit notes, customer credit notes, wholesale partial payments, tax invoices, and wallet redemption.
- Final approval limits for PO bypass, supervisor override, write-off, returns, discounts, and credit holds.
- Final insurance scheme rules, exclusion lists, copay rules, and insurer statement formats.
- Final KPI formulas, weights, periods, lock rules, and approval calendar.
- Final replenishment, redistribution, supplier return, and discount campaign policies.

### Data For Go-Live

- Branches, warehouses, locations, users, roles, and employees.
- Product catalog with barcodes, Arabic names, categories, cost, sale price, taxes, tracking, min/max, suppliers, and expiry/batch requirements.
- Opening inventory by warehouse/branch, lot, batch, expiry, quantity, and value.
- Suppliers, supplier offers, lead times, MOQ, price lists, and payment terms.
- Insurance companies, schemes, members, limits, exclusions, and opening balances.
- B2B customers, credit limits, price lists, wallet balances, opening receivables, and collectors.
- Vehicles, drivers, route plans, delivery zones, and proof-of-delivery rules.

### UAT And Sign-Off

- POS barcode scan/search test with the real 20,000+ SKU catalog.
- POS offline/reconnect conflict testing.
- POS payment flow sign-off for Cash, Visa, InstaPay, Insurance, split payments, references, and supervisor approvals.
- Barcode scanner and warehouse device testing for goods receipt and physical counts.
- Legal tax invoice sign-off.
- Arabic RTL PDF/XLSX report layout approval.
- Report formulas for P&L, opening/closing inventory, near-expiry, slow/dead stock, collection, DSO, distribution, and KPI reports.
- Helpdesk quick-answer and refill-suggestion rule approval.

### Infrastructure

- Production-sized VM or managed Odoo hosting.
- Automated PostgreSQL and filestore backups.
- Restore test procedure.
- Log rotation.
- Monitoring and alerting.
- Firewall rules allowing only required ports.
- Reverse proxy for HTTPS.

## Useful Commands

Local logs:

```powershell
docker compose logs -f odoo
```

Restart Odoo:

```powershell
docker compose restart odoo
```

Upgrade a single module:

```powershell
docker compose run --rm odoo odoo -d focus_pharma --addons-path=/usr/lib/python3/dist-packages/odoo/addons,/mnt/enterprise-addons,/mnt/custom-addons -u focus_reports --stop-after-init
docker compose restart odoo
```

Backup database from Docker PostgreSQL:

```powershell
docker compose exec db pg_dump -U odoo focus_pharma > focus_pharma_backup.sql
```

## Important Documentation

- `docs/requirements_gap_analysis.md`: requirement coverage and remaining go-live items.
- `docs/pdf_requirements_recheck.md`: direct comparison against the two PDF requirement files.
- `docs/acceptance_test_report.md`: validation evidence and smoke-test summary.
