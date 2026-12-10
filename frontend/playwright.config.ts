import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "../e2e",
  use: { baseURL: "http://127.0.0.1:5173" },
  webServer: [
    {
      command: "python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000",
      cwd: "..",
      url: "http://127.0.0.1:8000/api/health",
    },
    {
      command: "npm run dev",
      url: "http://127.0.0.1:5173",
    },
  ],
});
