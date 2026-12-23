import { expect, test } from "@playwright/test";

const axes = ["Uno", "Dos", "Tres"].map((name, index) => ({
  uuid: `0000000000000000000000000000000${index + 1}`,
  section_uuid: "000000000000000000000000000000aa",
  name: `Pregunta ${name}`,
  description: `Izquierda ${name}: Lo que implica un lado.\nDerecha ${name}: Lo que implica el otro.`,
  left_label: `Izquierda ${name}`,
  right_label: `Derecha ${name}`,
}));

test.beforeEach(async ({ page }) => {
  await page.route("**/api/structure/quick-test/", (route) =>
    route.fulfill({
      headers: { "access-control-allow-origin": "*" },
      json: { complexity_uuid: "000000000000000000000000000000bb", axes },
    }),
  );
  await page.goto("/es/test");
  await expect(
    page.getByRole("heading", { name: "Pregunta Uno" }),
  ).toBeVisible();
});

test("the question only changes when the visitor asks for the next one", async ({
  page,
}) => {
  const first = page.getByRole("heading", { name: "Pregunta Uno" });
  await page.getByTitle("Muy cerca de: Izquierda Uno").click();
  await page.waitForTimeout(800);
  await expect(first).toBeVisible();
  // There is time to change one's mind.
  await page.getByTitle("Más cerca de: Derecha Uno").click();
  await page.waitForTimeout(800);
  await expect(first).toBeVisible();
  await expect(
    page.getByRole("radio", { name: "Más cerca de: Derecha Uno" }),
  ).toBeChecked();
  await page.getByRole("button", { name: "Siguiente" }).click();
  await expect(
    page.getByRole("heading", { name: "Pregunta Dos" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Anterior" }).click();
  await expect(
    page.getByRole("radio", { name: "Más cerca de: Derecha Uno" }),
  ).toBeChecked();
});

test("the keyboard answers with numbers and moves on with Enter", async ({
  page,
}) => {
  await page.keyboard.press("5");
  await page.waitForTimeout(800);
  await expect(
    page.getByRole("radio", { name: "Muy cerca de: Derecha Uno" }),
  ).toBeChecked();
  await page.keyboard.press("Enter");
  await expect(
    page.getByRole("heading", { name: "Pregunta Dos" }),
  ).toBeVisible();
});

test("the next button is always within reach on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 560 });
  await expect(page.getByRole("button", { name: "Saltar" })).toBeInViewport({
    ratio: 1,
  });
  await page.getByTitle("En un punto intermedio").click();
  await expect(page.getByRole("button", { name: "Siguiente" })).toBeInViewport({
    ratio: 1,
  });
});

test("an answer can be removed to skip the question", async ({ page }) => {
  const middle = page.getByRole("radio", { name: "En un punto intermedio" });
  const skip = page.getByRole("button", { name: "Saltar" });
  await expect(page.getByText("Lo que implica un lado.")).toBeVisible();
  await expect(page.getByText("Lo que implica el otro.")).toBeVisible();

  await page.getByTitle("En un punto intermedio").click();
  await expect(middle).toBeChecked();
  await expect(skip).toHaveCount(0);
  await page.getByTitle("En un punto intermedio").click();
  await expect(middle).not.toBeChecked();
  await expect(skip).toBeVisible();

  await page.getByTitle("Me resulta indiferente").click();
  await page.getByRole("button", { name: "Quitar respuesta" }).click();
  await expect(skip).toBeVisible();

  await page.keyboard.press("2");
  await expect(skip).toHaveCount(0);
  await page.keyboard.press("2");
  await skip.click();
  await expect(
    page.getByRole("heading", { name: "Pregunta Dos" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Anterior" }).click();
  await expect(skip).toBeVisible();
});
