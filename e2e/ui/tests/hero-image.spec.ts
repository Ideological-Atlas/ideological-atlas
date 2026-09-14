import { expect, test } from "@playwright/test";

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
          const image = page.locator('img[src*="ideological-atlas-hero"]');
          await expect(image).toHaveCount(1);
          await expect(image).toHaveAttribute("alt", /\S+/);

          if (width === 375 && path === `/${locale}`) {
            await expect(image).toBeHidden();
          } else {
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

        if (width === 1440) {
          await page.goto(`/${locale}`);
          const link = page.locator("a").filter({
            has: page.locator('img[src*="ideological-atlas-hero"]'),
          });
          await link.focus();
          await expect(link).toBeFocused();
          await page.keyboard.press("Enter");
          await expect(page).toHaveURL(new RegExp(`/${locale}/about$`));
          await expect(page.locator(".hero-image-transition")).toHaveCount(1);
        }
        expect(pageErrors).toEqual([]);
      });
    }
  }
}
