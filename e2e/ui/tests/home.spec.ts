import { expect, test } from "@playwright/test";

const VIEWPORTS = [320, 375, 414, 768, 1440];

test("home and shared decorative texture load successfully", async ({
  page,
}) => {
  const response = await page.goto("/es");
  expect(response?.status()).toBeLessThan(400);

  const texture = await page.request.get("/noise.svg");
  expect(texture.ok()).toBe(true);
  expect(texture.headers()["content-type"]).toContain("image/svg+xml");
});

for (const locale of ["es", "en"]) {
  test(`home journey is complete and responsive: ${locale}`, async ({
    page,
  }) => {
    for (const width of VIEWPORTS) {
      await page.setViewportSize({ width, height: 1000 });
      await page.goto(`/${locale}`);

      const journey = page.getByTestId("home-journey");
      await expect(journey).toBeVisible();
      await expect(journey.locator("li")).toHaveCount(3);
      await expect(page.getByTestId("home-journey-step-respond")).toBeVisible();
      await expect(
        page.getByTestId("home-journey-step-understand"),
      ).toBeVisible();
      await expect(page.getByTestId("home-journey-step-compare")).toBeVisible();

      const atlasLinks = page.getByRole("link", {
        name: /Start the Atlas|Empezar el Atlas/,
      });
      await expect(atlasLinks.first()).toHaveAttribute(
        "href",
        `/${locale}/atlas`,
      );
      await expect(page.getByTestId("home-cta")).toBeVisible();
      await expect(
        page
          .getByTestId("home-cta")
          .getByRole("link", { name: /Take the test|Hacer el test/ }),
      ).toHaveAttribute("href", `/${locale}/test`);

      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= window.innerWidth,
        ),
      ).toBe(true);
    }
  });
}

test("home CTA remains available with an authenticated persisted session", async ({
  page,
}) => {
  await page.addInitScript(() => {
    window.localStorage.setItem(
      "auth-storage",
      JSON.stringify({
        state: { user: { username: "reader" }, isAuthenticated: true },
        version: 0,
      }),
    );
  });

  await page.goto("/es");

  await expect(page.getByTestId("home-cta")).toBeVisible();
  await expect(
    page.getByTestId("home-cta").getByRole("link", { name: "Hacer el test" }),
  ).toHaveAttribute("href", "/es/test");
});
