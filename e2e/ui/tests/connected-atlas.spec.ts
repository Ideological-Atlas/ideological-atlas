import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";

const fixture = JSON.parse(
  readFileSync("../../content/fixtures/03_axes.json", "utf8"),
);
const binary = fixture
  .find(
    (row: { pk: number; model: string }) =>
      row.pk === 35 && row.model === "ideology.ideologyaxis",
  )
  .fields.uuid.replaceAll("-", "");
const connectedCatalogue = JSON.parse(
  readFileSync("../../content/fixtures/13_connected_catalogue.json", "utf8"),
);
const thatcherProfiles = connectedCatalogue.profiles.filter(
  (profile: { entity_uuid: string; status: string }) =>
    profile.entity_uuid === "81b2569c34a557b49aeb70f6790b15d8" &&
    profile.status === "published",
);
const apiBase = process.env.E2E_API_URL ?? "http://localhost:3141";

// A local preview can exercise the deployed API without changing its production CORS policy.
test.beforeEach(async ({ page, baseURL }) => {
  if (baseURL?.includes("localhost") && apiBase.startsWith("https://")) {
    await page.route(`${apiBase}/**`, async (route) => {
      try {
        const response = await route.fetch();
        await route.fulfill({
          response,
          headers: {
            ...response.headers(),
            "access-control-allow-origin": "*",
          },
        });
      } catch (error) {
        if (!page.isClosed()) throw error;
      }
    });
  }
});

for (const locale of ["es", "en"]) {
  test(`graphical profile comparison without answers ${locale}`, async ({
    page,
  }) => {
    const catalogue = JSON.parse(
      readFileSync(
        "../../content/fixtures/13_connected_catalogue.json",
        "utf8",
      ),
    );
    const profile = catalogue.profiles.find(
      (p: { status: string; scope: string }) =>
        p.status === "published" && p.scope === "general",
    );
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await page.setViewportSize({ width: 390, height: 960 });
    await page.goto(`/${locale}/profiles/${profile.uuid}`);
    await expect(page.getByTestId("axis-diagram").first()).toBeVisible();
    await expect(
      page.getByText(
        locale === "es" ? "Comparativa por ejes" : "Axis-by-axis comparison",
        { exact: true },
      ),
    ).toBeVisible();
    const levels = page.getByRole("navigation", {
      name: locale === "es" ? "Nivel de comparación" : "Comparison level",
    });
    await expect(levels.getByRole("button")).toHaveCount(4);
    await levels.getByRole("button").nth(1).click();
    await expect(page.getByTestId("comparison-axis")).toHaveCount(3);
    const before = await page.evaluate(() =>
      localStorage.getItem("atlas-storage"),
    );
    await page
      .getByTestId("axis-diagram")
      .first()
      .click({ position: { x: 30, y: 30 } });
    expect(
      await page.evaluate(() => localStorage.getItem("atlas-storage")),
    ).toBe(before);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBeTruthy();
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({
      path: `/tmp/atlas-comparison-${locale}-390.png`,
      fullPage: true,
    });
    await page
      .getByText(
        locale === "es" ? "Opciones de comparación" : "Comparison options",
        { exact: true },
      )
      .click();
    await page
      .getByRole("checkbox", {
        name:
          locale === "es"
            ? "Mostrar solo ejes comparables"
            : "Show comparable axes only",
      })
      .check();
    await expect(page.getByTestId("comparison-axis")).toHaveCount(0);
    expect(errors).toEqual([]);
  });
}

for (const locale of ["es", "en"]) {
  for (const width of [390, 1440]) {
    test(`connected discovery ${locale} ${width}: five categories, visible scores, comparison`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: 960 });
      await page.emulateMedia({ reducedMotion: "reduce" });
      await page.addInitScript((uuid) => {
        localStorage.setItem(
          "atlas-storage",
          JSON.stringify({
            state: {
              answers: {
                [uuid]: {
                  value: -30,
                  margin_left: 15,
                  margin_right: 15,
                  is_indifferent: false,
                },
              },
              conditionerAnswers: {},
              tempCompletedAnswerUuid: null,
            },
            version: 0,
          }),
        );
      }, binary);
      const errors: string[] = [];
      page.on("pageerror", (e) => errors.push(e.message));
      const response = page.waitForResponse(
        (r) =>
          r.url().includes("/api/affinities/discovery/") && r.status() === 200,
      );
      await page.goto(`/${locale}/atlas/discovery`);
      const data = await (await response).json();
      expect(
        Object.values(data.categories).every(
          (rows: unknown) => Array.isArray(rows) && rows.length > 0,
        ),
      ).toBeTruthy();
      await expect(page.getByTestId("affinity-card").first()).toBeVisible();
      await expect(page.locator("#discovery-level")).toContainText(
        locale === "es" ? "Ideología Binaria" : "Binary Ideology",
      );
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBeTruthy();
      for (const card of await page.getByTestId("affinity-card").all()) {
        const score = await card.getByTestId("affinity-percent").boundingBox();
        const bounds = await card.boundingBox();
        expect(score!.x + score!.width).toBeLessThanOrEqual(
          bounds!.x + bounds!.width,
        );
      }
      await page.screenshot({
        path: `/tmp/atlas-connected-${locale}-${width}.png`,
        fullPage: true,
      });
      await expect(page.locator("canvas")).toHaveCount(0);
      await page
        .getByRole("link", {
          name: locale === "es" ? "Ver comparación" : "View comparison",
        })
        .first()
        .click();
      await expect(page.locator("h1")).toBeVisible();
      await expect(page.locator("#sources")).toBeVisible();
      const wikipedia = page.getByRole("link", { name: /Wikipedia/ });
      if (await wikipedia.count()) {
        await expect(wikipedia).toHaveAttribute("target", "_blank");
      }
      expect(errors).toEqual([]);
    });
  }
}

test("search, independent types, figures, quick view and Wikipedia", async ({
  page,
}) => {
  await page.goto("/es/encyclopedia");
  await page.getByRole("searchbox").fill("Chávez");
  await expect(
    page.getByRole("heading", { name: "Hugo Chávez", exact: true }),
  ).toBeVisible();
  await page.getByLabel("Tipo", { exact: true }).selectOption("figura");
  await expect(
    page.getByRole("heading", { name: "Hugo Chávez", exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Vista rápida: Hugo Chávez", exact: true })
    .click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole("img", { name: /Hugo Chávez/ })).toBeVisible();
  await expect(dialog.getByRole("link", { name: /Wikipedia/ })).toHaveAttribute(
    "href",
    "https://es.wikipedia.org/wiki/Hugo_Ch%C3%A1vez",
  );
  await dialog.getByText("Autoría y licencia de la imagen").click();
  await expect(
    dialog.getByRole("link", { name: /Archivo y procedencia/ }),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
});

for (const [locale, quickView, atlas, chooseStage, firstStage] of [
  [
    "es",
    "Vista rápida: Margaret Thatcher",
    "Atlas",
    "Elige una etapa",
    "Candidatura de 1979",
  ],
  [
    "en",
    "Quick view: Margaret Thatcher",
    "Atlas",
    "Choose a stage",
    "1979 candidacy",
  ],
] as const) {
  test(`entity quick view actions and stage picker ${locale}`, async ({
    page,
  }) => {
    await page.setViewportSize({ width: 390, height: 960 });
    await page.goto(`/${locale}/encyclopedia`);
    const searchResponse = page.waitForResponse(
      (response) =>
        response.url().includes("/api/entities/?search=Margaret%20Thatcher") &&
        response.status() === 200,
    );
    await page.getByRole("searchbox").fill("Margaret Thatcher");
    await searchResponse;

    const open = page.getByRole("button", { name: quickView, exact: true });
    const card = page.getByRole("article").filter({ has: open });
    await expect(card).toBeVisible();
    await expect(
      card.getByRole("link", {
        name: locale === "es" ? "Ficha" : "Entry",
      }),
    ).toHaveAttribute("href", /\/entities\//);
    const cardAtlas = card.getByRole("button", { name: atlas });
    await expect(cardAtlas).toBeVisible();
    await cardAtlas.click();
    await expect(card.getByRole("menu", { name: chooseStage })).toBeVisible();
    await expect(
      card.getByRole("menuitem", { name: new RegExp(firstStage) }),
    ).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(card.getByRole("menu")).toHaveCount(0);
    await open.click();

    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await expect(
      dialog.getByRole("tab", {
        name: locale === "es" ? "Neutral" : "Neutral",
      }),
    ).toBeVisible();
    await expect(
      dialog.getByRole("navigation", {
        name: locale === "es" ? "Acciones de la entidad" : "Entity actions",
      }),
    ).toBeVisible();
    await expect(
      dialog.getByRole("link", {
        name: locale === "es" ? "Ficha" : "Entry",
      }),
    ).toHaveAttribute("href", `/${locale}/entities/margaret-thatcher`);

    await dialog.getByRole("button", { name: atlas, exact: true }).click();
    const menu = dialog.getByRole("menu", { name: chooseStage });
    await expect(menu).toBeVisible();
    await expect(menu.getByRole("menuitem")).toHaveCount(
      thatcherProfiles.length,
    );
    await expect(
      menu.getByRole("menuitem", { name: new RegExp(firstStage) }),
    ).toBeVisible();

    await page.keyboard.press("Escape");
    await expect(menu).toBeHidden();
    await expect(
      dialog.getByRole("button", { name: atlas, exact: true }),
    ).toBeFocused();
  });
}

for (const width of [320, 375, 414, 768]) {
  test(`entity quick view fits ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 960 });
    await page.goto("/es/encyclopedia");
    // Typed at once: the text must survive even if the page was not listening yet.
    await page.getByRole("searchbox").fill("Frente Polisario");
    await expect(page).toHaveURL(/q=Frente/);
    await page
      .getByRole("button", {
        name: "Vista rápida: Frente Polisario",
        exact: true,
      })
      .click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await expect(
      dialog.getByRole("navigation", { name: "Acciones de la entidad" }),
    ).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBeTruthy();
    expect(
      await dialog.getByTestId("perspective-label").allTextContents(),
    ).toEqual(["A favor", "Neutral", "En contra"]);
  });
}

test("figure silhouettes share framing and remain visible in both themes", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 960 });
  for (const [locale, searchLabel, typeLabel, toggle] of [
    ["es", "Enciclopedia política", "Tipo", "Filtros"],
    ["en", "Political encyclopedia", "Type", "Filters"],
  ]) {
    await page.goto(`/${locale}/encyclopedia`);
    await expect(
      page.getByRole("heading", { name: searchLabel, exact: true }),
    ).toBeVisible();
    await page.getByRole("searchbox").fill("Thatcher");
    await expect(page).toHaveURL(/q=Thatcher/);
    await page.getByRole("button", { name: toggle }).click();
    await page.getByLabel(typeLabel, { exact: true }).selectOption("figura");
    const image = page.locator('main img[src*="silhouette"]').first();
    await expect(image).toBeVisible();
    await expect(image).toHaveCSS("object-fit", "contain");
    await expect(image).toHaveCSS("object-position", "50% 50%");
    // The colour of the entity (#0087dc) is lightened so the black ink stays readable.
    await expect(image.locator("..")).toHaveCSS(
      "background-color",
      "color(srgb 0.58 0.802353 0.942353)",
    );
    for (const theme of ["light", "dark"]) {
      await page.evaluate((value) => {
        document.documentElement.classList.toggle("dark", value === "dark");
      }, theme);
      await expect(image.locator("..")).toHaveCSS(
        "background-color",
        "color(srgb 0.58 0.802353 0.942353)",
      );
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBeTruthy();
      await page.screenshot({
        path: `/tmp/atlas-silhouette-${locale}-${theme}.png`,
        fullPage: true,
      });
    }
  }
});

test("derived figure silhouette is served unchanged and keeps its provenance", async ({
  page,
  request,
}) => {
  const uuid = "ceab605665615d1c9131432fcc4298b6";
  const response = await request.get(`${apiBase}/api/entities/${uuid}/`);
  expect(response.ok()).toBeTruthy();
  const { entity } = await response.json();
  expect(entity.media.style).toBe("silhouette");
  expect(entity.media.license).toContain(
    "Unverified; pending before publication",
  );
  expect(entity.media.author).toContain("Heinrich Hoffmann");
  expect(entity.media.modifications).not.toContain("AI-assisted");
  expect(entity.media.modifications).toContain("insignias");
  expect(entity.media.source_url).toBe(entity.media.original_path);
  const file = await request.get(entity.image_url);
  expect(file.ok()).toBeTruthy();
  expect(await file.body()).toEqual(
    readFileSync(
      `../../content/fixtures/connected-media/${uuid}-silhouette-transparent-v3.png`,
    ),
  );
  await page.setViewportSize({ width: 390, height: 960 });
  await page.goto(`/es/entities/${uuid}`);
  const silhouette = page.locator('main img[src*="silhouette-transparent-v3"]');
  await expect(silhouette).toBeVisible();
  await expect(silhouette).toHaveCSS("object-fit", "contain");
  await expect(silhouette.locator("..")).toHaveCSS(
    "background-color",
    "rgb(248, 250, 252)",
  );
  await page
    .getByText("Autoría y licencia de la imagen", { exact: true })
    .click();
  await expect(page.locator("main details")).toContainText("Heinrich Hoffmann");
  await expect(page.locator("main details")).toContainText(
    "Unverified; pending before publication",
  );
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: "/tmp/atlas-derived-silhouette-390.png",
    fullPage: true,
  });
});

test("without enough answers discovery invites to the quick test and calls nothing", async ({
  page,
}) => {
  const requests: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/affinities/")) requests.push(request.url());
  });
  await page.goto("/es/atlas/discovery");
  await expect(
    page.getByRole("heading", { name: "Todavía faltan respuestas" }),
  ).toBeVisible();
  await expect(page.locator('main a[href="/es/test"]').first()).toBeVisible();
  expect(requests).toEqual([]);
});

test("a failed discovery is explicit and can be retried", async ({ page }) => {
  let attempts = 0;
  await page.addInitScript((uuid) => {
    localStorage.setItem(
      "atlas-storage",
      JSON.stringify({
        state: {
          answers: {
            [uuid]: { value: -30, margin_left: 15, margin_right: 15 },
          },
          conditionerAnswers: {},
        },
        version: 0,
      }),
    );
  }, binary);
  await page.route("**/api/affinities/discovery/", (route) => {
    attempts++;
    return attempts === 1
      ? route.fulfill({
          status: 503,
          contentType: "application/json",
          body: '{"detail":"Temporary failure"}',
        })
      : route.fallback();
  });
  await page.goto("/es/atlas/discovery");
  await page.getByRole("button", { name: "Reintentar" }).click();
  await expect(page.getByTestId("affinity-card").first()).toBeVisible();
  expect(attempts).toBe(2);
});

test("disabled session storage does not break affinity results", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.addInitScript((uuid) => {
    localStorage.setItem(
      "atlas-storage",
      JSON.stringify({
        state: {
          answers: {
            [uuid]: { value: -30, margin_left: 15, margin_right: 15 },
          },
          conditionerAnswers: {},
        },
        version: 0,
      }),
    );
    Object.defineProperty(window, "sessionStorage", {
      get() {
        throw new DOMException("Storage disabled", "SecurityError");
      },
    });
  }, binary);
  await page.goto("/es/atlas/discovery");
  await expect(page.getByTestId("affinity-card").first()).toBeVisible();
  await expect(page.locator("canvas")).toHaveCount(0);
  expect(errors).toEqual([]);
});

test("translated place filters, documented relations and Wikipedia language fallback", async ({
  page,
}) => {
  const catalogue = JSON.parse(
    readFileSync("../../content/fixtures/13_connected_catalogue.json", "utf8"),
  );
  const englishOnly = catalogue.entities.find(
    (entity: { status: string; wikipedia_urls?: Record<string, string> }) =>
      entity.status !== "retired" &&
      entity.wikipedia_urls?.en &&
      !entity.wikipedia_urls.es,
  );
  expect(englishOnly).toBeTruthy();
  await page.goto(`/es/entities/${englishOnly.uuid}`);
  await expect(
    page.getByRole("link", { name: /Leer en Wikipedia \(EN\)/ }),
  ).toHaveAttribute("href", englishOnly.wikipedia_urls.en);
  const withoutArticle = catalogue.entities.find(
    (entity: { status: string; wikipedia_urls?: Record<string, string> }) =>
      entity.status !== "retired" &&
      !Object.keys(entity.wikipedia_urls ?? {}).length,
  );
  await page.goto(`/es/entities/${withoutArticle.uuid}`);
  await expect(page.locator("h1")).toHaveText(withoutArticle.name_es);
  await expect(
    page.getByRole("link", { name: /Leer en Wikipedia/ }),
  ).toHaveCount(0);
  const chavez = catalogue.entities.find(
    (entity: { name_es: string }) => entity.name_es === "Hugo Chávez",
  );
  await page.goto(`/es/entities/${chavez.uuid}`);
  const related = page.locator('main a[href*="/entities/"]').first();
  await expect(related).toBeVisible();
  const target = await related.getAttribute("href");
  await related.click();
  await expect(page).toHaveURL(new RegExp(`${target}$`));
  for (const [locale, label, country] of [
    ["es", "Lugar", "España"],
    ["en", "Place", "Spain"],
  ]) {
    await page.goto(`/${locale}/encyclopedia`);
    await page
      .getByLabel(label, { exact: true })
      .selectOption({ label: country });
    await expect(page).toHaveURL(/place=/);
    await expect(page.locator("main article").first()).toBeVisible();
  }
});

test("discovery and detailed comparison have identical coverage and score", async ({
  request,
}) => {
  const answers = {
    axis: [{ uuid: binary, value: 20, margin_left: 15, margin_right: 15 }],
  };
  const discovery = await request.post(`${apiBase}/api/affinities/discovery/`, {
    data: { answers },
  });
  expect(discovery.ok()).toBeTruthy();
  const result = await discovery.json();
  for (const rows of Object.values(result.categories) as Array<
    Array<{ profile_uuid: string; affinity: number; coverage: number }>
  >) {
    const winner = rows[0];
    const response = await request.post(
      `${apiBase}/api/profiles/${winner.profile_uuid}/comparison/`,
      { data: { answers, complexity_uuid: result.complexity.uuid } },
    );
    const detail = await response.json();
    expect(detail.comparison.affinity).toBe(winner.affinity);
    expect(detail.comparison.coverage).toBe(winner.coverage);
  }
});

test("all catalogue media are served locally, with valid references and redirects", async ({
  request,
}) => {
  const entities = [];
  let count = 1;
  for (let offset = 0; offset < count; offset += 100) {
    const response = await request.get(
      `${apiBase}/api/entities/?limit=100&offset=${offset}`,
    );
    const data = await response.json();
    count = data.count;
    entities.push(...data.results);
  }
  expect(new Set(entities.map((e) => e.uuid)).size).toBe(count);
  for (let offset = 0; offset < entities.length; offset += 12) {
    await Promise.all(
      entities.slice(offset, offset + 12).map(async (entity) => {
        expect(entity.image_url).toMatch(/^http:\/\/localhost:9010\//);
        const image = await request.get(entity.image_url);
        expect(image.ok(), entity.name).toBeTruthy();
        expect(image.headers()["content-type"]).toMatch(/^image\//);
        expect((await image.body()).length).toBeGreaterThan(100);
      }),
    );
  }
  const retired = JSON.parse(
    readFileSync("../../content/fixtures/13_connected_catalogue.json", "utf8"),
  ).entities.find((e: { redirect_uuid?: string }) => e.redirect_uuid);
  const redirect = await request.get(
    `${apiBase}/api/entities/${retired.uuid}/`,
  );
  expect((await redirect.json()).entity.uuid).toBe(retired.redirect_uuid);
  const filtered = await request.get(
    `${apiBase}/api/entities/?entity_type=regimen&period_start=1939&period_end=1945`,
  );
  expect(
    (await filtered.json()).results.every(
      (e: { entity_type: string; period_start: number; period_end: number }) =>
        e.entity_type === "regimen" &&
        e.period_start <= 1945 &&
        (e.period_end ?? Infinity) >= 1939,
    ),
  ).toBeTruthy();
});

test("representative organisations use reviewed adaptations of their real marks", async ({
  request,
}) => {
  const catalogue = JSON.parse(
    readFileSync("../../content/fixtures/13_connected_catalogue.json", "utf8"),
  );
  const names = [
    "Partido Popular (España)",
    "Partido Socialista Obrero Español",
    "Partido Comunista de Gran Bretaña",
    "Dictadura franquista",
  ];
  for (const name of names) {
    const entity = catalogue.entities.find(
      (item: { name_es: string }) => item.name_es === name,
    );
    expect(entity).toBeTruthy();
    const response = await request.get(
      `${apiBase}/api/entities/${entity.uuid}/`,
    );
    expect(response.ok()).toBeTruthy();
    const view = (await response.json()).entity;
    expect(view.media.style).toBe("adapted-symbol");
    expect(view.image_url).toContain("-symbol-v1.svg");
    const asset = await request.get(view.image_url);
    expect(asset.ok()).toBeTruthy();
  }
});

test("thoughts and movements use unique full-bleed editorial visuals", async ({
  request,
}) => {
  const catalogue = JSON.parse(
    readFileSync("../../content/fixtures/13_connected_catalogue.json", "utf8"),
  );
  const names = ["Agrarismo", "Feminismo", "Socialismo", "Movimiento obrero"];
  const paths = new Set<string>();
  for (const name of names) {
    const entity = catalogue.entities.find(
      (item: { name_es: string }) => item.name_es === name,
    );
    expect(entity).toBeTruthy();
    const response = await request.get(
      `${apiBase}/api/entities/${entity.uuid}/`,
    );
    expect(response.ok()).toBeTruthy();
    const view = (await response.json()).entity;
    expect(view.media.style).toBe("illustration");
    expect(view.media.fit).toBe("cover");
    expect(view.image_url).toContain("-visual-v1.svg");
    paths.add(view.image_url);
    const asset = await request.get(view.image_url);
    expect(asset.ok()).toBeTruthy();
  }
  expect(paths.size).toBe(names.length);
});

test("political silhouettes keep their black image and receive a colour wash", async ({
  page,
}) => {
  const catalogue = JSON.parse(
    readFileSync("../../content/fixtures/13_connected_catalogue.json", "utf8"),
  );
  const entity = catalogue.entities.find(
    (item: { name_es: string }) => item.name_es === "Adolfo Suárez",
  );
  expect(entity).toBeTruthy();
  await page.goto(`/es/entities/${entity.uuid}`);
  const image = page.locator('main img[src*="silhouette"]');
  await expect(image).toBeVisible();
  await expect(image).toHaveCSS("object-fit", "contain");
  await expect(page.getByTestId("silhouette-color-background")).toHaveAttribute(
    "data-figure-color",
    "#1d4ed8",
  );
});

test("confetti celebrates once using the combined category palette", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.addInitScript((uuid) => {
    localStorage.setItem(
      "atlas-storage",
      JSON.stringify({
        state: {
          answers: {
            [uuid]: { value: -30, margin_left: 15, margin_right: 15 },
          },
          conditionerAnswers: {},
        },
        version: 0,
      }),
    );
    const recorded: string[] = [];
    Object.assign(window, { atlasPaintedColors: recorded });
    const postMessage = Worker.prototype.postMessage;
    Worker.prototype.postMessage = function (message, transfer) {
      if (message?.options?.colors) recorded.push(...message.options.colors);
      return postMessage.call(
        this,
        message,
        Array.isArray(transfer) ? { transfer } : transfer,
      );
    };
    const descriptor = Object.getOwnPropertyDescriptor(
      CanvasRenderingContext2D.prototype,
      "fillStyle",
    )!;
    Object.defineProperty(CanvasRenderingContext2D.prototype, "fillStyle", {
      ...descriptor,
      set(value) {
        recorded.push(String(value));
        descriptor.set!.call(this, value);
      },
    });
  }, binary);
  const response = page.waitForResponse(
    (r) => r.url().includes("/api/affinities/discovery/") && r.ok(),
  );
  await page.goto("/es/atlas/discovery");
  const data = await (await response).json();
  await expect(page.locator("canvas")).toHaveCount(1);
  const expected = [
    ...new Set(
      (
        Object.values(data.categories) as Array<
          Array<{ rank: number; entity: { color: string } }>
        >
      ).flatMap((rows) =>
        rows.filter((r) => r.rank === 1).map((r) => r.entity.color),
      ),
    ),
  ];
  await expect
    .poll(async () =>
      page.evaluate((colors) => {
        const painted = (window as unknown as { atlasPaintedColors: string[] })
          .atlasPaintedColors;
        return colors.every((hex) => {
          const values = [1, 3, 5].map((start) =>
            parseInt(hex.slice(start, start + 2), 16),
          );
          return painted.some(
            (value) =>
              value === hex ||
              value.replaceAll(" ", "").startsWith(`rgba(${values.join(",")},`),
          );
        });
      }, expected),
    )
    .toBeTruthy();
  await page.reload();
  await expect(page.getByTestId("affinity-card").first()).toBeVisible();
  await expect(page.locator("canvas")).toHaveCount(0);
});

test("discovery stays visibly active during a slow comparison without inventing percentages", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.addInitScript((uuid) => {
    localStorage.setItem(
      "atlas-storage",
      JSON.stringify({
        state: {
          answers: {
            [uuid]: {
              value: -30,
              margin_left: 15,
              margin_right: 15,
              is_indifferent: false,
            },
          },
          conditionerAnswers: {},
        },
        version: 0,
      }),
    );
  }, binary);
  await page.route("**/api/affinities/discovery/", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 18000));
    await route.fallback();
  });
  await page.goto("/es/atlas/discovery");
  const progress = page.getByTestId("discovery-progress");
  await expect(progress).toBeVisible();
  await expect(progress.getByRole("progressbar")).toBeVisible();
  await expect(progress.getByRole("progressbar")).not.toHaveAttribute(
    "aria-valuenow",
  );
  await expect(progress).not.toContainText("%");
  await expect(progress.getByTestId("discovery-elapsed")).toContainText(
    "Comparando",
  );
  await expect(progress).toContainText("Seguimos esperando", {
    timeout: 20_000,
  });
  await expect(progress).toContainText("entidades publicadas");
  await expect(page.getByTestId("affinity-card").first()).toBeVisible({
    timeout: 30_000,
  });
  await expect(progress).toHaveCount(0);
});

test("completion is announced without animation when motion is reduced", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.addInitScript((uuid) => {
    localStorage.setItem(
      "atlas-storage",
      JSON.stringify({
        state: {
          answers: {
            [uuid]: {
              value: -30,
              margin_left: 15,
              margin_right: 15,
              is_indifferent: false,
            },
          },
          conditionerAnswers: {},
        },
        version: 0,
      }),
    );
  }, binary);
  await page.goto("/es/atlas/discovery");
  const celebration = page.getByTestId("discovery-celebration");
  await expect(celebration).toBeVisible({ timeout: 30_000 });
  await expect(celebration).toContainText("Comparativa completada");
  await expect(celebration).toContainText("movimiento reducido");
  await expect(page.locator("canvas")).toHaveCount(0);
  await expect(page.getByTestId("affinity-card").first()).toBeVisible();
});

test("axis justifications explain the entity, the scale and the sources", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.addInitScript((uuid) => {
    localStorage.setItem(
      "atlas-storage",
      JSON.stringify({
        state: {
          answers: {
            [uuid]: {
              value: -58,
              margin_left: 25,
              margin_right: 25,
              is_indifferent: false,
            },
          },
          conditionerAnswers: {},
        },
        version: 0,
      }),
    );
  }, binary);
  const catalogue = JSON.parse(
    readFileSync("../../content/fixtures/13_connected_catalogue.json", "utf8"),
  );
  const entity = catalogue.entities.find(
    (item: { name_es: string }) => item.name_es === "Alfonso Guerra",
  );
  const profile = catalogue.profiles.find(
    (item: { entity_uuid: string; status: string; scope: string }) =>
      item.entity_uuid === entity.uuid &&
      item.status === "published" &&
      item.scope === "general",
  );
  await page.goto(`/es/profiles/${profile.uuid}`);
  await expect(page.getByTestId("comparison-axis").first()).toBeVisible({
    timeout: 30_000,
  });
  const card = page.getByTestId("comparison-axis").first();
  await card.getByText("Por qué esta posición").click();
  const details = card.locator("details");
  await expect(details.getByText("Justificación")).toBeVisible();
  await expect(card).toContainText("Progresista vs Conservador");
  await expect(details).toContainText("-55");
  await expect(details).toContainText("Fuentes y método");
  // The generated explanation must hold the assigned side, describe the case and
  // never spell numbers out; the value keeps its own label above.
  const paragraphs = await details.locator("p").allInnerTexts();
  const explanation = paragraphs.find((text) => text.length > 180) ?? "";
  expect(explanation.length).toBeGreaterThan(180);
  expect(explanation).not.toMatch(/\d/);
  await expect(details.locator('a[target="_blank"]').first()).toBeVisible();
  await expect(details).not.toContainText(/legacy|fixture/i);
});

test("detailed justifications explain the Fujimori regime on Dirigismo vs Acracia", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  const catalogue = JSON.parse(
    readFileSync("../../content/fixtures/13_connected_catalogue.json", "utf8"),
  );
  const entity = catalogue.entities.find(
    (item: { name_es: string }) =>
      item.name_es === "Gobierno de Alberto Fujimori",
  );
  const profile = catalogue.profiles.find(
    (item: { entity_uuid: string; status: string }) =>
      item.entity_uuid === entity.uuid && item.status === "published",
  );
  await page.goto(`/es/profiles/${profile.uuid}`);
  await expect(page.getByTestId("comparison-axis").first()).toBeVisible({
    timeout: 30_000,
  });
  const levels = page.getByRole("navigation", { name: "Nivel de comparación" });
  await levels.getByRole("button").nth(1).click();
  const card = page
    .getByTestId("comparison-axis")
    .filter({ hasText: "Dirigismo vs Acracia" })
    .first();
  await expect(card).toBeVisible({ timeout: 30_000 });
  await card.getByText("Por qué esta posición").click();
  const details = card.locator("details");
  await expect(details.getByText("Justificación")).toBeVisible();
  // Editorial rule for the written justification: no digits at all, so dated
  // facts are described in words ("el autogolpe", "la década de los noventa").
  // The value label keeps its own numbers, hence the paragraph lookup.
  await expect
    .poll(
      async () =>
        (await details.locator("p").allInnerTexts()).find((paragraph) =>
          paragraph.toLowerCase().includes("acracia"),
        ) ?? "",
      { timeout: 20_000 },
    )
    .not.toBe("");
  const explanation =
    (await details.locator("p").allInnerTexts()).find((paragraph) =>
      paragraph.toLowerCase().includes("acracia"),
    ) ?? "";
  expect(explanation.length).toBeGreaterThan(250);
  expect(explanation).not.toMatch(/\d/);
  expect(explanation).toContain("autogolpe");
  expect(explanation.toLowerCase()).toContain("montesinos");
  await expect(details).not.toContainText(/legacy|fixture/i);
  await expect(details.locator('a[target="_blank"]').first()).toBeVisible();
});

test("context answers are documented and justified for the profile", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  const catalogue = JSON.parse(
    readFileSync("../../content/fixtures/13_connected_catalogue.json", "utf8"),
  );
  const entity = catalogue.entities.find(
    (item: { name_es: string }) => item.name_es === "Ada Colau",
  );
  const profile = catalogue.profiles.find(
    (item: { entity_uuid: string; status: string }) =>
      item.entity_uuid === entity.uuid && item.status === "published",
  );
  await page.goto(`/es/profiles/${profile.uuid}`);
  await expect(page.getByTestId("comparison-axis").first()).toBeVisible({
    timeout: 30_000,
  });
  // Context questions belong to the most complex level only.
  const levels = page.getByRole("navigation", { name: "Nivel de comparación" });
  await levels.getByRole("button").nth(3).click();
  await page
    .getByRole("button", { name: /Contexto/ })
    .first()
    .click();
  const card = page
    .getByTestId("conditioner-card")
    .filter({ hasText: "Postura en el conflicto de Oriente Próximo" });
  await expect(card).toBeVisible({ timeout: 30_000 });
  // The inherited answer was wrong for this profile; the documented one is not.
  // The dropdown lists every option, so the assertion targets the answer chip.
  const answerChip = card.getByTestId("other-answer");
  await expect(answerChip).toContainText("@Ada Colau");
  await expect(answerChip).not.toContainText("Sionismo/Pro-Israel");
  await expect(answerChip).toContainText("Pro-Palestina/Antisionismo");
  await card.getByText("Por qué esta respuesta").click();
  const details = card.locator("details");
  await expect(details).toContainText("Justificación");
  const paragraphs = await details.locator("p").allInnerTexts();
  const explanation =
    paragraphs.find((paragraph) => paragraph.length > 200) ?? "";
  expect(explanation.length).toBeGreaterThan(200);
  expect(explanation).not.toMatch(/\d/);
  await expect(details).not.toContainText(/legacy|fixture/i);
  await expect(details.locator('a[target="_blank"]').first()).toBeVisible();
});

test("readable green links and buttons at compact widths in both themes", async ({
  browser,
}) => {
  for (const theme of ["light", "dark"] as const) {
    const page = await browser.newPage({
      colorScheme: theme,
      reducedMotion: "reduce",
    });
    await page.addInitScript(
      ({ uuid, theme }) => {
        localStorage.setItem("theme", theme);
        localStorage.setItem(
          "atlas-storage",
          JSON.stringify({
            state: {
              answers: {
                [uuid]: { value: -30, margin_left: 15, margin_right: 15 },
              },
              conditionerAnswers: {},
            },
            version: 0,
          }),
        );
      },
      { uuid: binary, theme },
    );
    await page.goto(
      `${process.env.E2E_BASE_URL ?? "http://localhost:3000"}/es/atlas/discovery`,
    );
    await expect(page.getByTestId("affinity-card").first()).toBeVisible();
    for (const selector of [
      '[data-testid="affinity-card"] a.text-primary',
      "main button.bg-primary",
    ]) {
      const contrast = await page
        .locator(selector)
        .first()
        .evaluate((element) => {
          const context = document.createElement("canvas").getContext("2d")!;
          const luminance = (color: string) => {
            context.clearRect(0, 0, 1, 1);
            context.fillStyle = color;
            context.fillRect(0, 0, 1, 1);
            const [r, g, b] = [...context.getImageData(0, 0, 1, 1).data]
              .slice(0, 3)
              .map((value) => value / 255)
              .map((value) =>
                value <= 0.04045
                  ? value / 12.92
                  : ((value + 0.055) / 1.055) ** 2.4,
              );
            return 0.2126 * r + 0.7152 * g + 0.0722 * b;
          };
          const background =
            element.tagName === "A" ? element.closest("article")! : element;
          const text = luminance(getComputedStyle(element).color);
          const fill = luminance(getComputedStyle(background).backgroundColor);
          return (Math.max(text, fill) + 0.05) / (Math.min(text, fill) + 0.05);
        });
      expect(contrast, `${theme}: ${selector}`).toBeGreaterThanOrEqual(4.5);
    }
    for (const width of [320, 375, 414, 768]) {
      await page.setViewportSize({ width, height: 900 });
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBeTruthy();
      const wordLines = await page
        .getByTestId("affinity-card")
        .nth(5)
        .locator("a")
        .first()
        .evaluate((link) => {
          const range = document.createRange();
          range.setStart(link.firstChild!, 0);
          range.setEnd(
            link.firstChild!,
            link.textContent!.split(" ")[0].length,
          );
          return range.getClientRects().length;
        });
      expect(
        wordLines,
        `The ranking title must not split its first word at ${width}px`,
      ).toBe(1);
    }
    await page.close();
  }
});

test("the reported comparison URL recovers from a stalled request", async ({
  page,
}) => {
  const profile = "4a47476e10f25b9d9069b976c69605f8";
  const endpoint = `**/api/profiles/${profile}/comparison/`;
  await page.clock.install();
  await page.route(endpoint, () => {});
  const requested = page.waitForRequest((request) =>
    request.url().includes(`/api/profiles/${profile}/comparison/`),
  );
  const bootstrap = page.waitForResponse((response) =>
    response.url().includes("/api/structure/bootstrap/"),
  );
  await page.goto(
    `/es/profiles/${profile}?level=d0ba1cd5638445c98f676cbd504956c6`,
  );
  await requested;
  await (await bootstrap).finished();
  await page.clock.fastForward(91_000);
  await expect(
    page.getByRole("button", { name: "Reintentar", exact: true }),
  ).toBeVisible();
  await page.unroute(endpoint);
  await page.getByRole("button", { name: "Reintentar", exact: true }).click();
  await expect(page.getByTestId("comparison-workspace")).toBeVisible({
    timeout: 60_000,
  });
  await expect(
    page.getByText("signal is aborted without reason", { exact: true }),
  ).toHaveCount(0);
});

test("cancelled level changes do not produce an error toast or block the comparator", async ({
  page,
}) => {
  const profile = "4a47476e10f25b9d9069b976c69605f8";
  await page.goto(
    `/es/profiles/${profile}?level=d0ba1cd5638445c98f676cbd504956c6`,
  );
  await expect(page.getByTestId("comparison-workspace")).toBeVisible({
    timeout: 60_000,
  });
  let delayed = false;
  await page.route(`**/api/profiles/${profile}/comparison/`, async (route) => {
    if (!delayed) {
      delayed = true;
      await new Promise((resolve) => setTimeout(resolve, 3000));
    }
    await route.fallback();
  });
  const levels = page
    .getByRole("navigation", { name: "Nivel de comparación" })
    .getByRole("button");
  const requested = page.waitForRequest((request) =>
    request.url().includes(`/api/profiles/${profile}/comparison/`),
  );
  await levels.nth(0).click();
  await requested;
  await levels.nth(2).click();
  await expect(page.getByTestId("comparison-workspace")).toBeVisible();
  await expect(levels.nth(2)).toHaveClass(/border-primary/);
  await expect(page.getByTestId("comparison-axis").first()).toBeVisible({
    timeout: 60_000,
  });
  await expect(
    page.getByText("signal is aborted without reason", { exact: true }),
  ).toHaveCount(0);
  await expect(
    page.locator("[data-sonner-toast][data-type=error]"),
  ).toHaveCount(0);
});
