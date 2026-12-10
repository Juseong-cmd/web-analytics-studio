import { expect, test } from "../frontend/node_modules/@playwright/test";

test("a synthetic workspace queries changing groups, measures and filters", async ({ page }, testInfo) => {
  await page.goto("/demo");
  await page.getByLabel("Synthetic demo token").fill("synthetic-e2e-token");
  await page.getByRole("button", { name: "Connect" }).click();
  await expect(page.getByRole("cell", { name: "3", exact: true }).first()).toBeVisible();
  await page.getByLabel("Aggregation").selectOption("sum");
  await expect(page.getByRole("row", { name: "North 20 3" })).toBeVisible();
  await expect(page.getByRole("row", { name: "South 25 2" })).toBeVisible();

  await page.getByLabel("Group by").selectOption("source");
  await expect(page.getByRole("row", { name: "Solar 40 3" })).toBeVisible();
  await page.getByLabel("Group by").selectOption("region");
  await page.getByLabel("Filter column").selectOption("source");
  await page.getByLabel("Filter equals").fill("Wind");
  await expect(page.getByRole("row", { name: "South 5 1" })).toBeVisible();

  await page.getByRole("button", { name: "Run query" }).click();
  await expect(page.getByRole("status")).toContainText("Cache: hit");
  await expect(page.getByRole("img", { name: "Group summary chart" })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath("analysis-workspace.png"), fullPage: true });
});

test("the workspace asks for authentication without a delegated credential", async ({ page }) => {
  await page.goto("/analysis");
  await expect(page.getByRole("alert")).toHaveText("Authentication required.");
  await expect(page.getByRole("table")).toHaveCount(0);
});
