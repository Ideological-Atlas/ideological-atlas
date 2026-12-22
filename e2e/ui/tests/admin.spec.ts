import { expect, test } from '@playwright/test';
import { execFileSync } from 'node:child_process';

import { loginViaUi } from '../helpers/session';

const ADMIN_EMAIL = process.env.E2E_ADMIN_EMAIL ?? 'admin@ideologicalatlas.com';
const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD ?? 'adminadmin';

test.describe('Admin panel', () => {
  for (const locale of ['es', 'en']) {
    test(`coverage and private fixture export ${locale}`, async ({ page }) => {
      await loginViaUi(page, ADMIN_EMAIL, ADMIN_PASSWORD);
      await page.goto(`/${locale}/admin/connected`);
      const coverageResponse = page.waitForResponse(r =>
        r.url().includes('/connected/coverage') && r.status() !== 308,
      );
      await page.getByRole('button', {
        name: locale === 'es' ? 'Cobertura editorial por nivel' : 'Editorial coverage by level',
      }).click();
      const response = await coverageResponse;
      expect(response.request().headers()['accept-language']).toBe(locale);
      expect(response.headers()['cache-control']).toBe('private, no-store');
      const report = await response.json();
      expect(report.total_cells).toBe(20);
      await expect(page.getByRole('table').locator('tbody tr')).toHaveCount(20);
      await expect(page.getByRole('caption')).toContainText(`${report.passed_cells}/20`);
      const exported = await page.request.get('/api/admin/connected/export/');
      // A catalogue over the response limit is refused with an explanation, not truncated.
      expect([200, 400]).toContain(exported.status());
      if (exported.ok()) {
        expect(exported.headers()['cache-control']).toBe('private, no-store');
        expect(exported.headers()['content-disposition']).toContain('13_connected_catalogue.json');
        const catalogue = await exported.json();
        expect(Object.keys(catalogue).sort()).toEqual(['entities', 'profiles', 'relations', 'sources']);
        expect(catalogue.entities.length).toBeGreaterThan(300);
        expect(catalogue.profiles.length).toBeGreaterThan(0);
        expect(JSON.stringify(catalogue)).not.toContain(ADMIN_EMAIL);
      } else {
        expect((await exported.json()).message).toContain('export-production');
      }
      await page.context().clearCookies();
      expect((await page.request.get('/api/admin/connected/export/')).status()).toBe(401);
    });
  }

  test('connected editor saves a sourced profile and rejects an unknown source', async ({ page, request }) => {
    const response = await request.get(`${process.env.E2E_API_URL ?? 'http://localhost:3141'}/api/profiles/`);
    const results = await response.json();
    const profile = results.find((row: { scope: string }) => row.scope === 'general');
    await loginViaUi(page, ADMIN_EMAIL, ADMIN_PASSWORD);
    await page.goto('/es/admin/connected');
    await expect(page.locator('h1')).toHaveText('Edición del atlas conectado');
    await page.getByRole('button', { name: 'Perfiles', exact: true }).click();
    await page.getByRole('button', { name: `${profile.name_es} Publicado`, exact: true }).click();
    await expect(page.getByLabel('Versión editorial', { exact: true })).toHaveValue(profile.editorial_version);
    await expect(page.getByText('Posiciones documentadas', { exact: true })).toBeVisible();
    // Published content is reviewed before it is saved, and saving needs a change.
    const dialog = page.getByRole('dialog');
    const note = page.getByRole('textbox', { name: 'Interpretación (ES)', exact: true });
    const interpretation = await note.inputValue();
    for (const text of [`${interpretation} (E2E)`, interpretation]) {
      await note.fill(text);
      await page.getByRole('button', { name: 'Revisar cambios', exact: true }).click();
      await dialog.getByRole('button', { name: 'Guardar', exact: true }).click();
      await expect(page.getByRole('status').filter({ hasText: 'Guardado' })).toBeVisible();
    }
    // Upload a test image without attaching it to the published profile, then remove only
    // that newly created object. Existing profile media and user accounts are untouched.
    await page.getByText('Autoría y licencia de la imagen', { exact: true }).click();
    await page.getByRole('button', { name: 'Añadir imagen', exact: true }).click();
    const uploaded = page.waitForResponse(r => r.url().includes('/connected/media/upload') && (r.ok() || r.status() >= 400));
    await page.getByLabel(/Subir original/).setInputFiles('../../frontend/public/favicon-32.png');
    const uploadResponse = await uploaded;
    expect(uploadResponse.ok()).toBeTruthy();
    const media = await uploadResponse.json();
    try {
      await expect(page.getByLabel('Ruta', { exact: true })).toHaveValue(media.path);
      await expect(page.getByLabel('Ruta del original', { exact: true })).toHaveValue(media.original_path);
    } finally {
      execFileSync('docker', ['exec', '-i', 'ideological_atlas_backend', 'uv', 'run', 'python', '-c',
        'import json,sys,re,boto3\nfrom app.core.config import settings\np=json.load(sys.stdin)\nassert re.fullmatch(r"Connected/[a-f0-9]{32}-original\\.png",p["path"])\nboto3.client("s3",region_name=settings.aws_region).delete_object(Bucket=settings.media_bucket,Key=p["path"])'],
        { input: JSON.stringify(media), stdio: ['pipe', 'pipe', 'pipe'] });
    }
    // Discard the unsaved media draft before the reference-validation test.
    await page.getByRole('button', { name: `${profile.name_es} Publicado`, exact: true }).click();
    // The record is read again and replaces the form.
    const reopened = page.waitForResponse(r => r.url().includes(`/connected/profiles/${profile.uuid}`));
    await dialog.getByRole('button', { name: 'Descartar cambios' }).click();
    await reopened;
    await expect(page.getByRole('button', { name: 'Quitar imagen' })).toHaveCount(0);
    await page.getByText('Contenido editorial (JSON)', { exact: true }).click();
    const jsonField = page.getByLabel('Contenido editorial (JSON)', { exact: true });
    const original = JSON.parse(await jsonField.inputValue());
    await jsonField.fill(JSON.stringify({ ...original, source_ids: ['missing-test-source'] }));
    await page.getByRole('button', { name: 'Revisar cambios', exact: true }).click();
    await dialog.getByRole('button', { name: 'Guardar', exact: true }).click();
    await expect(page.getByRole('alert').filter({ hasText: 'Unknown source' })).toBeVisible();
  });

  test('a superuser manages content and sees the audit trail', async ({ page }) => {
    const tagName = `E2E-${Math.random().toString(36).slice(2, 8)}`;

    await loginViaUi(page, ADMIN_EMAIL, ADMIN_PASSWORD);
    await page.goto('/es/admin');

    await expect(page.locator('h1')).toContainText('Panel de administración', { timeout: 20_000 });
    await page.getByRole('link', { name: /^Etiquetas/ }).click();

    await expect(page.locator('h1')).toHaveText('Etiquetas', { timeout: 20_000 });
    await page.getByRole('button', { name: 'Añadir' }).click();
    await page.getByLabel('Nombre (ES)').fill(tagName);
    await page.getByRole('button', { name: 'Crear' }).click();

    const row = page.getByRole('row', { name: new RegExp(tagName) });
    await expect(row).toBeVisible({ timeout: 20_000 });

    await row.getByRole('button', { name: `Borrar ${tagName}` }).click();
    await page.getByRole('dialog').getByRole('button', { name: 'Borrar', exact: true }).click();
    await expect(page.getByRole('row', { name: new RegExp(tagName) })).toHaveCount(0, {
      timeout: 20_000,
    });

    await page.getByRole('link', { name: 'Historial' }).click();
    await expect(page.getByRole('listitem').filter({ hasText: 'Borrado' }).first()).toBeVisible({ timeout: 20_000 });
  });

  test('a regular user cannot open the panel', async ({ page }) => {
    await page.context().clearCookies();
    await page.goto('/es/admin');

    await expect(page).toHaveURL(/\/es\/(login|atlas)/, { timeout: 20_000 });
  });
});
