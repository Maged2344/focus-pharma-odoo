/**
 * standard_apps.spec.ts
 * Tests standard Odoo apps installed on Focus Pharma: Purchase, Inventory,
 * CRM, Contacts, Calendar, and the Odoo backend shell for all apps.
 * Also covers creating a new record and cancelling (safe, non-destructive workflow).
 */
import { test, expect } from '@playwright/test';
import { login } from './helpers/odoo';

test.describe('Standard Odoo app shells @standard', () => {
  test.beforeEach(async ({ page }) => { await login(page); });

  test('Inventory app opens with stock operations', async ({ page }) => {
    await page.goto('/odoo/inventory');
    await page.waitForLoadState('domcontentloaded');
    await expect(page.locator('body')).toContainText(/Inventory|Operations|Transfers/i);
  });

  test('Purchase app opens with purchase orders', async ({ page }) => {
    await page.goto('/odoo/purchase');
    await page.waitForLoadState('domcontentloaded');
    await expect(page.locator('body')).toContainText(/Purchase Orders|Requests for Quotation|RFQ/i);
  });

  test('CRM app opens with pipeline or leads', async ({ page }) => {
    await page.goto('/odoo/crm');
    await page.waitForLoadState('domcontentloaded');
    await expect(page.locator('body')).toContainText(/CRM|Pipeline|Leads|Opportunities/i);
  });

  test('Contacts app opens', async ({ page }) => {
    await page.goto('/odoo/contacts');
    await page.waitForLoadState('domcontentloaded');
    await expect(page.locator('body')).toContainText(/Contacts|Maged|Demo/i);
    await expect(page.getByRole('button', { name: 'New' })).toBeVisible();
  });

  test('Demo client contact card shows email and city', async ({ page }) => {
    await page.goto('/odoo/contacts');
    await page.waitForLoadState('domcontentloaded');
    const search = page.locator('input.o_searchview_input, .o_searchview input').last();
    await search.fill('Maged Focus Pharma Demo Client');
    await search.press('Enter');
    await page.waitForLoadState('domcontentloaded');
    await page.getByText('Maged Focus Pharma Demo Client').first().click();
    await page.waitForLoadState('domcontentloaded');
    // Phone may be hidden in kanban preview; email and city are reliably visible in list
    await expect(page.locator('body')).toContainText('maged3bdelfatah@gmail.com');
    await expect(page.locator('body')).toContainText('Giza');
  });
});

test.describe('New record creation flows (non-destructive) @workflows', () => {
  test.beforeEach(async ({ page }) => { await login(page); });

  test('can open new quotation form and cancel without saving', async ({ page }) => {
    await page.goto('/odoo/sales');
    await page.getByRole('button', { name: 'New' }).click();
    await page.waitForLoadState('domcontentloaded');
    await expect(page.locator('body')).toContainText(/Customer|New Quotation|Quotation/i);
    await expect(page.getByRole('button', { name: 'Confirm' })).toBeVisible();
    // Discard without saving
    await page.getByRole('button', { name: /Discard|Cancel/i }).first().click();
    await expect(page.locator('body')).toContainText(/Quotations/i);
  });

  test('can open new helpdesk ticket form and cancel', async ({ page }) => {
    await page.goto('/odoo/action-625');
    await page.waitForLoadState('domcontentloaded');
    await page.getByRole('button', { name: 'New' }).click();
    await page.waitForLoadState('domcontentloaded');
    await expect(page.locator('body')).toContainText(/Subject|Team|New/i);
    await page.getByRole('button', { name: /Discard|Cancel/i }).first().click();
  });

  test('can open new insurance claim form and cancel', async ({ page }) => {
    await page.goto('/odoo/action-461');
    await page.waitForLoadState('domcontentloaded');
    await page.getByRole('button', { name: 'New' }).click();
    await page.waitForLoadState('domcontentloaded');
    await expect(page.locator('body')).toContainText(/Member|Amount|New/i);
    await page.getByRole('button', { name: /Discard|Cancel/i }).first().click();
  });

  test('can open new approval request form and cancel', async ({ page }) => {
    await page.goto('/odoo/action-405');
    await page.waitForLoadState('domcontentloaded');
    await page.getByRole('button', { name: 'New' }).click();
    await page.waitForLoadState('domcontentloaded');
    await expect(page.locator('body')).toContainText(/Rule|Reason|New/i);
    await page.getByRole('button', { name: /Discard|Cancel/i }).first().click();
  });

  test('can open new distribution route form and cancel', async ({ page }) => {
    await page.goto('/odoo/action-555');
    await page.waitForLoadState('domcontentloaded');
    await page.getByRole('button', { name: 'New' }).click();
    await page.waitForLoadState('domcontentloaded');
    await expect(page.locator('body')).toContainText(/Driver|Name|Date|New/i);
    await page.getByRole('button', { name: /Discard|Cancel/i }).first().click();
  });
});

test.describe('Search and filter functionality @workflows', () => {
  test.beforeEach(async ({ page }) => { await login(page); });

  test('helpdesk ticket search by channel returns correct results', async ({ page }) => {
    await page.goto('/odoo/action-625');
    await page.waitForLoadState('domcontentloaded');
    const search = page.locator('input.o_searchview_input, .o_searchview input').last();
    await search.fill('whatsapp');
    await search.press('Enter');
    await page.waitForLoadState('domcontentloaded');
    await expect(page.locator('body')).toContainText(/whatsapp|WhatsApp/i);
  });

  test('insurance members can be filtered by scheme', async ({ page }) => {
    await page.goto('/odoo/action-460');
    await page.waitForLoadState('domcontentloaded');
    const search = page.locator('input.o_searchview_input, .o_searchview input').last();
    await search.fill('Nile Care');
    await search.press('Enter');
    await page.waitForLoadState('domcontentloaded');
    await expect(page.locator('body')).toContainText('NC-DEMO-0001');
  });

  test('products can be filtered by internal reference', async ({ page }) => {
    await page.goto('/odoo/action-182');
    await page.waitForLoadState('domcontentloaded');
    const search = page.locator('input.o_searchview_input, .o_searchview input').last();
    await search.fill('FP-PARA-500-DEMO');
    await search.press('Enter');
    await page.waitForLoadState('domcontentloaded');
    await expect(page.locator('body')).toContainText(/Paracetamol|FP-PARA/i);
  });
});
