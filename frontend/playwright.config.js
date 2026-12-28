import { defineConfig } from "@playwright/test";
import { existsSync } from "node:fs";

const edge = existsSync("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe");
export default defineConfig({
  testDir: "e2e",
  workers: 1,
  timeout: 45000,
  use: { baseURL: "http://127.0.0.1:5183", channel: edge ? "msedge" : undefined,
    viewport: { width: 1360, height: 900 }, screenshot: "only-on-failure" },
  webServer: {
    command: "npm run dev -- --host 127.0.0.1 --port 5183 --strictPort --bypass-lock",
    url: "http://127.0.0.1:5183",
    env: { VITE_API_URL: "http://127.0.0.1:5183/mock-api" },
    timeout: 90000,
  },
});
