import { expect, test } from "@playwright/test";

const median = (sorted) => (sorted[4] + sorted[5]) / 2;
const report = (values) => {
  const sorted = [...values].sort((a, b) => a - b);
  return { p50_ms: median(sorted), p95_ms: sorted[Math.ceil(sorted.length * 0.95) - 1] };
};

test("renders aggregate points and emits both click and brush group keys", async ({ page, browser }, testInfo) => {
  const initial = [];
  for (let trial = 0; trial < 10; trial++) {
    await page.goto("/");
    await expect(page.getByRole("status")).toHaveText("Chart ready");
    initial.push(await page.evaluate(() => window.benchmark.initialRender));
  }

  const repeats = await page.evaluate(async () => {
    const values = [];
    for (let trial = 0; trial < 10; trial++) values.push(await window.benchmark.measureRender());
    return values;
  });
  console.log(JSON.stringify({ chromium: browser.version(), trials: 10, initial: report(initial), repeated: report(repeats) }));

  const bounds = await page.locator("#chart").boundingBox();
  const [left, top] = await page.evaluate(() => window.benchmark.firstPoint());
  const x = bounds.x + left;
  const y = bounds.y + top;
  await page.mouse.click(x, y);
  await expect(page.getByRole("status")).toHaveText("Selected region-0:source-0");

  await page.evaluate(() => window.benchmark.enableBrush());
  await page.mouse.move(x - 6, y - 6);
  await page.mouse.down();
  await page.mouse.move(x + 6, y + 6, { steps: 3 });
  await page.mouse.up();
  await expect(page.getByRole("status")).toHaveText("Brush selected region-0:source-0");
  await page.screenshot({ path: testInfo.outputPath("echarts-poc.png") });
});
