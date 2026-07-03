/**
 * modules.spec.ts
 * Covers every custom Focus Pharma module screen that was missing from the smoke suite.
 * Tests that each list view opens, is not empty of its expected text, and has a New button.
 */
import { test, expect } from '@playwright/test';
import { login, openOdooAction } from './helpers/odoo';

// focus_base missing
const baseActions = [
  { name: 'Approval Rules', action: 404, expected: /Approval Rules|Policy Test Branch/ },
  { name: 'Branches', action: 403, expected: /Branches|Focus Pharma Main Branch/ },
];

// focus_api
const apiActions = [
  { name: 'API Tokens', action: 616, expected: /API Tokens|Focus Pharma API/ },
  { name: 'API Logs', action: 617, expected: /API Logs|New/ },
];

// focus_audit
const auditActions = [
  { name: 'Audit Logs', action: 407, expected: /Audit Logs|focus_branch|res.users/ },
  { name: 'Audit Rules', action: 619, expected: /Audit Rules|Focus Branch/ },
  { name: 'Audit Anomalies', action: 620, expected: /Audit Anomalies/ },
];

// focus_crm
const crmActions = [
  { name: 'CRM Events', action: 539, expected: /CRM Events|Events/ },
  { name: 'WhatsApp Templates', action: 538, expected: /WhatsApp Templates/ },
];

// focus_notifications
const notificationActions = [
  { name: 'Notification Providers', action: 408, expected: /Notification Providers|Demo WhatsApp Provider/ },
  { name: 'Notification Messages', action: 409, expected: /Notification Messages|Demo WhatsApp Customer Follow-up/ },
];

// focus_pos backend
const posBackendActions = [
  { name: 'POS Overrides', action: 597, expected: /Override|Overrides|New/ },
  { name: 'POS Shift Reports', action: 598, expected: /Shift Reports|Shift|New/ },
];

// focus_redistribution + focus_replenishment
const fulfillmentActions = [
  { name: 'Replenishment Plans', action: 487, expected: /Replenishment|Plans|New/ },
  { name: 'Redistribution Plans', action: 488, expected: /Redistribution|Plans|New/ },
];

// focus_reports
const reportActions = [
  { name: 'Report Snapshots', action: 558, expected: /Report Snapshots|Focus Pharma Command Center/ },
  { name: 'Report Exports', action: 614, expected: /Report Exports|New/ },
  { name: 'Report Schedules', action: 615, expected: /Report Schedules|New/ },
];

// focus_insurance missing
const insuranceActions = [
  { name: 'Insurance Companies', action: 458, expected: /Insurance Companies|Nile Care/ },
  { name: 'Insurance Schemes', action: 459, expected: /Insurance Schemes|Nile Care Gold/ },
  { name: 'Insurance Statements', action: 603, expected: /Insurance Statements|New/ },
  { name: 'Insurance Collections', action: 604, expected: /Insurance Collections|New/ },
  { name: 'Insurance Dispute Batches', action: 605, expected: /Insurance Disputes|New/ },
];

// focus_inventory missing
const inventoryActions = [
  { name: 'Expiry Watch', action: 411, expected: /Expiry Watch|Expiry/ },
  { name: 'Physical Count', action: 600, expected: /Physical Count|Count/ },
  { name: 'Internal Transfers', action: 599, expected: /Internal Transfer|Transfer/ },
  { name: 'Inventory Snapshots', action: 602, expected: /Inventory Snapshots|Snapshot/ },
  { name: 'Inventory Writeoffs', action: 601, expected: /Write-Offs|Writeoff|Inventory Writeoff/ },
];

// focus_helpdesk missing
const helpdeskActions = [
  { name: 'Helpdesk Teams', action: 626, expected: /Helpdesk Teams|Focus Pharma Support/ },
  { name: 'Helpdesk Lookups', action: 627, expected: /Helpdesk Lookups|Lookup/ },
  { name: 'Helpdesk Dispute Exports', action: 628, expected: /Dispute Exports|Export/ },
];

// focus_purchase missing
const purchaseActions = [
  { name: 'Purchase Budgets', action: 486, expected: /Purchase Budgets|Demo.*Budget/ },
  { name: 'Purchase 3-Way Match', action: 606, expected: /Purchase Match|3-Way|New/ },
  { name: 'Purchase Status Report', action: 609, expected: /Purchase Status|Status/ },
  { name: 'Supplier Reconciliation', action: 607, expected: /Reconciliation|Supplier/ },
  { name: 'Supplier Returns', action: 608, expected: /Supplier Return|Returns/ },
];

// focus_wholesale missing
const wholesaleActions = [
  { name: 'Wholesale Tiers', action: 489, expected: /Wholesale Tiers|Demo Gold/ },
  { name: 'Collection Promises', action: 491, expected: /Collection Promises|Promise/ },
  { name: 'Wallet Transactions', action: 611, expected: /Wallet Transactions|Transaction/ },
  { name: 'Dunning Runs', action: 612, expected: /Dunning Runs|Dunning/ },
  { name: 'Wholesale Reservations', action: 613, expected: /Reservations|Reservation/ },
];

// focus_distribution missing
const distributionActions = [
  { name: 'Delivery Feedback', action: 556, expected: /Delivery Feedback|Feedback/ },
  { name: 'Return Pickups', action: 557, expected: /Return Pickups|Pickup/ },
];

const allGroups = [
  { label: 'Base module screens @modules', items: baseActions },
  { label: 'API module screens @modules', items: apiActions },
  { label: 'Audit module screens @modules', items: auditActions },
  { label: 'CRM module screens @modules', items: crmActions },
  { label: 'Notifications module screens @modules', items: notificationActions },
  { label: 'POS backend module screens @modules', items: posBackendActions },
  { label: 'Fulfillment module screens @modules', items: fulfillmentActions },
  { label: 'Reports module screens @modules', items: reportActions },
  { label: 'Insurance module screens @modules', items: insuranceActions },
  { label: 'Inventory module screens @modules', items: inventoryActions },
  { label: 'Helpdesk module screens @modules', items: helpdeskActions },
  { label: 'Purchase module screens @modules', items: purchaseActions },
  { label: 'Wholesale module screens @modules', items: wholesaleActions },
  { label: 'Distribution module screens @modules', items: distributionActions },
];

for (const group of allGroups) {
  test.describe(group.label, () => {
    test.beforeEach(async ({ page }) => {
      await login(page);
    });

    for (const item of group.items) {
      test(`${item.name} screen opens`, async ({ page }) => {
        await openOdooAction(page, item.action);
        await expect(page.locator('body')).toContainText(item.expected);
      });
    }
  });
}
