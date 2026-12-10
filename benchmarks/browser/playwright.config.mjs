import { defineConfig } from "@playwright/test";

export default defineConfig({
  testMatch: "echarts.spec.mjs",
  use: { baseURL: "http://127.0.0.1:5175", viewport: { width: 1100, height: 650 } },
  webServer: { command: "npm run dev", url: "http://127.0.0.1:5175" },
});
