import { expect, test, type Page } from "../frontend/node_modules/@playwright/test";

async function connect(page: Page, token = "synthetic-e2e-token", url = "/demo") {
  await page.goto(url);
  await page.getByLabel("Synthetic demo token").fill(token);
  await page.getByRole("button", { name: "Connect" }).click();
  await expect(page.getByLabel("Analysis title")).toBeVisible();
}

test("validates and persists calculated columns and aggregate expressions", async ({ page }) => {
  await connect(page);
  await page.getByText("Calculations", { exact: true }).click();
  await page.getByRole("textbox", { name: "Formula", exact: true }).fill("sum(missing)");
  await expect(page.getByText("Unknown column", { exact: false })).toBeVisible();
  await expect(page.getByRole("button", { name: "Apply expression" })).toBeDisabled();
  await page.getByLabel("Calculation type").selectOption("column");
  await page.getByLabel("Calculated column name").fill("doubled");
  await page.getByRole("textbox", { name: "Formula", exact: true }).fill("coalesce(amount, 0) * 2");
  await page.getByRole("button", { name: "Add calculated column" }).click();
  await page.getByLabel("Calculation type").selectOption("aggregate");
  await page.getByRole("textbox", { name: "Formula", exact: true }).fill("sum(doubled) / count_rows()");
  await page.getByRole("button", { name: "Apply expression" }).click();
  const north = page.getByRole("table", { name: "Group summary" }).getByRole("row", { name: /North/ });
  await expect(north.getByRole("cell").first()).toHaveText("13.333333333333334");
  const title = `Calculated summary ${Date.now()}`;
  await page.getByLabel("Analysis title").fill(title);
  await page.getByRole("button", { name: "Save analysis" }).click();
  await expect(page.getByText("Saved revision 1")).toBeVisible();
  await connect(page);
  await page.getByLabel("Open analysis").selectOption({ label: title });
  await expect(north.getByRole("cell").first()).toHaveText("13.333333333333334");
  await page.getByText("Calculations", { exact: true }).click();
  await page.getByRole("button", { name: "Edit doubled" }).click();
  await page.getByRole("textbox", { name: "Formula", exact: true }).fill("coalesce(amount, 0) * 3");
  await page.getByRole("button", { name: "Update calculated column" }).click();
  await expect(north.getByRole("cell").first()).toHaveText("20");
});

test("renders six advanced charts with computed results and recalculates pivot totals", async ({ page }, testInfo) => {
  await connect(page);
  const type = page.getByLabel("Visualization type");
  await type.selectOption("histogram");
  await page.getByLabel("Histogram bins").selectOption("4");
  await expect(page.getByRole("img", { name: "histogram chart" })).toBeVisible();
  const summary = page.getByRole("table", { name: "Group summary" });
  await expect(summary.getByRole("row")).toHaveCount(5);
  await expect(summary.getByRole("row", { name: /10 – 15/ }).getByRole("cell").first()).toHaveText("2");

  await type.selectOption("boxplot");
  await expect(page.getByRole("img", { name: "boxplot chart" })).toBeVisible();
  await expect(summary.getByText("0 / 5 / 10 / 10 / 10", { exact: true })).toBeVisible();
  await type.selectOption("heatmap");
  await page.getByRole("combobox", { name: "Aggregation", exact: true }).selectOption("sum");
  await expect(page.getByRole("img", { name: "heatmap chart" })).toBeVisible();
  await expect(summary.getByRole("row", { name: /South Wind 5 1/ })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath("advanced-heatmap.png"), fullPage: true });
  await type.selectOption("treemap");
  await expect(page.getByRole("img", { name: "treemap chart" })).toBeVisible();
  await expect(summary.getByRole("row", { name: /South 25 2/ })).toBeVisible();
  await type.selectOption("trellis");
  await expect(page.locator(".trellis-grid").getByRole("heading", { name: "Wind" })).toBeVisible();
  await type.selectOption("combo");
  await expect(page.getByRole("img", { name: "combo chart" })).toBeVisible();
  await expect(summary.getByRole("row", { name: /South 25 25 2/ })).toBeVisible();
  await page.getByText("Chart display", { exact: true }).click();
  await page.getByLabel("Highlight values at or above").fill("24");
  await expect(summary.getByRole("row", { name: /South/ }).locator('td[data-emphasized="true"]')).toHaveText("25");

  await type.selectOption("pivot");
  await page.getByRole("combobox", { name: "Aggregation", exact: true }).selectOption("avg");
  await page.getByLabel("Show pivot totals").check();
  const pivot = page.getByRole("table", { name: "Cross table" });
  await expect(pivot.getByRole("row", { name: /^South/ }).getByRole("cell").last()).toHaveText("12.5");
  await expect(pivot.getByRole("row", { name: /^Total/ }).getByRole("cell").last()).toHaveText("9");
});

test("shares a link with a viewer, locks private data and clears the document after revocation", async ({ page, browser }) => {
  await connect(page);
  await page.getByLabel("Upload dataset").setInputFiles({
    name: "restricted-synthetic-measures.csv", mimeType: "text/csv", buffer: Buffer.from("group,amount\nA,200\nB,400\n"),
  });
  await expect(page.getByText("Registered restricted-synthetic-measures.csv")).toBeVisible();
  const title = `Shared summary ${Date.now()}`;
  await page.getByLabel("Analysis title").fill(title);
  await page.getByRole("button", { name: "Save analysis" }).click();
  await page.getByRole("button", { name: "Share analysis" }).click();
  const sharingPanel = page.getByRole("region", { name: "Document sharing" });
  await expect(sharingPanel).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await sharingPanel.getByLabel("User subject").fill("visitor");
  await sharingPanel.getByRole("button", { name: "Save access" }).click();
  await expect(page.getByText("Access saved.")).toBeVisible();
  const link = await page.getByLabel("Analysis link").inputValue();
  const visitor = await browser.newContext();
  try {
    const shared = await visitor.newPage();
    await connect(shared, "synthetic-visitor-token", link);
    await expect(shared.getByLabel("Analysis title")).toHaveValue(title);
    await expect(shared.getByText("Visualization locked · Dataset access required")).toBeVisible();
    await expect(shared.getByRole("row", { name: /North 3 3/ })).toBeVisible();
    await expect(shared.getByText("restricted-synthetic-measures.csv")).toHaveCount(0);
    await expect(shared.getByRole("button", { name: "Save analysis" })).toBeDisabled();
    await expect(shared.getByRole("button", { name: "Export JSON" })).toBeDisabled();
    await page.getByRole("button", { name: "Revoke access for visitor" }).click();
    await expect(page.getByText("Access revoked.")).toBeVisible();
    await shared.evaluate(() => window.dispatchEvent(new Event("focus")));
    await expect(shared.getByText("Analysis access has ended.")).toBeVisible();
    await expect(shared.getByLabel("Analysis title")).toHaveValue("Untitled analysis");
  } finally {
    await visitor.close();
  }
});
