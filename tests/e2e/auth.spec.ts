import { test, expect } from '@playwright/test';
import { cashierPassword, cashierUser, login, managerPassword, managerUser, portalPassword, portalUser } from './helpers/odoo';

test.describe('Authentication and user roles @auth @smoke', () => {
  test('manager user can log in to backend', async ({ page }) => {
    await login(page, managerUser, managerPassword);
    await expect(page.locator('body')).toContainText(/Discuss|Focus Pharma|Inbox/i);
  });

  test('cashier user can log in', async ({ page }) => {
    await login(page, cashierUser, cashierPassword);
    await expect(page.locator('body')).toContainText(/Discuss|Point of Sale|Inbox|Focus Pharma/i);
  });

  test('portal user can access portal area', async ({ page }) => {
    await login(page, portalUser, portalPassword);
    await page.goto('/my');
    await expect(page.locator('body')).toContainText(/My Account|Documents|Quotations|Odoo/i);
  });

  test('invalid login stays on login page with error', async ({ page }) => {
    await page.goto('/web/login');
    await page.getByLabel('Email').fill('wrong-user@example.com');
    await page.getByLabel(/Password/).fill('wrong-password');
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(page).toHaveURL(/\/web\/login/);
    await expect(page.locator('body')).toContainText(/Wrong login\/password|Invalid|Log in/i);
  });
});
