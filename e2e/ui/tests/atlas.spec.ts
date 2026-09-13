import { expect, test } from '@playwright/test';

import { api, firstAxis, firstIdeologyUuid, registerAndVerify } from '../helpers/api';
import { loginViaUi } from '../helpers/session';

test.describe('Atlas and affinity', () => {
  test('the authenticated atlas renders the test structure', async ({ page }) => {
    const credentials = await registerAndVerify('ui-atlas');
    await loginViaUi(page, credentials.email, credentials.password);

    await page.goto('/es/atlas');

    await expect(page.locator('body')).toContainText(/Atlas Ideológico/i, { timeout: 20_000 });
  });

  test('saved answers are reflected in the affinity with an ideology', async ({ page }) => {
    const credentials = await registerAndVerify('ui-affinity');
    const { axisUuid } = await firstAxis();
    const ideologyUuid = await firstIdeologyUuid();

    await api(`/api/answers/axis/${axisUuid}/`, {
      method: 'POST',
      token: credentials.token,
      body: { value: 80, margin_left: 0, margin_right: 0 },
    });

    await loginViaUi(page, credentials.email, credentials.password);
    await page.goto(`/es/encyclopedia/${ideologyUuid}/definitions`);

    await expect(page.locator('body')).toContainText(/%/, { timeout: 20_000 });
  });

  test('the profile shows the verified account', async ({ page }) => {
    const credentials = await registerAndVerify('ui-profile');
    await loginViaUi(page, credentials.email, credentials.password);

    await page.goto('/es/profile');

    await expect(page).toHaveURL(/\/es\/profile/);
    await expect(page.locator('body')).toContainText('Ajustes del perfil', { timeout: 20_000 });
    await expect(page.locator('body')).toContainText('Correo Electrónico');
  });

  test('an anonymous visitor is redirected from the profile to the login', async ({ page }) => {
    await page.goto('/es/profile');

    await expect(page).toHaveURL(/\/es\/login/, { timeout: 20_000 });
  });
});
