import { expect, test } from "../frontend/node_modules/@playwright/test";

test("connects the React page to the FastAPI health endpoint", async ({ page }, testInfo) => {
  const health = page.waitForResponse((response) => response.url().endsWith("/api/health"));
  await page.goto("/");
  const response = await health;

  expect(response.ok()).toBe(true);
  expect(await response.json()).toEqual({ status: "ok" });
  await expect(page.getByRole("heading", { name: "Web Analytics Studio" })).toBeVisible();
  await expect(page.getByRole("status")).toHaveText("API connected");
  await page.screenshot({ path: testInfo.outputPath("bootstrap.png") });
});

test("displays an unavailable state when the API fails", async ({ page }) => {
  await page.route("**/api/health", (route) => route.fulfill({ status: 503 }));
  await page.goto("/");
  await expect(page.getByRole("status")).toHaveText("API unavailable");
});
