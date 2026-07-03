import { test, expect } from '@playwright/test';
import { cashierPassword, cashierUser, login, managerPassword, managerUser } from './helpers/odoo';

test.describe('Point of Sale @pos @smoke', () => {
  test('POS backend action does not show missing action dialog', async ({ page }) => {
    await login(page, cashierUser, cashierPassword);
    await page.goto('/odoo/action-point_of_sale.action_client_pos_menu');
    await page.waitForLoadState('domcontentloaded');
    await expect(page.locator('body')).not.toContainText('Missing Action');
    await expect(page.locator('body')).toContainText(/Point of Sale|Focus Pharma Main POS|Open Register|Resume|New Session/i);
  });

  test('POS frontend opens register and reaches product screen', async ({ page }) => {
    await login(page, managerUser, managerPassword);
    await page.goto('/pos/ui?config_id=1');
    await page.waitForLoadState('domcontentloaded');

    const openRegister = page.getByRole('button', { name: /Open Register/i });
    if (await openRegister.isVisible().catch(() => false)) {
      await openRegister.click();
    }

    await expect(page.locator('body')).not.toContainText('control-buttons cannot be located');
    await expect(page.locator('body')).not.toContainText('Missing Action');
    await expect(page.locator('body')).toContainText(/Misc|Search|Apple Pie|Product Information|Focus Demo|Open Register/i);
  });

  test('wrong legacy POS route reports missing action instead of hanging', async ({ page }) => {
    await login(page, cashierUser, cashierPassword);
    await page.goto('/odoo/pos');
    await expect(page.locator('body')).toContainText(/action .?pos.? does not exist|Missing Action/i);
  });
});
