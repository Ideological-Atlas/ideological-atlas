import { expect, test } from '@playwright/test';

import { registerAndVerify, uniqueEmail, waitForEmailToken } from '../helpers/api';

test.describe('Authentication', () => {
  test('register, verify by email and log in', async ({ page }) => {
    const email = uniqueEmail('ui-register');
    const password = 'Sup3rSecret!';

    await page.goto('/es/register');
    await page.locator('#email').fill(email);
    await page.locator('#password').fill(password);
    await page.locator('#confirmPassword').fill(password);
    await page.getByRole('button', { name: 'Registrarse' }).click();

    await page.waitForURL(/\/es\//, { timeout: 20_000 });

    const verificationToken = await waitForEmailToken(email, '/verify/');
    await page.goto(`/es/verify/${verificationToken}`);
    await expect(page.locator('body')).toContainText(/verific/i, { timeout: 20_000 });

    await page.goto('/es/login');
    await page.locator('#username').fill(email);
    await page.locator('#password').fill(password);
    await page.getByRole('button', { name: 'Iniciar Sesión' }).click();

    await page.waitForURL(/\/es\/(atlas|welcome)/, { timeout: 20_000 });
    await expect(page.locator('body')).toContainText(/atlas/i);
  });

  test('wrong credentials show an alert', async ({ page }) => {
    await page.goto('/es/login');
    await page.locator('#username').fill('nadie@example.com');
    await page.locator('#password').fill('WrongPassword1!');
    await page.getByRole('button', { name: 'Iniciar Sesión' }).click();

    await expect(page.locator('[role="alert"], .text-destructive').first()).toBeVisible({
      timeout: 20_000,
    });
  });

  test('reset the password with the link from the email', async ({ page }) => {
    const { email } = await registerAndVerify('ui-reset');

    await page.goto('/es/forgot-password');
    await page.locator('#email').fill(email);
    await page.getByRole('button').first().click();

    const resetToken = await waitForEmailToken(email, '/reset-password/');
    await page.goto(`/es/reset-password/${resetToken}`);

    const passwordInputs = page.locator('input[type="password"]');
    await passwordInputs.nth(0).fill('BrandNewPass9!');
    if ((await passwordInputs.count()) > 1) {
      await passwordInputs.nth(1).fill('BrandNewPass9!');
    }
    await page.getByRole('button').first().click();

    await page.goto('/es/login');
    await page.locator('#username').fill(email);
    await page.locator('#password').fill('BrandNewPass9!');
    await page.getByRole('button', { name: 'Iniciar Sesión' }).click();

    await page.waitForURL(/\/es\/(atlas|welcome)/, { timeout: 20_000 });
  });
});
