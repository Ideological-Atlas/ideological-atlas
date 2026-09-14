import { expect, test } from '@playwright/test';
import { api, firstAxis, registerAndVerify } from '../helpers/api';
import { loginViaUi } from '../helpers/session';

test('the initial public HTML is visible without JavaScript and has no session cookie', async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  const page = await context.newPage();
  for (const locale of ['es', 'en']) {
   for (const path of ['', '/about', '/features', '/contribute', '/legal/terms-of-use', '/legal/privacy-policy']) {
    const response = await page.goto(`${process.env.E2E_BASE_URL ?? 'http://localhost:3000'}/${locale}${path}`);
    await expect(page.locator('h1').first()).toBeVisible();
    await expect(page.locator('header')).toBeVisible();
    expect(response?.headers()['set-cookie']).toBeUndefined();
    expect(response?.headers()['cache-control']).toContain('s-maxage=60');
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

test('anonymous results use batches, reuse them across views and never create a snapshot', async ({ page }) => {
  const { axisUuid } = await firstAxis();
  const catalog = await api<{ count: number }>('/api/ideologies/?limit=100');
  await page.addInitScript(uuid => {
    localStorage.setItem('atlas-storage', JSON.stringify({ state: {
      answers: { [uuid]: { value: 40, margin_left: 10, margin_right: 10 } },
      conditionerAnswers: {}, tempCompletedAnswerUuid: null,
    }, version: 0 }));
  }, axisUuid);
  const requests: string[] = [];
  const responses: number[] = [];
  page.on('request', request => { if (request.url().includes('/api/')) requests.push(request.url()); });
  page.on('response', response => {
    if (response.url().includes('/api/ideologies/affinities/')) responses.push(response.status());
  });
  await page.goto('/es/encyclopedia');
  await expect.poll(() => responses.length).toBe(Math.ceil(catalog.count / 25));
  expect(responses.every(code => code === 200)).toBeTruthy();
  expect(requests.some(url => url.includes('/completed/generate/'))).toBeFalsy();
  expect(requests.some(url => /\/ideologies\/[^/]+\/affinity\//.test(url))).toBeFalsy();
  const requestsBeforeSearch = requests.length;
  await page.getByPlaceholder(/buscar|search/i).fill('liberal');
  await page.waitForTimeout(300);
  expect(requests).toHaveLength(requestsBeforeSearch);
  await page.locator('header a[href="/es"]').first().click();
  await page.locator('header a[href="/es/encyclopedia"]').first().click();
  await expect(page.locator('h1').first()).toContainText('Enciclopedia');
  expect(responses).toHaveLength(Math.ceil(catalog.count / 25));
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
