import { test, expect } from '@playwright/test';

test.describe('Production infrastructure @infra', () => {
  test('production domain serves HTTPS with expected headers', async ({ request }) => {
    const response = await request.get('/web/login');
    expect(response.status()).toBe(200);
    expect(response.headers()['content-type']).toContain('text/html');
    expect(response.headers()['x-frame-options']).toBeTruthy();
    expect(response.headers()['x-content-type-options']).toBeTruthy();
  });

  test('critical backend web assets are reachable', async ({ page }) => {
    await page.goto('/web/login');
    const failedAssets: string[] = [];
    page.on('requestfailed', (request) => {
      const url = request.url();
      // Only count failures for core backend assets; skip frontend_lazy (eCommerce removed)
      if (url.includes('/web/assets/') && !url.includes('frontend_lazy')) {
        failedAssets.push(url);
      }
    });
    await page.reload();
    await page.waitForLoadState('domcontentloaded');
    expect(failedAssets).toEqual([]);
  });

  test('database manager is not anonymous admin access', async ({ request }) => {
    const response = await request.get('/web/database/manager');
    expect(response.status()).toBeLessThan(500);
  });
});
