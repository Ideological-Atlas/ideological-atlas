import { expect, test } from '@playwright/test';
import { firstAxis, registerAndVerify } from '../helpers/api';
import { loginViaUi } from '../helpers/session';

test('the initial public HTML is visible without JavaScript and has no session cookie', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  for (const locale of ['es', 'en']) {
   for (const path of ['', '/about', '/features', '/contribute', '/legal/terms-of-use', '/legal/privacy-policy']) {
    const response = await page.goto(`${process.env.E2E_BASE_URL ?? 'http://localhost:3000'}/${locale}${path}`);
    await expect(page.locator('h1').first()).toBeVisible();
    await expect(page.getByRole('banner')).toBeVisible();
    expect(response?.headers()['set-cookie']).toBeUndefined();
    expect(response?.headers()['cache-control']).toMatch(/s-maxage=\d{4,}/);
  }
  }
  await context.close();
});

test('the atlas loads all structure with one request', async ({ page }) => {
  const requests: string[] = [];
  page.on('request', request => {
    if (request.url().includes('/api/structure/')) requests.push(request.url());
  });
  await page.goto('/es/atlas');
  await expect(page.locator('#atlas-sections')).toBeVisible();
  expect(requests).toHaveLength(1);
  expect(requests[0]).toContain('/api/structure/bootstrap/');
});

test('an authenticated reload restores the session before one structure and one personal read', async ({ page }) => {
  const credentials = await registerAndVerify('ui-reload');
  await loginViaUi(page, credentials.email, credentials.password);
  await page.goto('/es/atlas');
  await expect(page.locator('#atlas-sections')).toBeVisible();
  const reads: string[] = [];
  page.on('request', request => {
    if (request.url().includes('/api/structure/') || request.url().includes('/api/answers/me/')) reads.push(request.url());
  });
  await page.reload();
  await expect(page.locator('#atlas-sections')).toBeVisible();
  expect(reads.filter(url => url.includes('/api/structure/'))).toHaveLength(1);
  expect(reads.filter(url => url.includes('/api/answers/me/'))).toHaveLength(1);
});

test('anonymous discovery uses one catalogue-wide request and no saved snapshot', async ({ page }) => {
  const { axisUuid } = await firstAxis();
  await page.addInitScript(uuid => {
    localStorage.setItem('atlas-storage', JSON.stringify({ state: {
      answers: { [uuid]: { value: 40, margin_left: 10, margin_right: 10 } },
      conditionerAnswers: {}, tempCompletedAnswerUuid: null,
    }, version: 0 }));
  }, axisUuid);
  const requests: string[] = [];
  page.on('request', request => { if (request.url().includes('/api/')) requests.push(request.url()); });
  await page.goto('/es/atlas/discovery');
  await expect(page.getByTestId('affinity-card').first()).toBeVisible();
  expect(requests.filter(url => url.includes('/api/affinities/discovery/'))).toHaveLength(1);
  expect(requests.some(url => url.includes('/completed/generate/'))).toBeFalsy();
  expect(requests.some(url => url.includes('/api/ideologies/'))).toBeFalsy();

  await page.goto('/es/encyclopedia');
  await expect(page.getByRole('searchbox')).toBeVisible();
  const filtered = page.waitForResponse(response => response.url().includes('/api/entities/?') && response.url().includes('search=liberal') && response.ok());
  await page.getByRole('searchbox').fill('liberal');
  await filtered;
  expect(requests.some(url => url.includes('/api/ideologies/affinities/'))).toBeFalsy();
});

test('failed structure can be retried', async ({ page }) => {
  let attempts = 0;
  await page.route('**/api/structure/bootstrap/', async route => {
    attempts++;
    if (attempts === 1) await route.fulfill({ status: 503, contentType: 'application/json', body: '{"detail":"Temporary failure"}' });
    else await route.continue();
  });
  await page.goto('/es/atlas');
  await page.getByRole('button', { name: 'Reintentar' }).click();
  await expect(page.locator('#atlas-sections')).toBeVisible();
  expect(attempts).toBe(2);
});

// Next prefetches a redirected link again and again for as long as it is on screen.
for (const path of ['/es/register', '/es/forgot-password', '/es/atlas'])
  test(`the links of ${path} are not prefetched through a redirect`, async ({ page }) => {
    const redirected: string[] = [];
    page.on('response', response => {
      if (response.url().includes('_rsc=') && response.status() >= 300 && response.status() < 400)
        redirected.push(response.url());
    });
    await page.goto(path);
    await page.waitForTimeout(2_000);
    expect(redirected).toEqual([]);
  });
