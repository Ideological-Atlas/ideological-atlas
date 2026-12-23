import { expect, test } from "@playwright/test";

test.use({ launchOptions: { args: ["--enable-unsafe-swiftshader"] } });

for (const locale of ["es", "en"]) {
  for (const theme of ["light", "dark"]) {
    for (const width of [375, 1440]) {
      test(`atlas illustration: ${locale}, ${theme}, ${width}px`, async ({
        page,
      }) => {
        await page.setViewportSize({ width, height: 1000 });
        await page.addInitScript(
          (value) => localStorage.setItem("theme", value),
          theme,
        );
        const pageErrors: string[] = [];
        page.on("pageerror", (error) => pageErrors.push(error.message));

        for (const path of [`/${locale}`, `/${locale}/about`]) {
          await page.goto(path);
          await expect(page.locator("html")).toHaveClass(
            new RegExp(`\\b${theme}\\b`),
          );
          if (path === `/${locale}`) {
            const atlas = page.getByTestId("interactive-atlas");
            await atlas.scrollIntoViewIfNeeded();
            await expect(atlas).toHaveAttribute("data-state", "ready");
            await expect(atlas.locator("canvas")).toBeVisible();
            const next = page.getByRole("button", {
              name: locale === "es" ? "Página siguiente" : "Next page",
              exact: true,
            });
            await next.click();
            await expect(atlas).toHaveAttribute("data-page", "1");
            await expect(atlas).toHaveAttribute("aria-busy", "false");
            await next.click();
            await expect(atlas).toHaveAttribute("data-page", "2");
            await expect(next).toBeDisabled();
            await atlas.locator("canvas").focus();
            await page.keyboard.press("ArrowLeft");
            await expect(atlas).toHaveAttribute("data-page", "1");
          } else {
            const image = page.locator('img[src*="ideological-atlas-hero"]');
            await expect(image).toHaveCount(1);
            await expect(image).toHaveAttribute("alt", /\S+/);
            await image.scrollIntoViewIfNeeded();
            await expect(image).toBeVisible();
            await expect
              .poll(() =>
                image.evaluate(
                  (element: HTMLImageElement) =>
                    element.complete && element.naturalWidth > 0,
                ),
              )
              .toBe(true);
            const source = await image.evaluate(
              (element: HTMLImageElement) => element.currentSrc,
            );
            expect(new URL(source).origin).toBe(new URL(page.url()).origin);
            expect((await page.request.get(source)).ok()).toBe(true);
          }

          expect(
            await page.evaluate(
              () => document.documentElement.scrollWidth <= innerWidth,
            ),
          ).toBe(true);
          await page.screenshot({
            path: test
              .info()
              .outputPath(path.endsWith("/about") ? "about.png" : "home.png"),
          });
        }

        expect(pageErrors).toEqual([]);
      });
    }
  }
}

test("atlas remains usable without spatial animation", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/es");
  const atlas = page.getByTestId("interactive-atlas");
  await expect(atlas).toHaveAttribute("data-state", "ready");
  await expect(
    page.getByRole("button", { name: "Pausar la animación" }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "Página siguiente" }).click();
  await expect(atlas).toHaveAttribute("data-page", "1");
  await expect(atlas).toHaveAttribute("aria-busy", "false");
  await page.getByRole("button", { name: "Página anterior" }).click();
  await expect(atlas).toHaveAttribute("data-page", "0");
});

for (const locale of ["es", "en"]) {
  test(`atlas ambient pause survives page and camera changes: ${locale}`, async ({
    page,
  }) => {
    await page.goto(`/${locale}`);
    const atlas = page.getByTestId("interactive-atlas");
    await expect(atlas).toHaveAttribute("data-state", "ready");
    const pause = page.getByRole("button", {
      name: locale === "es" ? "Pausar la animación" : "Pause animation",
      exact: true,
    });
    const resume = page.getByRole("button", {
      name: locale === "es" ? "Reanudar la animación" : "Resume animation",
      exact: true,
    });
    await pause.click();
    await expect(resume).toBeVisible();
    await page
      .getByRole("button", {
        name: locale === "es" ? "Página siguiente" : "Next page",
        exact: true,
      })
      .click();
    await expect(atlas).toHaveAttribute("data-page", "1");
    await page
      .getByRole("button", {
        name: locale === "es" ? "Restaurar la vista" : "Reset the view",
        exact: true,
      })
      .click();
    await expect(resume).toBeVisible();
    await resume.click();
    await expect(pause).toBeVisible();
    await expect(atlas).toHaveAttribute("aria-busy", "false");
    await page.emulateMedia({ reducedMotion: "reduce" });
    await expect(pause).toHaveCount(0);
    await page.emulateMedia({ reducedMotion: "no-preference" });
    await expect(pause).toBeVisible();
  });
}

test("atlas recovers after losing its graphics context", async ({ page }) => {
  await page.goto("/en");
  const atlas = page.getByTestId("interactive-atlas");
  await expect(atlas).toHaveAttribute("data-state", "ready");
  await atlas.locator("canvas").evaluate((canvas: HTMLCanvasElement) => {
    canvas
      .getContext("webgl2")
      ?.getExtension("WEBGL_lose_context")
      ?.loseContext();
  });
  await expect(atlas).toHaveAttribute("data-state", "error");
  await expect(atlas.locator("img")).toBeVisible();
  await page.getByRole("button", { name: "Try again", exact: true }).click();
  await expect(atlas).toHaveAttribute("data-state", "ready");
  await page.getByRole("button", { name: "Next page", exact: true }).click();
  await expect(atlas).toHaveAttribute("data-page", "1");
});

test("atlas keeps its illustration when WebGL is unavailable", async ({
  page,
}) => {
  await page.addInitScript(() => {
    const getContext = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (
      this: HTMLCanvasElement,
      type: string,
      ...args: unknown[]
    ) {
      if (type === "webgl2" || type === "webgl") return null;
      return Reflect.apply(getContext, this, [type, ...args]);
    } as typeof getContext;
  });
  await page.goto("/es");
  const atlas = page.getByTestId("interactive-atlas");
  await expect(atlas).toHaveAttribute("data-state", "error");
  await expect(atlas.locator("img")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Página siguiente" }),
  ).toBeDisabled();
  await expect(
    page.getByRole("link", { name: "Hacer el test rápido" }),
  ).toBeVisible();
});

test("links answer while the atlas is still being prepared", async ({
  page,
}) => {
  await page.goto("/es", { waitUntil: "commit" });
  const link = page.locator('main a[href="/es/encyclopedia"]').first();
  await link.click();
  await expect(page).toHaveURL(/\/es\/encyclopedia$/, { timeout: 5000 });
});
