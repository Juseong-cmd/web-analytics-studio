import { fileURLToPath } from "node:url";
import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "../e2e",
  use: { baseURL: "http://127.0.0.1:5173" },
  webServer: [
    {
      command: "python -m uvicorn backend.app.demo:create_demo_from_env --factory --host 127.0.0.1 --port 8000",
      cwd: "..",
      env: { WAS_DEMO_TOKEN: "synthetic-e2e-token", WAS_DEMO_VISITOR_TOKEN: "synthetic-visitor-token",
        WAS_UPLOAD_ROOT: fileURLToPath(new URL("./test-results/uploads/", import.meta.url)) },
      url: "http://127.0.0.1:8000/api/health",
    },
    {
      command: "npm run dev",
      env: { VITE_ENABLE_SYNTHETIC_DEMO: "1" },
      url: "http://127.0.0.1:5173",
    },
  ],
});
