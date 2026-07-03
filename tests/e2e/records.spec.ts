import { test, expect } from '@playwright/test';
import { expectText, login, openOdooAction, searchOdooList } from './helpers/odoo';

test.describe('Focus Pharma demo records @records @smoke', () => {
  test.beforeEach(async ({ page }) => {
    await login(page);
  });

  test('demo insurance claim is approved', async ({ page }) => {
    await openOdooAction(page, 461);
    await expectText(page, 'CLM/2026/00003');
    await expectText(page, 'Maged Focus Pharma Demo Client');
    await expectText(page, 'Nile Care Gold Demo Plan');
    await expectText(page, 'Approved');
  });

  test('demo insurance member has phone and active coverage', async ({ page }) => {
    await openOdooAction(page, 460);
    await expectText(page, 'NC-DEMO-0001');
    await expectText(page, '01009066728');
    await expectText(page, 'Active');
  });

  test('demo quotation exists with expected customer', async ({ page }) => {
    await page.goto('/odoo/sales');
    await searchOdooList(page, 'CLIENT-DEMO-FOCUS-001');
    const removeMyQuotations = page.getByRole('button', { name: 'Remove' }).first();
    if (await page.getByText('My Quotations').isVisible().catch(() => false)) {
      await removeMyQuotations.click();
    }
    await expectText(page, 'Maged Focus Pharma Demo Client');
    await expect(page.locator('body')).toContainText(/931\.50|Quotation|S00042/);
  });

  test('demo products are visible in product list', async ({ page }) => {
    await openOdooAction(page, 182);
    await searchOdooList(page, 'Focus Demo');
    await expectText(page, 'Focus Demo Paracetamol 500mg');
    await expectText(page, 'Focus Demo Vitamin C 1000mg');
    await expectText(page, 'Focus Demo Digital Thermometer');
    await expectText(page, 'Focus Demo ORS Sachets');
    await expectText(page, 'Focus Demo Glucose Meter');
  });

  test('inventory policies exist for demo products', async ({ page }) => {
    await openOdooAction(page, 410);
    await expectText(page, 'FP-PARA-500-DEMO');
    await expectText(page, 'FP-VITC-1000-DEMO');
    await expectText(page, 'Warehouse Policy Test');
    await expect(page.locator('body')).toContainText(/20\.00/);
    await expect(page.locator('body')).toContainText(/200\.00/);
  });

  test('wholesale customer record exists', async ({ page }) => {
    await openOdooAction(page, 490);
    await expectText(page, 'Demo Wholesale Customer - City Pharmacy');
    await expectText(page, 'Demo Gold Wholesale Tier');
    await expect(page.locator('body')).toContainText(/100,000\.00/);
  });

  test('supplier offers exist for demo supplier', async ({ page }) => {
    await openOdooAction(page, 485);
    await expectText(page, 'Demo Supplier - Nile Pharma Distribution');
    await expectText(page, 'FP-PARA-500-DEMO');
    await expectText(page, 'FP-VITC-1000-DEMO');
  });

  test('helpdesk WhatsApp ticket exists', async ({ page }) => {
    await openOdooAction(page, 625);
    await expectText(page, 'HD/2026/000009');
    await expectText(page, 'Demo customer WhatsApp request');
    await expectText(page, 'Insurance');
    await expectText(page, 'On Track');
  });

  test('KPI scorecard exists', async ({ page }) => {
    await openOdooAction(page, 559);
    await expectText(page, 'Demo Branch KPI - Client Presentation');
    await expectText(page, '92.75');
  });

  test('distribution route exists', async ({ page }) => {
    await openOdooAction(page, 555);
    await expectText(page, 'Demo Route - Giza Client Visit');
    await expectText(page, 'Focus Pharma Main Warehouse');
    await expectText(page, '5.00');
  });

  test('approval request exists', async ({ page }) => {
    await openOdooAction(page, 405);
    await expectText(page, 'APR/2026/00013');
    await expectText(page, 'Pending');
    await expectText(page, 'Policy Test Branch Approval');
  });
});
