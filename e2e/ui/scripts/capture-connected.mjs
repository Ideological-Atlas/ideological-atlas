import { chromium } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../../../', import.meta.url));
const binary = JSON.parse(readFileSync(`${root}content/fixtures/03_axes.json`, 'utf8'))
  .find(row => row.pk === 35 && row.model === 'ideology.ideologyaxis').fields.uuid.replaceAll('-', '');
const browser = await chromium.launch({ channel: 'chrome' });
try {
  for (const width of [320, 375, 390, 414, 768, 1440]) {
    const page = await browser.newPage({ viewport: { width, height: 960 }, colorScheme: 'dark', reducedMotion: 'reduce' });
    await page.addInitScript(uuid => {
      localStorage.setItem('theme', 'dark');
      localStorage.setItem('atlas-storage', JSON.stringify({ state: { answers: {
        [uuid]: { value: -30, margin_left: 15, margin_right: 15, is_indifferent: false },
      }, conditionerAnswers: {} }, version: 0 }));
    }, binary);
    await page.goto(`${process.env.E2E_BASE_URL || 'http://localhost:3000'}/es/atlas/discovery`);
    await page.getByTestId('affinity-card').first().waitFor();
    for (const img of await page.locator('main img').all()) {
      await img.scrollIntoViewIfNeeded();
      await img.evaluate(element => element.decode());
    }
    await page.evaluate(() => scrollTo(0, 0));
    await page.screenshot({ path: `${root}docs/connected-atlas-validation/discovery-es-dark-${width}.png`, fullPage: true });
    console.log({ width, overflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), images: await page.locator('main img').count() });
    await page.close();
  }
  const decisions = JSON.parse(readFileSync(`${root}content/editorial/illustration-decisions.json`, 'utf8'));
  const catalogue = JSON.parse(readFileSync(`${root}content/fixtures/13_connected_catalogue.json`, 'utf8'));
  const motifs = new Map(decisions.map(row => [row.motif, row]));
  const plates = [...motifs.entries()].map(([motif, row]) => {
    const entity = catalogue.entities.find(item => item.uuid === row.entity_uuid);
    const file = entity.media.path.replace('Connected/', '');
    const svg = readFileSync(`${root}content/fixtures/connected-media/${file}`).toString('base64');
    return `<figure><img src="data:image/svg+xml;base64,${svg}"><figcaption>${motif}</figcaption></figure>`;
  }).join('');
  const page = await browser.newPage({ viewport: { width: 1200, height: 960 } });
  await page.setContent(`<style>body{margin:24px;background:#101827;color:white;font:16px sans-serif;display:grid;grid-template-columns:repeat(3,1fr);gap:16px}figure{margin:0}img{width:100%;display:block}figcaption{padding:8px}</style>${plates}`);
  await page.locator('img').evaluateAll(images => Promise.all(images.map(img => img.decode())));
  await page.screenshot({ path: `${root}docs/connected-atlas-validation/editorial-motifs.png`, fullPage: true });
} finally {
  await browser.close();
}
