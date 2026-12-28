import { test, expect } from "@playwright/test";
import { Buffer } from "node:buffer";
import AxeBuilder from "@axe-core/playwright";

const file = { id: "bio", filename: "Biology unit 2.txt", pages: 2, attempts: 1, chunks: 8, status: "ready" };
const thread = { id: "cell", title: "Cell structure", revision: 0, updated_at: "2025-09-03" };
const citation = { filename: file.filename, page: 1, document_id: file.id, excerpt: "Cells contain DNA.", label: "S1" };
const quiz = { id: "q", title: "Biology", settings: { kind: "quiz", coverage: { used: 1, total: 1 } },
  items: [{ question: "Do cells contain DNA?", format: "true_false", options: ["True", "False"] }], attempts: [] };

async function mock(page, signedIn = true) {
  const documents = [file, { ...file, id: "calc", filename: "Calculus lecture notes.pdf", pages: 38 },
    { ...file, filename: "Research methods.docx", id: "research" }];
  let messages = [];
  if (signedIn) await page.addInitScript(() => sessionStorage.setItem("token", "fixture"));
  await page.route("**/mock-api/**", async route => {
    const req = route.request();
    const path = new URL(req.url()).pathname.slice("/mock-api".length);
    const respond = json => route.fulfill({ json });
    if (path === "/auth/login") return respond({ access_token: "fixture" });
    if (path === "/auth/me") return respond({ name: "Sam Taylor", email: "sam@example.org" });
    if (path === "/analytics") return respond({
      documents: 3, conversations: 2, questions: 12, quizzes_completed: 1,
      attempts: 2, correct: 3, total: 8, average_score: 40, accuracy: 37.5,
      topics: { weak: [{ topic: "Cell anatomy", correct: 3, total: 8, accuracy: 37.5 }], strong: [] },
      cards: { total_now: 9, reviewed: 2, due_now: 7, correct: 1, incorrect: 1, recall: 50 },
    });
    if (path === "/analytics/activity") {
      const params = new URL(req.url()).searchParams;
      const second = params.get("offset") === "10";
      return respond({ next_offset: second ? null : 10, items: [{
        kind: "quiz", key: "1", title: second ? "First attempt" : "Latest attempt",
        score: 2, total: 5, at: "2025-09-03T08:00:00Z",
      }] });
    }
    if (path === "/documents") return respond({ documents });
    if (path === "/upload") {
      documents.unshift({ ...file, id: "new", filename: "Revision.txt" });
      return respond({ filename: "Revision.txt" });
    }
    if (path === "/documents/Revision.txt" && req.method() === "DELETE") {
      documents.shift();
      return respond({});
    }
    if (path.endsWith("/file")) return route.fulfill({ contentType: "text/plain", body: "Document contents" });
    if (path === "/history") return respond({ history: [] });
    if (path === "/conversations") return respond({ conversations: [thread, { ...thread, title: "Limits and continuity", id: "limits" }] });
    if (path.endsWith("/messages")) return respond({ conversation: thread, messages });
    if (path.endsWith("/messages/stream")) {
      const answer = "Cells contain DNA. [S1]";
      messages = [{ id: "u", role: "user", content: req.postDataJSON().question },
        { id: "a", role: "assistant", content: answer, sources: [citation] }];
      return route.fulfill({ contentType: "text/event-stream",
        body: "event: token\ndata: " + JSON.stringify(answer) + "\n\nevent: sources\ndata: " +
          JSON.stringify([citation]) + "\n\nevent: done\ndata: {}\n\n" });
    }
    if (path === "/learning/generate") return respond(quiz);
    if (path.endsWith("/attempts")) return respond({ ...quiz, attempts: [{ score: 1, total: 1,
      responses: [{ response: "True", answer: "True", correct: true, explanation: "DNA carries genetic information.", citation }] }] });
    if (path.startsWith("/learning/")) return respond({ materials: [], next_offset: null });
    return route.fulfill({ status: 404, json: { detail: "Unexpected test route" } });
  });
}

async function accessible(page) {
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  expect(results.violations.map(v => [v.id, v.nodes.map(n => n.target)])).toEqual([]);
}

test("sign in, use keyboard search, preview a file and return focus", async ({ page }) => {
  await mock(page, false);
  await page.goto("/documents");
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  await page.screenshot({ path: "test-results/auth.png" });
  await accessible(page);
  await page.getByLabel("Email address").fill("sam@example.org");
  await page.getByLabel("Password", { exact: true }).fill("sample");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("searchbox")).toBeVisible();
  await page.keyboard.press("Control+k");
  await page.getByLabel("Search pages and documents").fill("Biology");
  await page.getByRole("dialog").getByRole("link").click();
  await page.getByRole("button", { name: "Preview" }).click();
  await expect(page.getByText("Document contents")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "Preview" })).toBeFocused();
});

test("dashboard, theme and accessibility", async ({ page }) => {
  await mock(page);
  await page.goto("/");
  await expect(page.getByText("Cell structure")).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: "test-results/dashboard.png" });
  await accessible(page);
  await page.getByRole("button", { name: "Switch to dark theme" }).click();
  await page.reload();
  await expect(page.getByText("Cell structure")).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await accessible(page);
});

test("upload, inspect, cancel and confirm deletion", async ({ page }) => {
  await mock(page);
  await page.goto("/documents");
  await page.getByRole("button", { name: "Upload document" }).click();
  await page.getByLabel("Choose a document").setInputFiles({ name: "Revision.txt", mimeType: "text/plain", buffer: Buffer.from("notes") });
  await page.getByText("Upload file", { exact: true }).click();
  await page.getByText("Revision.txt").click();
  await page.getByText("Delete", { exact: true }).click();
  await page.getByText("Cancel").click();
  await page.getByText("Delete", { exact: true }).click();
  await page.getByRole("dialog").getByText("Delete", { exact: true }).click();
  await expect(page.getByRole("searchbox")).toBeVisible();
  await expect(page.getByText("Revision.txt")).toHaveCount(0);
});

test("chat displays source and quiz shows saved result", async ({ page }) => {
  await mock(page);
  await page.goto("/chat");
  await page.getByLabel("Study question").fill("What do cells contain?");
  await page.getByLabel("Study question").press("Enter");
  await page.getByText("Sources (1)").click();
  await page.getByRole("button", { name: /Biology unit/ }).click();
  await expect(page.getByText("Document contents")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByRole("link", { name: "Quizzes" }).click();
  await page.getByRole("checkbox", { name: file.filename, exact: true }).check();
  await page.getByLabel("Question type").selectOption("true_false");
  await page.getByLabel("Questions", { exact: true }).fill("1");
  await page.getByRole("button", { name: "Generate" }).click();
  await page.getByLabel("True", { exact: true }).check();
  await page.getByText("Submit quiz").click();
  await expect(page.getByText("Score 1 / 1")).toBeVisible();
  await accessible(page);
});

test("analytics shows topic evidence and pages through dated activity", async ({ page }) => {
  await mock(page);
  await page.goto("/analytics");
  await expect(page.getByText("Cell anatomy")).toBeVisible();
  await expect(page.getByText("Latest attempt")).toBeVisible();
  await accessible(page);
  await page.getByLabel("Start date").fill("2025-09-01");
  await page.getByLabel("End date").fill("2025-09-04");
  const filtered = page.waitForRequest(req => req.url().includes("/analytics?start=2025-09-01&end=2025-09-04"));
  await page.getByText("Apply dates").click();
  await filtered;
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText("First attempt")).toBeVisible();
  await page.getByRole("button", { name: "All time" }).click();
  await expect(page.getByText("Latest attempt")).toBeVisible();
});

for (const width of [390, 820]) {
  test("navigation and layout at " + width, async ({ page }) => {
    await mock(page);
    await page.setViewportSize({ width, height: 844 });
    await page.goto("/");
    await expect(page.getByText("Cell structure")).toBeVisible();
    await page.screenshot({ path: "test-results/small-" + width + ".png", fullPage: true });
    for (const name of ["Documents", "AI Chat", "Quizzes", "Flashcards", "Study Notes", "Analytics", "Settings", "Dashboard"]) {
      await page.getByLabel("Open navigation").click();
      await page.getByRole("dialog").getByRole("link", { name, exact: true }).click();
      await expect(page.getByRole("dialog")).toHaveCount(0);
      await expect(page.locator("main h1")).toBeVisible();
      if (name === "Analytics") await expect(page.getByText("Cell anatomy")).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth), name).toBeLessThanOrEqual(width);
    }
  });
}
