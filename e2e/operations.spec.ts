import { expect, test } from "../frontend/node_modules/@playwright/test";

test("shows failed refresh and adopts a later snapshot published by the owner", async ({ page }) => {
  await page.goto("/demo");
  await page.getByLabel("Synthetic demo token").fill("synthetic-e2e-token");
  await page.getByRole("button", { name: "Connect" }).click();
  await expect(page.getByRole("row", { name: /North 3 3/ })).toBeVisible();
  const response = page.waitForResponse((reply) => reply.url().endsWith("/api/v1/datasets/upload") && reply.status() === 201);
  await page.getByLabel("Upload dataset").setInputFiles({
    name: "operations-refresh.csv", mimeType: "text/csv", buffer: Buffer.from("station,value\nA,3\n"),
  });
  const dataset = await (await response).json();
  await expect(page.getByRole("row", { name: /A 1 1/ })).toBeVisible();
  await page.getByRole("combobox", { name: "Aggregation", exact: true }).selectOption("sum");
  await page.getByText("Data freshness", { exact: true }).click();
  await expect(page.getByText("No refresh runs recorded.")).toBeVisible();
  await page.getByLabel("Refresh active file source").setInputFiles({
    name: "operations-rejected.csv", mimeType: "text/csv", buffer: Buffer.from("station,unknown\nA,9\n"),
  });
  await expect(page.getByRole("list", { name: "Refresh runs" }).getByText(/Input rejected/)).toBeVisible();
  await expect(page.getByRole("row", { name: /A 3 1/ })).toBeVisible();

  const uploaded = await page.request.post("/api/v1/datasets/upload", {
    headers: { Authorization: "Bearer synthetic-e2e-token", "X-Dataset-Name": "operations-next.csv",
      "X-Dataset-Format": "csv", "X-Refresh-Dataset": dataset.id },
    data: Buffer.from("station,value\nA,12\n"),
  });
  expect(uploaded.status()).toBe(201);
  await page.getByRole("button", { name: "Check refresh history" }).click();
  await expect(page.getByText(/Latest successful refresh/)).toBeVisible();
  await page.getByRole("button", { name: "Use latest snapshot" }).click();
  await expect(page.getByRole("row", { name: /A 12 1/ })).toBeVisible();
  await expect(page.getByRole("combobox", { name: "Aggregation", exact: true })).toHaveValue("sum");
});
