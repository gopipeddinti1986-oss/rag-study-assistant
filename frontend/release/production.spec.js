import { test, expect } from "@playwright/test";
import { Buffer } from "node:buffer";
import { randomUUID } from "node:crypto";
import { existsSync, readFileSync, unlinkSync } from "node:fs";
import { join } from "node:path";
import process from "node:process";

test("study from registration through logout with the real local API", async ({ page }) => {
  const id = randomUUID();
  const email = id + "@example.org";
  const button = name => page.getByRole("button", { name, exact: true });
  const navigate = name => page.getByRole("navigation").getByRole("link", { name, exact: true }).click();
  const file = "Measurement.txt";
  const quote = "The SI unit of energy is the joule.";
  const hosted = process.env.STUDY_HOSTED_QA === "1";
  const failures = [];
  page.on("pageerror", error => failures.push(error.name));
  page.on("response", response => {
    if (response.status() >= 400) failures.push(new URL(response.url()).pathname + " " + response.status());
  });

  await page.goto("/signup");
  console.log("Signup load ms", await page.evaluate(() => performance.getEntriesByType("navigation")[0].loadEventEnd));
  await page.getByLabel("Full name").fill("Release Student");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("New password", { exact: true }).fill(id);
  await button("Create account").click();
  await expect(page).toHaveURL(/login$/);
  await page.getByRole("link", { name: "Forgot password?" }).click();
  await page.getByLabel("Account email").fill(email);
  await button("Email a reset link").click();
  await expect(page).toHaveURL(/login$/);
  const mail = join(process.env.STUDY_TEST_OUTBOX, "reset.txt");
  await expect.poll(() => existsSync(mail) && readFileSync(mail, "utf8").includes("#token=")).toBe(true);
  const link = new URL(readFileSync(mail, "utf8"));
  unlinkSync(mail);
  expect(link.origin).toBe("http://127.0.0.1:5194");
  await page.goto(link.href);
  await expect(page).toHaveURL(/reset-password$/);
  const updated = randomUUID();
  await page.getByLabel("New password", { exact: true }).fill(updated);
  await button("Change password").click();
  await expect(page).toHaveURL(/login$/);
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(updated);
  await button("Sign in").click();
  await expect(page.getByText("Quick actions")).toBeVisible();
  await navigate("Documents");
  await button("Upload document").click();
  await page.getByLabel("Choose a document").setInputFiles({ name: file, mimeType: "text/plain", buffer: Buffer.from(quote) });
  const started = Date.now();
  await button("Upload file").click();
  await expect(page.getByText("ready", { exact: true })).toBeVisible({ timeout: 45000 });
  console.log("Upload to visible ready ms", Date.now() - started);
  await navigate("AI Chat");
  await page.getByLabel("Study question").fill("What is the SI unit of energy?");
  await button("Ask").click();
  await page.getByText("Sources (1)").click();
  await page.getByRole("button", { name: /Measurement.txt/ }).click();
  await expect(page.getByRole("dialog").getByText(quote)).toBeVisible();
  await page.keyboard.press("Escape");
  await page.reload();
  await expect(page.getByText(hosted ? /joule.*\[S1\]/i : quote + " [S1]")).toBeVisible();

  for (const area of ["Quizzes", "Flashcards", "Study Notes"]) {
    await navigate(area);
    const title = new RegExp("^" + area + "$", "i");
    await expect(page.getByRole("heading", { level: 1, name: title, exact: true })).toBeVisible();
    await page.getByRole("checkbox", { name: file, exact: true }).check();
    if (area === "Quizzes") {
      await page.getByLabel("Question type").selectOption("true_false");
      await page.getByLabel("Questions", { exact: true }).fill("1");
    }
    if (area === "Flashcards") await page.getByLabel("Cards", { exact: true }).fill("1");
    await button("Generate").click();
    if (area === "Quizzes") {
      await page.getByLabel("True", { exact: true }).check();
      await button("Submit quiz").click();
      await expect(page.getByText(hosted ? /Score [01] \/ 1/ : "Score 1 / 1")).toBeVisible();
    } else if (area === "Flashcards") {
      await button("Show answer").click();
      await button("Correct").click();
      await expect(page.getByText(/1 correct · 0 incorrect/)).toBeVisible();
    } else {
      if (hosted) await expect(page.locator("h4").first()).toBeVisible();
      else await expect(page.getByText("Energy units")).toBeVisible();
      const download = page.waitForEvent("download");
      await button("Export text").click();
      expect(await (await download).failure()).toBeNull();
    }
  }
  await navigate("Analytics");
  await expect(page.getByText("1 correct · 0 incorrect · 1 cards reviewed")).toBeVisible();
  await expect(page.getByText("Quiz completed", { exact: true })).toBeVisible();
  for (const [path, ms] of await page.evaluate(() => performance.getEntriesByType("resource")
    .filter(e => e.name.startsWith("http://127.0.0.1:8194"))
    .map(e => [new URL(e.name).pathname, e.duration]))) {
    if (path === "/analytics") console.log("Analytics request ms", ms);
  }
  await navigate("Documents");
  await expect(page.getByRole("heading", { level: 1, name: "Documents" })).toBeVisible();
  await page.getByText(file, { exact: true }).click();
  await button("Delete").click();
  await page.getByRole("dialog").getByText("Delete", { exact: true }).click();
  await expect(page.getByText("Your library is empty")).toBeVisible();
  await button("Sign out everywhere").click();
  await page.getByRole("dialog").getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/login$/);
  expect(failures).toEqual([]);
});
