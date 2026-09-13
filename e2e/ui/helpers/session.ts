import type { Page } from '@playwright/test';

export async function loginViaUi(page: Page, email: string, password: string): Promise<void> {
  await page.goto('/es/login');
  await page.locator('#username').fill(email);
  await page.locator('#password').fill(password);
  await page.getByRole('button', { name: 'Iniciar Sesión' }).click();
  await page.waitForURL(/\/es\//, { timeout: 20_000 });
}
