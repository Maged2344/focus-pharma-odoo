import { test, expect } from '@playwright/test';
import { login, openOdooAction } from './helpers/odoo';

const focusActions = [
  { name: 'Dashboard', action: 610, expected: /Dashboards|Focus Pharma Command Center/ },
  { name: 'Approval Requests', action: 405, expected: /Approval Requests|APR\/2026/ },
  { name: 'Inventory Policies', action: 410, expected: /Inventory Policies|FP-/ },
  { name: 'Insurance Claims', action: 461, expected: /Insurance Claims|CLM\/2026/ },
  { name: 'Insurance Members', action: 460, expected: /Insurance Members|NC-DEMO/ },
  { name: 'Supplier Offers', action: 485, expected: /Supplier Offers|Demo Supplier/ },
  { name: 'Wholesale Customers', action: 490, expected: /Wholesale Customers|City Pharmacy/ },
  { name: 'Helpdesk Tickets', action: 625, expected: /Helpdesk Tickets|HD\/2026/ },
  { name: 'KPI Scorecards', action: 559, expected: /KPI Scorecards|Demo Branch KPI/ },
  { name: 'Distribution Routes', action: 555, expected: /Distribution Routes|Demo Route/ },
];

test.describe('Focus Pharma menus and buttons @buttons @smoke', () => {
  test.beforeEach(async ({ page }) => {
    await login(page);
  });

  for (const item of focusActions) {
    test(`${item.name} action opens`, async ({ page }) => {
      await openOdooAction(page, item.action);
      await expect(page.locator('body')).toContainText(item.expected);
      await expect(page.getByRole('button', { name: 'New' }).first()).toBeVisible();
    });
  }

  test('main app switcher opens and shows installed apps', async ({ page }) => {
    await page.goto('/odoo/discuss');
    await page.getByRole('button', { name: '' }).click();
    await expect(page.getByRole('menuitem', { name: 'Focus Pharma' })).toBeVisible();
    await expect(page.getByRole('menuitem', { name: 'Sales' })).toBeVisible();
    await expect(page.getByRole('menuitem', { name: 'Point of Sale' })).toBeVisible();
  });

  test('Sales quotation primary buttons are visible', async ({ page }) => {
    await page.goto('/odoo/sales');
    await expect(page.getByRole('button', { name: 'New' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Upload' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Search...' })).toBeVisible();
  });

  test('demo quotation action buttons are visible on form', async ({ page }) => {
    await page.goto('/odoo/sales/42');
    await expect(page.getByRole('button', { name: 'Send by Email' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Confirm' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Preview' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Cancel' })).toBeVisible();
  });
});
