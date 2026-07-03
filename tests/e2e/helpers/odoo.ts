import { expect, type Page } from '@playwright/test';

export const managerUser = process.env.ODOO_MANAGER_USER || 'manager.policy@pharma.cloud-stacks.com';
export const managerPassword = process.env.ODOO_MANAGER_PASSWORD || 'ManagerRole@2026!';
export const cashierUser = process.env.ODOO_CASHIER_USER || 'cashier.policy@pharma.cloud-stacks.com';
export const cashierPassword = process.env.ODOO_CASHIER_PASSWORD || 'CashierRole@2026!';
export const portalUser = process.env.ODOO_PORTAL_USER || 'portal.policy@pharma.cloud-stacks.com';
export const portalPassword = process.env.ODOO_PORTAL_PASSWORD || 'PortalRole@2026!';

export async function login(page: Page, loginName = managerUser, password = managerPassword) {
  await page.goto('/web/login');
  await page.getByLabel('Email').fill(loginName);
  await page.getByLabel(/Password/).fill(password);
  await page.getByRole('button', { name: 'Log in' }).click();
  await page.waitForLoadState('domcontentloaded');
  await expect(page).not.toHaveURL(/\/web\/login/);
}

export async function openOdooAction(page: Page, actionId: number | string) {
  await page.goto(`/odoo/action-${actionId}`);
  await page.waitForLoadState('domcontentloaded');
}

export async function searchOdooList(page: Page, query: string) {
  const searchBox = page.locator('input.o_searchview_input, .o_searchview input').last();
  await searchBox.waitFor({ state: 'visible' });
  await searchBox.fill(query);
  await searchBox.press('Enter');
  await page.waitForLoadState('domcontentloaded');
}

export async function expectText(page: Page, text: string | RegExp) {
  await expect(page.getByText(text).first()).toBeVisible();
}

export async function closeOdooDialogIfPresent(page: Page) {
  const closeButton = page.getByRole('button', { name: /^Close$/ }).last();
  if (await closeButton.isVisible().catch(() => false)) {
    await closeButton.click();
  }
}
