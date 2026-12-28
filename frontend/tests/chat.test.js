import assert from "node:assert/strict";
import test from "node:test";
import { askQuestionStream } from "../src/api/api.js";

function mockStream(t, body) {
  const original = Object.getOwnPropertyDescriptor(globalThis, "sessionStorage");
  Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: { getItem: () => "fixture" } });
  t.after(() => {
    if (original) Object.defineProperty(globalThis, "sessionStorage", original);
    else delete globalThis.sessionStorage;
  });
  return t.mock.method(globalThis, "fetch", async () => new Response(new ReadableStream({
    start(controller) {
      for (const byte of new TextEncoder().encode(body)) controller.enqueue(Uint8Array.of(byte));
      controller.close();
    },
  })));
}

test("conversation requests preserve revision, Unicode, citation order and split events", async t => {
  const request = mockStream(t,
    'event: token\ndata: "Δ [S1]"\n\nevent: sources\ndata: [{"page":2}]\n\nevent: done\ndata: {}\n\n');
  const received = [];
  await askQuestionStream("Explain", {
    conversation: { id: "thread", revision: 3 },
    onToken: part => received.push(part),
    onSources: sources => received.push(sources),
  });
  const [url, options] = request.mock.calls[0].arguments;
  assert.ok(url.endsWith("/conversations/thread/messages/stream"));
  assert.deepEqual(JSON.parse(options.body), { question: "Explain", revision: 3 });
  assert.deepEqual(received, ["Δ [S1]", [{ page: 2 }]]);
});

test("interrupted stream rejects instead of reporting completion", async t => {
  mockStream(t, 'event: token\ndata: "partial"\n\n');
  await assert.rejects(askQuestionStream("test", {}), /interrupted/);
});

test("server errors reach the caller", async t => {
  mockStream(t, 'event: error\ndata: {"detail":"Try again"}\n\n');
  await assert.rejects(askQuestionStream("test", {}), /Try again/);
});
