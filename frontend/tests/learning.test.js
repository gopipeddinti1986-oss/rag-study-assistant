import { after, before, test } from "node:test";
import assert from "node:assert/strict";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

let vite, StudyMaterial;
before(async () => {
  vite = await createServer({
    appType: "custom", server: { middlewareMode: true, hmr: false, watch: null },
    optimizeDeps: { noDiscovery: true, include: [] },
  });
  StudyMaterial = (await vite.ssrLoadModule("/src/components/StudyMaterial.jsx")).default;
});
after(async () => { await vite?.close(); });

const citation = { filename: "math.pdf", page: 2, excerpt: "Rate of change." };
function render(kind, item) {
  const material = { id: "fixture", title: "Calculus", items: [item], attempts: [],
    settings: { kind, coverage: { used: 2, total: 7 } } };
  return renderToStaticMarkup(createElement(StudyMaterial, { material, documents: [] }));
}

for (const kind of ["summary", "notes"]) {
  test(kind + " shows coverage, revision points and citation", () => {
    const html = render(kind, { heading: "Rates", subheading: "Slope", revision: "Recall the derivative",
      concept: "Derivative", text: "<script>example</script>", citation });
    assert.match(html, /Sampled 2 of 7/);
    assert.match(html, /Recall the derivative/);
    assert.match(html, /math.pdf/);
    assert.match(html, /Export text/);
    assert.doesNotMatch(html, /<script>/);
  });
}

test("card prompt hides the answer until revealed", () => {
  const html = render("flashcards", { front: "Define velocity", back: "Rate of displacement",
    right: 2, wrong: 1, citation });
  assert.match(html, /2 correct/);
  assert.match(html, /Show answer/);
  assert.doesNotMatch(html, /Rate of displacement/);
});

test("quiz requires submission while practice provides an explanation", () => {
  const question = { question: "Choose", format: "true_false", options: ["True", "False"] };
  assert.match(render("quiz", question), /Submit quiz/);
  assert.doesNotMatch(render("quiz", question), /Answer and explanation/);
  const practice = render("practice", { ...question, explanation: "Because", answer: "True", citation });
  assert.match(practice, /Because/);
  assert.match(practice, /math.pdf/);
});
