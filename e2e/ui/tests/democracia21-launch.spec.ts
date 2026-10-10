import { expect, test } from '@playwright/test';

const additions = [
  { entity: 'a07bd7e910415907ac92cec3e8019afd', profile: 'cec539bbf6ee5429832f1041eb54bf6f', name: 'Democracia 21' },
  { entity: 'd232b3884ac0501391e9ebd7159cd5b4', profile: '2785014be9e35278b70042545b22686c', name: 'Miriam González Durántez' },
];

for (const locale of ['es', 'en']) {
  for (const width of [390, 1440]) {
    test(`Democracia 21 launch ${locale} ${width}: search, sources and all comparison levels`, async ({ page }) => {
      test.setTimeout(180_000);
      const errors: string[] = [];
      page.on('pageerror', error => errors.push(error.message));
      page.on('response', response => {
        if (response.url().includes('/api/') && response.status() >= 500) {
          errors.push(`${response.status()} ${response.url()}`);
        }
      });
      await page.setViewportSize({ width, height: 960 });
      await page.emulateMedia({ reducedMotion: 'reduce' });
      await page.goto(`/${locale}/encyclopedia`, { waitUntil: 'domcontentloaded' });
      for (const addition of additions) {
        await expect(page.locator('main article').first()).toBeVisible({ timeout: 45_000 });
        await page.getByRole('searchbox').fill(addition.name);
        await expect(page.getByRole('heading', { name: addition.name, exact: true })).toBeVisible({ timeout: 45_000 });
        await page.goto(`/${locale}/entities/${addition.entity}`, { waitUntil: 'domcontentloaded' });
        await expect(page.getByRole('heading', { name: addition.name, exact: true })).toBeVisible({ timeout: 45_000 });
        await expect(page.locator('#sources a[href*="youtube.com/watch"]')).not.toHaveCount(0);
        const asset = page.locator('article img').first();
        await expect(asset).toBeVisible();
        await expect.poll(() => asset.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0)).toBeTruthy();
        await page.screenshot({ path: `/tmp/democracia21-${addition.entity}-${locale}-${width}.png` });
        await page.locator(`a[href="/${locale}/profiles/${addition.profile}"]`).click();
        await expect(page.getByTestId('comparison-workspace')).toBeVisible({ timeout: 45_000 });
        const levels = page.getByRole('navigation', { name: locale === 'es' ? 'Nivel de comparación' : 'Comparison level' });
        await expect(levels.getByRole('button')).toHaveCount(4);
        for (let level = 0; level < 4; level += 1) {
          await levels.getByRole('button').nth(level).click();
          await expect(page.getByTestId('comparison-workspace')).toBeVisible();
          await expect(levels.getByRole('button').nth(level)).toHaveClass(/border-primary/);
        }
        await expect(page.locator('#sources a[href*="youtube.com/watch"]')).not.toHaveCount(0);
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
        await page.goto(`/${locale}/encyclopedia`, { waitUntil: 'domcontentloaded' });
      }
      expect(errors).toEqual([]);
    });
  }
}
