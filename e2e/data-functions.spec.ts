import { expect, test } from "../frontend/node_modules/@playwright/test";

test("runs a registered Python function and visualizes its result", async ({ page }) => {
  await page.goto("/demo");
  await page.getByLabel("Synthetic demo token").fill("synthetic-e2e-token");
  await page.getByRole("button", { name: "Connect" }).click();
  await expect(page.getByRole("row", { name: /North 3 3/ })).toBeVisible();
  await page.getByText("Data functions", { exact: true }).click();
  await page.getByLabel("Registered function").selectOption("robust_outliers@1.0.0");
  await page.getByRole("combobox", { name: "Input value", exact: true }).selectOption("amount");
  await page.getByRole("button", { name: "Run data function", exact: true }).click();
  await expect(page.getByText("Registered Robust outlier scores", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Visualize function result", exact: true }).click();
  await expect(page.getByRole("combobox", { name: "Data source", exact: true }).locator("option:checked"))
    .toHaveText("Robust outlier scores");
  await expect(page.getByRole("row", { name: /10 2 2/ })).toBeVisible();
});
