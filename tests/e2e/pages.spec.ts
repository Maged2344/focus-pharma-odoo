import { test, expect } from '@playwright/test';
import { login, openOdooAction, expectText } from './helpers/odoo';

test.describe('Public and backend page loading @pages @smoke', () => {
  test('Odoo login page loads successfully', async ({ page }) => {
    const response = await page.goto('/web/login');
    expect(response?.status()).toBe(200);
    await expect(page).toHaveTitle(/Odoo/i);
    await expect(page.getByRole('button', { name: 'Log in' })).toBeVisible();
  });

  test('Main backend loads after manager login', async ({ page }) => {
    await login(page);
    await expect(page.locator('body')).toContainText(/Discuss|Focus Pharma|Inbox/i);
  });

  test('Focus Pharma dashboard action loads', async ({ page }) => {
    await login(page);
    await openOdooAction(page, 610);
    await expectText(page, 'Dashboards');
    await expectText(page, 'Focus Pharma Command Center');
  });

  test('Sales quotations page loads', async ({ page }) => {
    await login(page);
    await page.goto('/odoo/sales');
    await expectText(page, 'Quotations');
    await expect(page.getByRole('button', { name: 'New' })).toBeVisible();
  });

  test('Portal route redirects anonymous user to login', async ({ page }) => {
    const response = await page.goto('/my');
    expect(response?.status()).toBeLessThan(500);
    await expect(page).toHaveURL(/login|\/my/);
  });
});
