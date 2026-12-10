import { expect, test } from "../frontend/node_modules/@playwright/test";

test("renders a stable synthetic bar chart in macOS Chromium", async ({ page }) => {
  test.skip(process.platform !== "darwin", "Reference pixels are recorded on macOS");
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/demo");
  await page.getByLabel("Synthetic demo token").fill("synthetic-e2e-token");
  await page.getByRole("button", { name: "Connect" }).click();
  await expect(page.getByRole("row", { name: /North 3 3/ })).toBeVisible();
  const chart = page.getByRole("img", { name: "Group summary chart" });
  await expect(chart.locator("canvas")).toBeVisible();
  await expect(chart).toHaveScreenshot("energy-bars.png", { maxDiffPixelRatio: 0.02 });
});
