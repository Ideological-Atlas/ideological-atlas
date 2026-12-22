import { expect, test } from "@playwright/test";

const FIGURE = "81b2569c34a557b49aeb70f6790b15d8"; // Margaret Thatcher

test("an entity opened by uuid moves to its readable address and is in the HTML", async ({
  request,
}) => {
  const moved = await request.get(`/es/entities/${FIGURE}`, {
    maxRedirects: 0,
  });
  expect(moved.status()).toBe(308);
  expect(moved.headers().location).toContain("/es/entities/margaret-thatcher");

  const html = await (await request.get(`/es/entities/${FIGURE}`)).text();
  expect(html).toContain("<h1");
  expect(html).toContain('hrefLang="en"');
  expect(html).toContain("/en/entities/margaret-thatcher");
  expect(html).toContain('"@type":"Person"');
});

test("comparisons outside the curated list do not exist", async ({ page }) => {
  await page.goto("/es/compare");
  await page.getByRole("link", { name: "PSOE vs PP" }).click();
  await expect(
    page.getByRole("heading", { name: "En qué se diferencian" }),
  ).toBeVisible();
  const invented = await page.request.get("/es/compare/psoe-vs-hugo-chavez");
  expect(invented.status()).toBe(404);
});

test("unknown addresses answer 404 in the language of the visitor", async ({
  page,
}) => {
  for (const [path, title] of [
    ["/es/no/existe", "No encontramos esta página"],
    ["/en/entities/nobody-at-all", "We could not find this page"],
  ]) {
    const response = await page.goto(path);
    expect(response?.status()).toBe(404);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(title);
  }
});

test("sitemap and robots are complete", async ({ request }) => {
  const robots = await (await request.get("/robots.txt")).text();
  expect(robots).toContain("/sitemap.xml");
  const sitemap = await (await request.get("/sitemap.xml")).text();
  for (const path of [
    "/es/test-politico",
    "/en/political-test",
    "/es/compare/psoe-vs-pp",
    "/es/entities/margaret-thatcher",
  ]) {
    expect(sitemap).toContain(`${path}</loc>`);
  }
});

test("the encyclopedia keeps its filters in the address", async ({ page }) => {
  await page.goto("/es/encyclopedia?type=figura");
  const type = page.getByLabel("Tipo", { exact: true });
  await expect(type).toHaveValue("figura");
  await page.getByRole("button", { name: "Siguiente" }).click();
  await expect(page).toHaveURL(/type=figura&page=2/);
  await type.selectOption("regimen");
  await expect(page).toHaveURL(/type=regimen$/);
  await page.goBack();
  await expect(page).toHaveURL(/type=figura&page=2/);
  await expect(type).toHaveValue("figura");
});

test("changing the language keeps the page", async ({ page }) => {
  await page.goto("/es/encyclopedia?type=figura");
  await page.getByRole("link", { name: "English" }).click();
  await expect(page).toHaveURL(/\/en\/encyclopedia\?type=figura$/);
  await page.goto("/es/entities/comunismo");
  await page.getByRole("link", { name: "English" }).click();
  await expect(page).toHaveURL(/\/en\/entities\/communism$/);
});
