// W05 browser tests: the form runs against the real prototype server.
import { defineConfig } from "@playwright/test";
import { tmpdir } from "node:os";
import { join } from "node:path";

process.env.EQ_E2E_DATA ??= join(tmpdir(), `eq-quote-form-e2e-${Date.now()}`);
const python = process.env.PYTHON ?? "python3";

export default defineConfig({
  testDir: "tests",
  workers: 1,
  timeout: 60_000,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:8765",
    browserName: "chromium",
    locale: "en-US",
    timezoneId: "America/Chicago",
    viewport: { width: 1280, height: 800 },
  },
  webServer: {
    command: `"${python}" -m portal --port 8765 --data "${process.env.EQ_E2E_DATA}"`,
    cwd: "..",
    url: "http://127.0.0.1:8765/api/v1/healthz",
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
