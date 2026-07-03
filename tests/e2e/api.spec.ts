import { test, expect } from '@playwright/test';

test.describe('HTTP and API health @api @smoke', () => {
  test('login route returns 200', async ({ request }) => {
    const response = await request.get('/web/login');
    expect(response.status()).toBe(200);
    await expect(response).toBeOK();
  });

  test('POS frontend route returns a successful page', async ({ request }) => {
    const response = await request.get('/pos/ui?config_id=1');
    expect(response.status()).toBeLessThan(500);
  });

  test('shop route stays disabled after rollback', async ({ request }) => {
    const response = await request.get('/shop');
    expect([404, 303, 301, 302]).toContain(response.status());
  });

  test('websocket route is proxied without nginx 404', async ({ request }) => {
    const response = await request.get('/websocket');
    expect(response.status()).not.toBe(404);
  });
});
