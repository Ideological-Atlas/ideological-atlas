import { expect, test } from '@playwright/test';

import { firstIdeology } from '../helpers/api';

const PUBLIC_PAGES = [
  { path: '/es', heading: /ideológica/i },
  { path: '/es/about', heading: /./ },
  { path: '/es/features', heading: /./ },
  { path: '/es/contribute', heading: /./ },
  { path: '/es/encyclopedia', heading: /Enciclopedia/i },
  { path: '/es/legal/privacy-policy', heading: /./ },
  { path: '/es/legal/terms-of-use', heading: /./ },
];

test.describe('Public pages', () => {
  for (const { path, heading } of PUBLIC_PAGES) {
    test(`${path} loads without errors`, async ({ page }) => {
      const errors: string[] = [];
      page.on('pageerror', error => errors.push(error.message));

      const response = await page.goto(path);

      expect(response?.status()).toBeLessThan(400);
      await expect(page.locator('h1').first()).toBeVisible();
      await expect(page.locator('h1').first()).toContainText(heading);
      expect(errors).toEqual([]);
    });
  }

  test('english locale serves the same content', async ({ page }) => {
    await page.goto('/en/encyclopedia');
    await expect(page.locator('h1').first()).toContainText(/Encyclopedia/i);
  });

  test('the encyclopedia shows an ideology detail', async ({ page }) => {
    const ideology = await firstIdeology();

    await page.goto(`/es/encyclopedia/${ideology.uuid}/definitions`);

    await expect(page.locator('h1').first()).toBeVisible();
    await expect(page.locator('body')).toContainText(ideology.name, { timeout: 30_000 });
  });

  test('the public atlas opens the discovery view', async ({ page }) => {
    const response = await page.goto('/es/atlas');

    expect(response?.status()).toBeLessThan(400);
    await expect(page.locator('body')).toContainText(/Atlas Ideológico/i);
  });
});
