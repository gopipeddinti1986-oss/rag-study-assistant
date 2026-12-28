import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import App from "../src/App";
import { AuthProvider } from "../src/context/AuthContext";
import * as api from "../src/api/api";

vi.mock("../src/api/api", () => ({
  default: { get: vi.fn(), post: vi.fn() },
  getProfile: vi.fn(), getDocuments: vi.fn(), listConversations: vi.fn(),
  getChatHistory: vi.fn(), readMessages: vi.fn(), createConversation: vi.fn(),
  askQuestionStream: vi.fn(), login: vi.fn(), signup: vi.fn(), deleteDocument: vi.fn(),
  updateConversation: vi.fn(), deleteConversation: vi.fn(), retryDocument: vi.fn(),
  uploadDocument: vi.fn(), getDocumentFile: vi.fn(),
}));

const doc = { id: "d1", filename: "Statistics.txt", status: "ready", pages: 2, chunks: 3 };
const thread = { id: "c1", title: "Probability", revision: 0, updated_at: "2025-09-17" };
function open(path, authenticated = true) {
  if (authenticated) sessionStorage.setItem("token", "fixture");
  render(<MemoryRouter initialEntries={[path]}><AuthProvider><App /></AuthProvider></MemoryRouter>);
  return userEvent.setup();
}

beforeEach(() => {
  vi.resetAllMocks();
  localStorage.clear();
  sessionStorage.clear();
  window.scrollTo = vi.fn();
  HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  HTMLDialogElement.prototype.close = function () { this.open = false; };
  api.getProfile.mockResolvedValue({ name: "Sam", email: "sam@example.org" });
  api.getDocuments.mockResolvedValue([doc]);
  api.getChatHistory.mockResolvedValue([]);
  api.listConversations.mockResolvedValue({ conversations: [thread] });
  api.readMessages.mockResolvedValue({ conversation: thread, messages: [] });
  api.default.get.mockResolvedValue({ data: { materials: [], next_offset: null } });
});
afterEach(cleanup);

describe("Workspace", () => {
  it("allows a new account to ask its first question without an existing chat", async () => {
    api.listConversations.mockResolvedValue({ conversations: [], next_offset: null });
    open("/chat");
    expect(await screen.findByText("No saved conversations yet.")).toBeVisible();
    expect(screen.getByLabelText("Study question")).toBeEnabled();
    expect(api.readMessages).not.toHaveBeenCalled();
  });

  it("retries failed analytics without refetching activity and rejects reversed dates", async () => {
    api.default.get.mockImplementation(path => path === "/analytics"
      ? Promise.reject(new Error("offline"))
      : Promise.resolve({ data: { items: [], next_offset: null } }));
    const user = open("/analytics");
    expect(await screen.findByText("Could not load progress.")).toBeVisible();
    expect(await screen.findByText("No activity in this period")).toBeVisible();
    api.default.get.mockResolvedValueOnce({ data: {
      documents: 0, conversations: 0, questions: 0, quizzes_completed: 0, attempts: 0,
      cards: { total_now: 0, due_now: 0, reviewed: 0, correct: 0, incorrect: 0, recall: null },
      topics: { weak: [], strong: [] },
    } });
    await user.click(screen.getByText("Retry"));
    expect(await screen.findByText("No completed attempts in this period.")).toBeVisible();
    await user.type(screen.getByLabelText("Start date"), "2025-01-02");
    await user.type(screen.getByLabelText("End date"), "2025-01-01");
    await user.click(screen.getByText("Apply dates"));
    expect(screen.getByRole("alert")).toHaveTextContent("Start date must be on or before end date.");
    expect(api.default.get).toHaveBeenCalledTimes(3);
  });

  it("returns to a protected page after signing in", async () => {
    const user = open("/documents", false);
    expect(screen.getByRole("heading", { name: "Welcome back" })).toBeVisible();
    api.login.mockResolvedValue({ access_token: "fixture" });
    await user.type(screen.getByLabelText("Email address"), "sam@example.org");
    await user.type(screen.getByLabelText("Password"), "sample");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText(doc.filename)).toBeVisible();
  });

  it("validates required signup fields and exposes password visibility", async () => {
    const user = open("/signup", false);
    await user.click(screen.getByRole("button", { name: "Create account" }));
    expect(screen.getByLabelText("Full name")).toBeInvalid();
    expect(api.signup).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Show password" }));
    expect(screen.getByLabelText("New password")).toHaveAttribute("type", "text");
  });

  it("keeps loading, API errors, retry and empty results distinct", async () => {
    let reject;
    api.getDocuments.mockReturnValueOnce(new Promise((_, fail) => { reject = fail; })).mockResolvedValue([]);
    const user = open("/documents");
    expect(screen.getByRole("status")).toHaveTextContent("Opening workspace");
    reject(new Error("internal"));
    expect(await screen.findByRole("alert")).not.toHaveTextContent("internal");
    await user.click(screen.getByRole("button", { name: "Retry" }));
    await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
    expect(screen.getByText("Your library is empty")).toBeVisible();
  });

  it("navigates from dashboard to library, filters and confirms before deletion", async () => {
    const user = open("/");
    await screen.findByText(doc.filename);
    await user.click(screen.getByRole("link", { name: "Documents" }));
    const search = screen.getByRole("searchbox");
    await user.type(search, "other");
    expect(screen.getByText("No matching documents")).toBeVisible();
    await user.clear(search);
    await user.click(screen.getByText(doc.filename));
    await user.click(screen.getByText("Delete"));
    await user.click(screen.getByText("Cancel"));
    expect(api.deleteDocument).not.toHaveBeenCalled();
  });

  it("submits a follow-up with the selected conversation revision", async () => {
    const user = open("/chat");
    await screen.findByRole("button", { name: "Probability" });
    const input = screen.getByRole("textbox", { name: "Study question" });
    await user.type(input, "Explain this{Enter}");
    expect(api.askQuestionStream).toHaveBeenCalledWith("Explain this", expect.objectContaining({ conversation: thread }));
  });

  it("generates a quiz from a selected source and submits the answer", async () => {
    const user = open("/quizzes");
    const quiz = { id: "q1", title: "Stats", settings: { kind: "quiz", coverage: { used: 1, total: 1 } },
      items: [{ question: "Is 1 positive?", format: "true_false", options: ["True", "False"] }], attempts: [] };
    api.default.post.mockResolvedValueOnce({ data: quiz }).mockResolvedValueOnce({ data: {
      ...quiz, attempts: [{ score: 1, total: 1, responses: [{ correct: true, response: "True", answer: "True",
        explanation: "Positive numbers exceed zero.", citation: { filename: doc.filename, page: 1 } }] }]
    } });
    await user.click(await screen.findByLabelText(doc.filename));
    await user.selectOptions(screen.getByLabelText("Question type"), "true_false");
    const count = screen.getByLabelText("Questions");
    await user.clear(count);
    await user.type(count, "1");
    await user.click(screen.getByRole("button", { name: "Generate" }));
    await user.click(await screen.findByLabelText("True"));
    await user.click(screen.getByText("Submit quiz"));
    expect(await screen.findByText("Score 1 / 1")).toBeVisible();
    expect(api.default.post).toHaveBeenCalledWith("/learning/quiz/q1/attempts", { answers: ["True"], self_marks: {} });
  });
});
