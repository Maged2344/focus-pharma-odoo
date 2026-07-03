# Focus Pharma Odoo Tests

Playwright tests for the live Focus Pharma Odoo deployment.

## Install

```bash
cd tests
npm install
npx playwright install chromium
```

## Run

```bash
npm test
npm run test:smoke
npm run test:pages
npm run test:auth
npm run test:buttons
npm run test:records
npm run test:pos
npm run test:api
npm run test:infra
```

## Environment

Defaults target production:

```bash
BASE_URL=https://pharma.cloud-stacks.com
ODOO_MANAGER_USER=manager.policy@pharma.cloud-stacks.com
ODOO_MANAGER_PASSWORD=ManagerRole@2026!
ODOO_CASHIER_USER=cashier.policy@pharma.cloud-stacks.com
ODOO_CASHIER_PASSWORD=CashierRole@2026!
ODOO_PORTAL_USER=portal.policy@pharma.cloud-stacks.com
ODOO_PORTAL_PASSWORD=PortalRole@2026!
```

Override these variables when testing another Odoo URL or another set of users.

## Coverage

- Public login, portal redirect, backend shell.
- Manager, cashier, and portal login flows.
- Main Focus Pharma action screens and core buttons.
- Demo records: products, quotation, insurance member/claim, inventory policies, supplier offers, wholesale customer, helpdesk ticket, KPI scorecard, distribution route, approval request.
- POS open-register flow and legacy wrong-route detection.
- Basic HTTP, static asset, and HTTPS header checks.

These tests are broad smoke/regression tests. They do not click destructive buttons such as confirming sales, approving requests, deleting rows, or closing POS sessions.
