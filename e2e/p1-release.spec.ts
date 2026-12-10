import { readFile } from "node:fs/promises";
import { expect, test, type Page } from "../frontend/node_modules/@playwright/test";

async function connect(page: Page) {
  await page.goto("/demo");
  await page.getByLabel("Synthetic demo token").fill("synthetic-e2e-token");
  await page.getByRole("button", { name: "Connect" }).click();
  await expect(page.getByRole("row", { name: /North 3 3/ })).toBeVisible();
}

test("persists safe rich text and exports current analytics", async ({ page }) => {
  await connect(page);
  await page.getByRole("button", { name: "Add text widget" }).click();
  await page.getByText("Edit text widget", { exact: true }).click();
  await page.getByRole("textbox", { name: "Widget title" }).fill("Run notes");
  await page.getByRole("textbox", { name: "Widget text" }).fill("**Approved**\n\n<b>Synthetic text</b>");
  await expect(page.locator(".text-widget strong")).toHaveText("Approved");
  await expect(page.locator(".text-widget b")).toHaveCount(0);
  await expect(page.getByText("<b>Synthetic text</b>", { exact: true })).toBeVisible();
  const [download] = await Promise.all([
    page.waitForEvent("download"), page.getByRole("button", { name: "Export results", exact: true }).click(),
  ]);
  expect(await readFile((await download.path())!, "utf8")).toContain('"North","3","3"');
  const title = `Release workspace ${Date.now()}`;
  await page.getByLabel("Analysis title").fill(title);
  await page.getByRole("button", { name: "Save analysis" }).click();
  await expect(page.getByText("Saved revision 1")).toBeVisible();
  await connect(page);
  await page.getByLabel("Open analysis").selectOption({ label: title });
  await expect(page.getByRole("heading", { name: "Run notes" })).toBeVisible();
  await expect(page.locator(".text-widget strong")).toHaveText("Approved");
});

test("propagates marking and limit across authorized related datasets", async ({ page }) => {
  await connect(page);
  await page.getByRole("button", { name: "Add visualization" }).click();
  await page.getByRole("combobox", { name: "Data source", exact: true }).selectOption("energy_workspace");
  await page.getByRole("combobox", { name: "Group by", exact: true }).selectOption("region");
  await page.getByText("Data relationship", { exact: true }).click();
  await page.getByRole("combobox", { name: "Relationship source" }).selectOption({ label: "Synthetic energy readings · Synthetic energy readings" });
  await page.getByRole("combobox", { name: "Source key" }).selectOption("region");
  await page.getByRole("combobox", { name: "Target key" }).selectOption("region");
  await page.getByRole("button", { name: "Link data" }).click();
  const cards = page.locator(".visualization-grid article");
  await cards.first().getByRole("button", { name: "Mark group North" }).click();
  await expect(cards.nth(1).getByRole("row", { name: /North 12 12/ })).toHaveAttribute("data-marked", "true");
  await expect(cards.nth(1).getByRole("row", { name: /West 12 12/ })).toBeVisible();
  await cards.first().getByLabel("Limit to marking").check();
  await expect(cards.nth(1).getByRole("table", { name: "Group summary" }).getByRole("row")).toHaveCount(2);
  await expect(cards.nth(1).getByRole("row", { name: /North 12 12/ })).toBeVisible();
  await expect(cards.nth(1).getByRole("row", { name: /West/ })).toHaveCount(0);
});

test("refreshes the active file snapshot without losing query settings", async ({ page }) => {
  await connect(page);
  await page.getByLabel("Upload dataset").setInputFiles({
    name: "synthetic-refresh.csv", mimeType: "text/csv", buffer: Buffer.from("region,amount\nA,3\nB,4\n"),
  });
  await expect(page.getByRole("row", { name: /A 1 1/ })).toBeVisible();
  await page.getByRole("combobox", { name: "Aggregation", exact: true }).selectOption("sum");
  await expect(page.getByRole("row", { name: /A 3 1/ })).toBeVisible();
  await page.getByLabel("Refresh active file source").setInputFiles({
    name: "synthetic-revision.csv", mimeType: "text/csv", buffer: Buffer.from("region,amount\nA,7\nB,10\n"),
  });
  await expect(page.getByRole("row", { name: /A 7 1/ })).toBeVisible();
  await expect(page.getByRole("combobox", { name: "Aggregation", exact: true })).toHaveValue("sum");
  await page.getByRole("button", { name: "Undo", exact: true }).click();
  await expect(page.getByRole("row", { name: /A 3 1/ })).toBeVisible();
});

test("marks an exact histogram bin, limits to it and clears selection", async ({ page }) => {
  await connect(page);
  await page.getByRole("combobox", { name: "Visualization type" }).selectOption("histogram");
  await page.getByRole("combobox", { name: "Histogram bins" }).selectOption("4");
  await page.getByRole("button", { name: "Mark bin 10 – 15", exact: true }).click();
  await expect(page.getByText("2 marked rows", { exact: true })).toBeVisible();
  await page.getByLabel("Limit to marking").check();
  await expect(page.getByRole("button", { name: "Mark bin 10 – 10", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Clear marking" }).click();
  await expect(page.getByText("0 marked rows", { exact: true })).toBeVisible();
});

test("drills through two levels and styles current values with ordered rules", async ({ page }) => {
  await connect(page);
  await page.getByRole("combobox", { name: "Data source", exact: true }).selectOption("energy_workspace");
  await expect(page.getByRole("row", { name: /2025-01-01 6 6/ })).toBeVisible();
  await page.getByRole("combobox", { name: "Drill-down column" }).selectOption("region");
  await page.getByRole("combobox", { name: "Next hierarchy level" }).selectOption("source");
  await page.getByRole("button", { name: "Drill into 2025-01-01" }).click();
  await expect(page.getByRole("row", { name: /North 2 2/ })).toBeVisible();
  await page.getByRole("button", { name: "Drill into North" }).click();
  await expect(page.getByRole("row", { name: /Solar 1 1/ })).toBeVisible();
  await page.getByText("Chart display", { exact: true }).click();
  await page.getByRole("button", { name: "Add formatting rule" }).click();
  await page.getByRole("spinbutton", { name: "Rule value" }).fill("1");
  await page.getByRole("combobox", { name: "Rule tone" }).selectOption("green");
  await expect(page.getByRole("row", { name: /Solar 1 1/ }).locator('td[data-tone="green"]')).toHaveText("1");
  await page.getByRole("button", { name: "Drill up" }).click();
  await expect(page.getByRole("row", { name: /North 2 2/ })).toBeVisible();
});
