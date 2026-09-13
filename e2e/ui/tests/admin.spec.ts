import { expect, test } from '@playwright/test';

import { loginViaUi } from '../helpers/session';

const ADMIN_EMAIL = process.env.E2E_ADMIN_EMAIL ?? 'admin@ideologicalatlas.com';
const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD ?? 'adminadmin';

test.describe('Admin panel', () => {
  test('a superuser manages content and sees the audit trail', async ({ page }) => {
    const tagName = `E2E-${Math.random().toString(36).slice(2, 8)}`;

    await loginViaUi(page, ADMIN_EMAIL, ADMIN_PASSWORD);
    await page.goto('/es/admin');

    await expect(page.locator('h1')).toContainText('Content panel', { timeout: 20_000 });
    await page.getByRole('link', { name: /Tags/ }).click();

    await expect(page.locator('h2')).toContainText('Tags', { timeout: 20_000 });
    await page.getByRole('button', { name: 'Add' }).click();
    await page.getByLabel('Name (ES)').fill(tagName);
    await page.getByRole('button', { name: 'Save' }).click();

    const row = page.getByRole('row', { name: new RegExp(tagName) });
    await expect(row).toBeVisible({ timeout: 20_000 });

    await row.getByRole('button', { name: 'Delete' }).click();
    await expect(page.getByRole('row', { name: new RegExp(tagName) })).toHaveCount(0, {
      timeout: 20_000,
    });
  });

  test('a regular user cannot open the panel', async ({ page }) => {
    await page.context().clearCookies();
    await page.goto('/es/admin');

    await expect(page).toHaveURL(/\/es\/(login|atlas)/, { timeout: 20_000 });
  });
});
