import type { Page } from '@playwright/test';

export async function loginViaUi(page: Page, email: string, password: string): Promise<void> {
  await page.goto('/es/login');
  await page.locator('#username').fill(email);
  await page.locator('#password').fill(password);
  await page.locator('button[type="submit"]').click();
  await page.waitForURL(url => !url.pathname.startsWith('/es/login'), { timeout: 20_000 });
}
