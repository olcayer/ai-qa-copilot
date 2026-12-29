import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "../../tests/e2e",
  tsconfig: "../../tests/e2e/tsconfig.json",
  use: { baseURL: process.env.QA_TEST_URL || "http://127.0.0.1:3000" },
  webServer: process.env.QA_TEST_URL ? undefined : [
    {
      cwd: "../..",
      command: process.platform === "win32"
        ? ".venv\\Scripts\\python.exe -m uvicorn apps.api.app.main:app"
        : ".venv/bin/python -m uvicorn apps.api.app.main:app",
      url: "http://127.0.0.1:8000/health/ready",
      reuseExistingServer: true,
    },
    { command: "npm run start", url: "http://127.0.0.1:3000", reuseExistingServer: true },
  ],
});
