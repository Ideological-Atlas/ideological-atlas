import { expect, test } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { api, registerAndVerify } from '../helpers/api';
import { loginViaUi } from '../helpers/session';

const catalogue = JSON.parse(readFileSync('../../content/fixtures/13_connected_catalogue.json', 'utf8'));
const profile = catalogue.profiles.find((p: { name_es: string }) => p.name_es === 'Principios de Locke');
const axes = JSON.parse(readFileSync('../../content/fixtures/03_axes.json', 'utf8'));
const binary = axes.find((row: { pk: number; model: string }) => row.pk === 35 && row.model === 'ideology.ideologyaxis').fields.uuid.replaceAll('-', '');
const other = profile.positions.find((p: { axis_uuid: string }) => p.axis_uuid !== binary).axis_uuid;

for (const locale of ['es', 'en']) {
  test(`combined comparison workspace ${locale}`, async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto(`/${locale}/profiles/${profile.uuid}`);
    const sidebar = page.getByTestId('comparison-sidebar');
    await expect(sidebar).toBeVisible();
    const card = page.getByTestId('comparison-axis').first();
    await expect(card).toBeVisible();
    const side = await sidebar.boundingBox();
    const axis = await card.boundingBox();
    expect(side!.x + side!.width).toBeLessThan(axis!.x);
    expect(axis!.y).toBeLessThan(700);
    const levels = page.getByRole('navigation', { name: locale === 'es' ? 'Nivel de comparación' : 'Comparison level' });
    await expect(levels.getByRole('button')).toHaveCount(4);
    await expect(card.getByRole('checkbox', { name: locale === 'es' ? 'Marcar como indiferente' : 'Mark indifferent', exact: true })).toBeVisible();
    await sidebar.getByRole('button', { name: locale === 'es' ? 'Leer artículo completo' : 'Read full article' }).click();
    const drawer = page.getByRole('dialog');
    await expect(drawer).toBeVisible();
    for (const name of locale === 'es' ? ['A favor', 'Neutral', 'En contra'] : ['Supporter', 'Neutral', 'Detractor']) {
      await drawer.getByRole('tab', { name, exact: true }).click();
      await expect(drawer.getByRole('tabpanel')).not.toBeEmpty();
    }
    await page.keyboard.press('Escape');
    await expect(drawer).toHaveCount(0);
    await page.screenshot({ path: `/tmp/atlas-restored-comparison-${locale}-1440.png`, fullPage: true });
    expect(errors).toEqual([]);
  });
}

test('editing the combined atlas preserves other levels and the editorial profile', async ({ page, request }) => {
  await page.addInitScript(({ binary, other }) => {
    localStorage.setItem('theme', 'dark');
    localStorage.setItem('atlas-storage', JSON.stringify({ state: { answers: {
      [binary]: { value: -58, margin_left: 25, margin_right: 25, is_indifferent: false },
      [other]: { value: 33, margin_left: 5, margin_right: 5, is_indifferent: false },
    }, conditionerAnswers: {} }, version: 0 }));
  }, { binary, other });
  const url = `${process.env.E2E_API_URL ?? 'http://localhost:3141'}/api/profiles/${profile.uuid}/`;
  const original = await (await request.get(url)).json();
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(`/es/profiles/${profile.uuid}`);
  const card = page.getByTestId('comparison-axis').first();
  const target = card.getByTestId('axis-diagram');
  await expect(target).toBeVisible();
  const bounds = await target.boundingBox();
  const before = await page.evaluate(() => localStorage.getItem('atlas-storage'));
  await target.click({ position: { x: bounds!.width * .25, y: 35 } });
  expect(await page.evaluate(() => localStorage.getItem('atlas-storage'))).toBe(before);
  const hitbox = card.locator('.touch-none');
  await expect(hitbox).toBeVisible();
  const track = await hitbox.boundingBox();
  await page.mouse.move(track!.x + track!.width * .21, track!.y + 16);
  await page.mouse.down();
  await page.mouse.move(track!.x + track!.width * .55, track!.y + 16, { steps: 8 });
  await page.mouse.up();
  await expect.poll(() => page.evaluate(uuid => JSON.parse(localStorage.getItem('atlas-storage')!).state.answers[uuid].value, binary)).not.toBe(-58);
  expect(await page.evaluate(uuid => JSON.parse(localStorage.getItem('atlas-storage')!).state.answers[uuid].value, other)).toBe(33);
  await expect(page.locator('#atlas-header-content')).toContainText('% Afinidad');
  await page.screenshot({ path: '/tmp/atlas-restored-comparison-es-dark-1440.png', fullPage: true });
  await expect(card.getByRole('checkbox', { name: 'Marcar como indiferente', exact: true })).toBeEnabled();
  await card.getByRole('checkbox', { name: 'Marcar como indiferente', exact: true }).click();
  await expect.poll(() => page.evaluate(uuid => JSON.parse(localStorage.getItem('atlas-storage')!).state.answers[uuid].is_indifferent, binary)).toBe(true);
  expect(await (await request.get(url)).json()).toEqual(original);
  await page.screenshot({ path: '/tmp/atlas-restored-comparison-indifferent.png', fullPage: true });
});

test('authenticated comparison saves only personal answers and reports a failed save', async ({ page }) => {
  const credentials = await registerAndVerify('combined-comparison');
  await api(`/api/answers/axis/${binary}/`, { method: 'POST', token: credentials.token, body: { value: -50, margin_left: 15, margin_right: 15 } });
  await loginViaUi(page, credentials.email, credentials.password);
  await page.goto(`/es/profiles/${profile.uuid}`);
  const indifferent = page.getByRole('checkbox', { name: 'Marcar como indiferente', exact: true }).first();
  await expect(indifferent).toBeEnabled();
  const save = page.waitForResponse(response => response.url().includes('/api/answers/bulk/') && response.request().method() === 'PUT');
  await indifferent.click();
  expect((await save).ok()).toBeTruthy();
  await page.reload();
  await expect(page.getByTestId('comparison-axis').first()).toContainText('Indiferente');
  await page.route(`**/api/answers/axis/${binary}/delete/`, route => route.fulfill({ status: 503, contentType: 'application/json', body: '{"detail":"Test failure"}' }));
  await page.getByRole('checkbox', { name: 'Marcar como indiferente', exact: true }).first().click();
  await expect(page.getByTestId('comparison-workspace').getByRole('alert').filter({ hasText: 'No se ha podido guardar' })).toBeVisible();
});

test('context and section navigation remain part of the combined questionnaire', async ({ page }) => {
  await page.goto(`/es/profiles/${profile.uuid}`);
  const levels = page.getByRole('navigation', { name: 'Nivel de comparación' });
  await levels.getByRole('button').nth(3).click();
  await expect(page.locator('#atlas-first-conditioner')).toContainText('Contexto Nacional');
  await page.locator('#atlas-first-conditioner').getByRole('button').first().click();
  await page.getByText('España', { exact: true }).click();
  await expect.poll(() => page.evaluate(() => JSON.parse(localStorage.getItem('atlas-storage')!).state.conditionerAnswers.ea9aae1e9fe942c187627ceb02673b94)).toBe('España');
  await page.getByRole('button', { name: /^Siguiente Sección/ }).click();
  await expect(page.getByTestId('comparison-axis').first()).toBeVisible();
  await expect(page.locator('#atlas-first-conditioner')).toHaveCount(0);
});

for (const width of [320, 375, 414, 768]) {
  test(`comparison workspace fits ${width}px in both themes`, async ({ page }) => {
    await page.setViewportSize({ width, height: 960 });
    await page.goto(`/es/profiles/${profile.uuid}`);
    await expect(page.getByTestId('comparison-axis').first()).toBeVisible();
    for (const theme of ['light', 'dark']) {
      await page.evaluate(value => document.documentElement.classList.toggle('dark', value === 'dark'), theme);
      await expect(page.getByTestId('comparison-axis').first().locator(':scope > div')).toHaveCSS('background-color', theme === 'dark' ? 'rgb(15, 23, 42)' : 'rgb(255, 255, 255)');
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
      await page.getByTestId('comparison-axis').first().scrollIntoViewIfNeeded();
      await page.screenshot({ path: `/tmp/atlas-restored-${width}-${theme}.png` });
    }
  });
}
