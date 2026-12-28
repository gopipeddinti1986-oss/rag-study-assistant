import { defineConfig } from "@playwright/test";
import { existsSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import process from "node:process";

process.env.STUDY_TEST_OUTBOX ??= mkdtempSync(join(tmpdir(), "study-mail-"));

const windows = existsSync("../backend/.venv/Scripts/python.exe");
const python = windows ? ".venv\\Scripts\\python.exe" : ".venv/bin/python";

export default defineConfig({
  testDir: "release",
  workers: 1,
  timeout: 120000,
  expect: { timeout: 20000 },
  use: { actionTimeout: 20000, baseURL: "http://127.0.0.1:5194",
    channel: existsSync("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe") ? "msedge" : undefined },
  webServer: [
    { cwd: "../backend", command: python + " -c \"import runpy; runpy.run_path('tests/release_server.py', run_name='__main__')\"",
      url: "http://127.0.0.1:8194/health", timeout: 180000, stdout: "pipe" },
    { command: "npm run build -- --outDir test-results-build && npm run preview -- --outDir test-results-build --host 127.0.0.1 --port 5194 --strictPort",
      env: { VITE_API_URL: "http://127.0.0.1:8194" }, url: "http://127.0.0.1:5194", timeout: 90000 },
  ],
});
