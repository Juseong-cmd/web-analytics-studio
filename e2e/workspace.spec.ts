import { readFile } from "node:fs/promises";
import { expect, test, type Page } from "../frontend/node_modules/@playwright/test";

async function connect(page: Page, token = "synthetic-e2e-token") {
  await page.goto("/demo");
  await page.getByLabel("Synthetic demo token").fill(token);
  await page.getByRole("button", { name: "Connect" }).click();
  await expect(page.getByRole("row", { name: /North 3 3/ })).toBeVisible();
}

test("restores page layout and configured queries after saving and reloading", async ({ page }) => {
  await connect(page);
  const title = `Persisted workspace ${Date.now()}`;
  await page.getByLabel("Analysis title").fill(title);
  await page.getByRole("button", { name: "Add page" }).click();
  await page.getByLabel("Page name").fill("Detail");
  await page.getByRole("button", { name: "Add visualization" }).click();
  await page.getByLabel("Group by").selectOption("source");
  await page.getByLabel("Aggregation").selectOption("sum");
  await expect(page.getByRole("row", { name: /Solar 40 3/ })).toBeVisible();
  await page.getByRole("button", { name: "Save analysis" }).click();
  await expect(page.getByText("Saved revision 1")).toBeVisible();
  await connect(page);
  await page.getByLabel("Open analysis").selectOption({ label: title });
  await page.getByRole("button", { name: "Detail", exact: true }).click();
  await expect(page.getByRole("row", { name: /Solar 40 3/ })).toBeVisible();
  await page.getByRole("button", { name: "Duplicate analysis" }).click();
  await expect(page.getByLabel("Analysis title")).toHaveValue("Copy of " + title);
});

test("marking links visualizations, limits exact rows, and clears selection", async ({ page }) => {
  await connect(page);
  await page.getByLabel("Aggregation").selectOption("sum");
  await page.getByRole("button", { name: "Add visualization" }).click();
  await page.getByLabel("Group by").selectOption("source");
  await page.getByLabel("Aggregation").selectOption("sum");
  const cards = page.locator(".visualization-grid article");
  await expect(cards.nth(1).getByRole("row", { name: /Solar 40 3/ })).toBeVisible();
  await cards.first().getByRole("button", { name: "Mark group North" }).click();
  await expect(cards.nth(1).getByText("3 marked rows")).toBeVisible();
  await expect(cards.nth(1).getByRole("button", { name: "Mark group Solar" })).toHaveAttribute("aria-pressed", "true");
  await cards.nth(1).getByLabel("Limit to marking").check();
  await expect(cards.nth(1).getByRole("row", { name: /Solar 20 2/ })).toBeVisible();
  await cards.nth(1).getByRole("button", { name: "Clear marking" }).click();
  await expect(cards.nth(1).getByRole("row", { name: /Solar 40 3/ })).toBeVisible();
});

test("creates a cross table with correct cell values, then undoes and redoes the change", async ({ page }) => {
  await connect(page);
  await page.getByLabel("Aggregation").selectOption("sum");
  await page.getByLabel("Visualization type").selectOption("pivot");
  await expect(page.getByRole("table", { name: "Cross table" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Mark North / Solar" })).toHaveText("20");
  await expect(page.getByRole("button", { name: "Mark South / Wind" })).toHaveText("5");
  await page.getByRole("button", { name: "Undo", exact: true }).click();
  await expect(page.getByRole("table", { name: "Group summary" })).toBeVisible();
  await page.getByRole("button", { name: "Redo", exact: true }).click();
  await expect(page.getByRole("button", { name: "Mark North / Solar" })).toHaveText("20");
});

test("uploads a CSV, aggregates duplicate rows, and previews row identity", async ({ page }) => {
  await connect(page);
  await page.getByLabel("Upload dataset").setInputFiles({
    name: "synthetic-parts.csv", mimeType: "text/csv",
    buffer: Buffer.from("station,counted\nA,4\nA,4\nB,9\n"),
  });
  const card = page.locator(".visualization-grid article").nth(1);
  await expect(card.getByRole("row", { name: /A 2 2/ })).toBeVisible();
  await page.getByLabel("Aggregation").selectOption("sum");
  await expect(card.getByRole("row", { name: /A 8 2/ })).toBeVisible();
  await card.getByRole("button", { name: "Preview source rows" }).click();
  await expect(card.getByRole("button", { name: "Mark source row 2", exact: true })).toBeVisible();
});

test("brush selects source rows from bars", async ({ page }) => {
  await connect(page);
  await page.getByRole("button", { name: "Brush selection" }).click();
  const chart = page.getByRole("img", { name: "Group summary chart" });
  await expect(chart).toBeVisible();
  const plot = await chart.boundingBox();
  if (!plot) throw new Error("Missing chart plot");
  const x = plot.x + 64 + (plot.width - 86) / 6;
  await page.mouse.move(x - 35, plot.y + 35);
  await page.mouse.down();
  await page.mouse.move(x + 35, plot.y + 200, { steps: 12 });
  await page.mouse.up();
  await expect(page.getByText("3 marked rows")).toBeVisible();
  await expect(page.getByRole("button", { name: "Mark group North" })).toHaveAttribute("aria-pressed", "true");
});

test("changes color encoding and applies category multiselect and a shared filter", async ({ page }) => {
  await connect(page);
  await page.getByLabel("Color by").selectOption("source");
  await expect(page.getByRole("row", { name: /North Solar 2 2/ })).toBeVisible();
  await page.getByLabel("Filter column").selectOption("source");
  await page.getByLabel("Filter operator").selectOption("in");
  await page.getByLabel("Filter values").selectOption(['"Wind"']);
  await expect(page.getByRole("row", { name: /North Wind 1 1/ })).toBeVisible();
  await expect(page.getByRole("row", { name: /North Solar/ })).toHaveCount(0);
  await page.getByLabel("New scheme name").fill("Wind only");
  await page.getByRole("button", { name: "Save filters as scheme" }).click();
  await page.getByRole("button", { name: "Add visualization" }).click();
  await page.getByLabel("Filtering scheme").selectOption({ label: "Wind only" });
  await expect(page.locator(".visualization-grid article").nth(1).getByRole("row", { name: /North 1 1/ })).toBeVisible();
});

test("opens the four API-backed synthetic example pages", async ({ page }, testInfo) => {
  await connect(page);
  await page.getByRole("group", { name: "Analysis tools" }).getByRole("button", { name: "Load example workspace" }).click();
  const pages = page.getByRole("navigation", { name: "Analysis pages" });
  for (const name of ["Overview", "Trend Analysis", "Detail Analysis", "Data Exploration"]) {
    await pages.getByRole("button", { name, exact: true }).click();
    await expect(page.getByRole("table").first()).toBeVisible();
  }
  await pages.getByRole("button", { name: "Overview", exact: true }).click();
  await expect(page.getByRole("img", { name: "Group summary chart" }).first()).toBeVisible();
  await expect(pages.getByRole("button", { name: "Overview", exact: true })).toHaveAttribute("aria-current", "page");
  const canvas = await page.locator(".visualization-grid").boundingBox();
  const tabBar = await pages.boundingBox();
  expect(canvas && tabBar && tabBar.y >= canvas.y + canvas.height).toBeTruthy();
  await page.screenshot({ path: testInfo.outputPath("example-workspace.png"), fullPage: true });
});

test("fills a Full HD workspace while keeping page navigation visible during scrolling", async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  await connect(page);
  await page.getByRole("button", { name: "Load example workspace" }).click();
  const tabs = page.getByRole("navigation", { name: "Analysis pages" });
  await expect(tabs.getByRole("button", { name: "Overview", exact: true })).toBeInViewport();
  const shell = await page.locator(".analysis-workspace").boundingBox();
  expect(shell?.width).toBeGreaterThan(1800);
  const body = page.locator(".analysis-layout");
  await expect.poll(() => body.evaluate((element) => element.scrollHeight > element.clientHeight)).toBe(true);
  await body.evaluate((element) => { element.scrollTop = element.scrollHeight; });
  await expect.poll(() => body.evaluate((element) => element.scrollTop)).toBeGreaterThan(0);
  await expect(tabs).toBeInViewport();
  await tabs.getByRole("button", { name: "Trend Analysis", exact: true }).click();
  await expect(tabs.getByRole("button", { name: "Trend Analysis", exact: true })).toHaveAttribute("aria-current", "page");
  await expect(page.getByRole("button", { name: "Edit Monthly usage" })).toBeInViewport();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(1920);
});

test("uses keyboard-accessible layout controls and restores resized cards", async ({ page }) => {
  await connect(page);
  const title = `Resized workspace ${Date.now()}`;
  await page.getByLabel("Analysis title").fill(title);
  const chart = page.locator(".visualization-grid article").first();
  await chart.getByText("Visualization actions").click();
  await chart.getByRole("button", { name: "Toggle width" }).click();
  await expect(chart).toHaveAttribute("data-span", "1");
  await chart.getByLabel("Chart height").focus();
  await page.keyboard.press("ArrowRight");
  await expect(chart).toHaveAttribute("style", /280px/);
  await page.getByRole("button", { name: "Save analysis" }).click();
  await expect(page.getByText("Saved revision 1")).toBeVisible();
  await connect(page);
  await page.getByLabel("Open analysis").selectOption({ label: title });
  await expect(chart).toHaveAttribute("data-span", "1");
  await expect(chart).toHaveAttribute("style", /280px/);
});

test("drills into a group and dynamically applies a document property", async ({ page }) => {
  await connect(page);
  await page.getByLabel("Aggregation").selectOption("sum");
  await page.getByLabel("Drill-down column").selectOption("source");
  await page.getByRole("button", { name: "Drill into North" }).click();
  await expect(page.getByRole("row", { name: /Solar 20 2/ })).toBeVisible();
  await page.getByRole("button", { name: "Drill up" }).click();
  await expect(page.getByRole("row", { name: /South 25 2/ })).toBeVisible();
  await page.getByText("Document properties", { exact: true }).click();
  await page.getByLabel("Property name", { exact: true }).fill("Energy source");
  await page.getByLabel("Property column").selectOption("source");
  await page.getByLabel("Property value", { exact: true }).fill("Solar");
  await page.getByRole("button", { name: "Add document property" }).click();
  await page.getByLabel("Bind property").selectOption({ label: "Energy source" });
  await expect(page.getByRole("row", { name: /South 20 1/ })).toBeVisible();
  await page.getByLabel("Bound property value").fill("Wind");
  await page.getByRole("button", { name: "Apply property value" }).click();
  await expect(page.getByRole("row", { name: /South 5 1/ })).toBeVisible();
});

test("restores an earlier version as a new revision and round-trips JSON", async ({ page }) => {
  await connect(page);
  const title = `Versioned analysis ${Date.now()}`;
  await page.getByLabel("Analysis title").fill(title);
  await page.getByRole("button", { name: "Save analysis" }).click();
  await expect(page.getByText("Saved revision 1")).toBeVisible();
  await page.getByLabel("Analysis title").fill("Edited version");
  await page.getByRole("button", { name: "Save analysis" }).click();
  await expect(page.getByText("Saved revision 2")).toBeVisible();
  await page.getByLabel("Version history").selectOption("1");
  await page.getByRole("button", { name: "Restore as draft" }).click();
  await expect(page.getByLabel("Analysis title")).toHaveValue(title);
  await page.getByRole("button", { name: "Save analysis" }).click();
  await expect(page.getByText("Saved revision 3")).toBeVisible();
  const ready = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export JSON" }).click();
  const content = await readFile((await (await ready).path())!);
  expect(JSON.parse(content.toString()).schema_version).toBe(1);
  await page.getByLabel("Import analysis JSON").setInputFiles({
    name: "analysis.json", mimeType: "application/json", buffer: content,
  });
  await expect(page.getByText("Imported analysis")).toBeVisible();
  await expect(page.getByLabel("Analysis title")).toHaveValue(title);
});

test("marks multiple individual rows and exports the exact source selection", async ({ page }) => {
  await connect(page);
  await page.getByRole("button", { name: "Preview source rows" }).click();
  await page.getByRole("button", { name: "Mark source row 1", exact: true }).click();
  await page.getByRole("button", { name: "Mark source row 5", exact: true }).click();
  await expect(page.getByText("2 marked rows")).toBeVisible();
  const ready = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export marked rows" }).click();
  const content = await readFile((await (await ready).path())!, "utf8");
  expect(content.split("\r\n")).toEqual(['"region","source","amount"', '"North","Solar","10"', '"South","Wind","5"']);
});

test("rejects invalid uploads and preserves the current workspace", async ({ page }) => {
  await connect(page);
  await page.getByLabel("Upload dataset").setInputFiles({
    name: "invalid.parquet", mimeType: "application/octet-stream", buffer: Buffer.from("not a Parquet file"),
  });
  await expect(page.getByRole("alert")).toHaveText("Invalid Parquet header");
  await expect(page.locator(".visualization-grid article")).toHaveCount(1);
  await expect(page.getByRole("row", { name: /North 3 3/ })).toBeVisible();
});

test("prevents another authenticated user from opening an owned document or uploaded data", async ({ page, request }) => {
  await connect(page);
  const title = `Private workspace ${Date.now()}`;
  await page.getByLabel("Analysis title").fill(title);
  const saved = page.waitForResponse((response) => response.url().endsWith("/api/v1/documents") && response.request().method() === "POST");
  await page.getByRole("button", { name: "Save analysis" }).click();
  const ownerDocument = await (await saved).json();
  expect(ownerDocument.analysis.title).toBe(title);

  const upload = page.waitForResponse((response) => response.url().endsWith("/api/v1/datasets/upload"));
  await page.getByLabel("Upload dataset").setInputFiles({
    name: "private-synthetic.csv", mimeType: "text/csv", buffer: Buffer.from("station,value\nX,3\nY,4\n"),
  });
  const ownerUpload = await (await upload).json();
  expect(ownerUpload.id).toMatch(/^upload_/);
  await connect(page, "synthetic-visitor-token");
  await expect(page.getByLabel("Open analysis").getByRole("option", { name: title })).toHaveCount(0);
  const visitor = { Authorization: "Bearer synthetic-visitor-token" };
  expect((await request.get(`/api/v1/documents/${ownerDocument.id}`, { headers: visitor })).status()).toBe(404);
  expect((await request.post("/api/v1/query", {
    headers: visitor, data: { dataset_id: ownerUpload.id, aggregation: "count_rows" },
  })).status()).toBe(404);
});

test("clicking a chart bar replaces the current marked row set", async ({ page }) => {
  await connect(page);
  await page.getByRole("button", { name: "Mark group South" }).click();
  await expect(page.getByText("2 marked rows")).toBeVisible();
  const plot = await page.getByRole("img", { name: "Group summary chart" }).boundingBox();
  if (!plot) throw new Error("Missing bar chart");
  const x = plot.x + 64 + (plot.width - 86) / 6;
  await page.mouse.click(x, plot.y + 120);
  await expect(page.getByText("3 marked rows")).toBeVisible();
  await expect(page.getByRole("button", { name: "Mark group North" })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("button", { name: "Mark group South" })).toHaveAttribute("aria-pressed", "false");
});

test("reorders visualizations by drag and restores a deleted page with Undo", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 1650 });
  await connect(page);
  await page.getByLabel("Visualization title").fill("First chart");
  await page.getByRole("button", { name: "Add visualization" }).click();
  await page.getByLabel("Visualization title").fill("Second chart");
  const cards = page.locator(".visualization-grid article");
  await expect(cards.nth(1).getByRole("row", { name: /North 3 3/ })).toBeVisible();
  await expect(cards.locator("canvas")).toHaveCount(2);
  await cards.nth(1).getByRole("button", { name: "Edit Second chart" }).dragTo(cards.first(), {
    targetPosition: { x: 32, y: 24 },
  });
  await expect(cards.first().getByRole("button", { name: "Edit Second chart" })).toBeVisible();
  await page.getByRole("button", { name: "Add page" }).click();
  await page.getByLabel("Page name").fill("Temporary page");
  const tabs = page.getByRole("navigation", { name: "Analysis pages" });
  const pageTabs = tabs.getByRole("group", { name: "Page tabs" });
  const pageActions = tabs.getByRole("group", { name: "Manage pages" });
  const deletePage = pageActions.getByRole("button", { name: "Delete page" });
  await expect(pageActions.getByRole("button", { name: "Add page" })).toBeVisible();
  await expect(pageTabs.getByRole("button", { name: "Delete page" })).toHaveCount(0);
  const dialog = page.getByRole("dialog", { name: "Delete page?" });
  await deletePage.click();
  await expect(dialog).toContainText("Temporary page");
  await expect(dialog.getByRole("button", { name: "Cancel" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(dialog).not.toBeVisible();
  await expect(deletePage).toBeFocused();
  await expect(pageTabs.getByRole("button", { name: "Temporary page" })).toHaveAttribute("aria-current", "page");
  await deletePage.click();
  await dialog.getByRole("button", { name: "Delete page" }).click();
  await expect(dialog).not.toBeVisible();
  await expect(pageTabs.getByRole("button", { name: "Temporary page" })).toHaveCount(0);
  await expect(pageTabs.getByRole("button", { name: "Page 1" })).toHaveAttribute("aria-current", "page");
  await expect(deletePage).toBeDisabled();
  await page.getByRole("button", { name: "Undo", exact: true }).click();
  await expect(pageTabs.getByRole("button", { name: "Temporary page" })).toBeVisible();
});

test("replaces a visual source and applies an immutable column conversion", async ({ page }) => {
  await connect(page);
  await page.getByLabel("Replace active data source").setInputFiles({
    name: "replacement-demo.csv", mimeType: "text/csv",
    buffer: Buffer.from("station,value\nA,4\nA,5\nB,7\n"),
  });
  await expect(page.locator(".visualization-grid article")).toHaveCount(1);
  await expect(page.getByRole("row", { name: /A 2 2/ })).toBeVisible();
  const source = page.getByLabel("Data source", { exact: true });
  const before = await source.inputValue();
  await page.getByText("Column data type", { exact: true }).click();
  await page.getByLabel("Column to convert").selectOption("value");
  await page.getByLabel("Convert to").selectOption("text");
  await page.getByRole("button", { name: "Convert column" }).click();
  await expect(source).not.toHaveValue(before);
  await expect(page.getByRole("row", { name: /A 2 2/ })).toBeVisible();
  await expect(page.getByRole("combobox", { name: "Measure", exact: true })).toHaveCount(0);
});

test("encodes scatter size and shape against the selected measurements", async ({ page }) => {
  await connect(page);
  await page.getByLabel("Data source", { exact: true }).selectOption("energy_workspace");
  await page.getByLabel("Visualization type").selectOption("scatter");
  await page.getByLabel("Chart X axis").selectOption("capacity");
  await page.getByLabel("Aggregation").selectOption("sum");
  await page.getByLabel("Chart Y axis").selectOption("usage");
  await page.getByLabel("Size by").selectOption("usage");
  await page.getByLabel("Shape by").selectOption("source");
  const finished = page.waitForResponse(async (response) => {
    if (!response.url().endsWith("/api/v1/query") || !response.ok()) return false;
    const body = response.request().postDataJSON();
    return body.shape_by === "source" && body.size_by === "capacity";
  });
  await page.getByLabel("Size by").selectOption("capacity");
  const data = await (await finished).json();
  const point = data.rows.find((row: { group: number; shape: string }) => row.group === 16 && row.shape === "Solar");
  expect(point).toMatchObject({ value: 26, size: 16 });
});

test("keeps named marking schemes isolated within the session", async ({ page }) => {
  await connect(page);
  await page.getByRole("button", { name: "Mark group North" }).click();
  await expect(page.getByText("3 marked rows")).toBeVisible();
  await page.getByLabel("New marking name").fill("South selection");
  await page.getByRole("button", { name: "Add marking scheme" }).click();
  await expect(page.getByText("0 marked rows")).toBeVisible();
  await page.getByRole("button", { name: "Mark group South" }).click();
  await expect(page.getByText("2 marked rows")).toBeVisible();
  await page.getByLabel("Marking scheme", { exact: true }).selectOption("Default");
  await expect(page.getByText("3 marked rows")).toBeVisible();
});
