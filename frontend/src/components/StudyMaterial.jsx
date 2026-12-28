import { useEffect, useState } from "react";
import API from "../api/api";

function Source({ citation, documents, onPreview }) {
  const available = documents.some(doc => doc.id === citation.document_id && doc.status === "ready");
  return <details className="mt-2 text-xs text-slate-600">
    <summary className="cursor-pointer font-semibold text-blue-700">{citation.filename} · p. {citation.page}</summary>
    <blockquote className="my-2 whitespace-pre-wrap border-l-2 border-blue-300 pl-3">{citation.excerpt}</blockquote>
    {available && <button type="button" className="text-blue-700 underline"
      onClick={() => onPreview(citation.filename, citation.page)}>Open page</button>}
  </details>;
}

function Notes({ material, run, ...props }) {
  function download() {
    run("Preparing file…", async () => {
      const { data } = await API.get(`/learning/notes/${material.id}/export`, { responseType: "blob" });
      const link = document.createElement("a");
      link.href = URL.createObjectURL(data);
      link.download = `study-${material.id}.txt`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    });
  }
  return <>
    <button type="button" onClick={download} className="button-secondary">Export text</button>
    {material.items.map((section, i) => <article key={i} className="space-y-2 rounded-xl bg-white p-4">
      <h4 className="text-lg font-bold">{section.heading}</h4>
      <h5 className="font-semibold text-blue-800">{section.subheading}</h5>
      <p>{section.text}</p>
      <p><mark className="rounded bg-amber-100 px-1">{section.concept}</mark> {section.definition}</p>
      <p className="rounded-lg bg-blue-50 p-3"><strong>Revision point</strong> · {section.revision}</p>
      <Source citation={section.citation} {...props} />
    </article>)}
  </>;
}

function Deck({ material, setMaterial, run, ...props }) {
  const [index, setIndex] = useState(0);
  const [face, setFace] = useState("front");
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 30000);
    return () => clearInterval(timer);
  }, []);
  const cards = material.items;
  const card = cards[index];
  const due = item => !item.due_at || Date.parse(item.due_at) <= now;
  const change = i => { setIndex(i); setFace("front"); };
  function update(body, edit = false) {
    run("Saving card…", async () => {
      const path = "/learning/cards/" + card.id;
      const { data } = await (edit ? API.patch(path, body) : API.post(path + "/review", body));
      const items = cards.map(item => item.id === data.id ? data : item);
      setMaterial({ ...material, items });
      const next = items.findIndex(due);
      change(edit || next < 0 ? index : next);
      setNow(Date.now());
    });
  }
  return <>
    <div className="flex items-center justify-between gap-2">
      <button type="button" onClick={() => change((index + cards.length - 1) % cards.length)}>← Previous</button>
      <span>{index + 1} / {cards.length} · {cards.filter(due).length} due</span>
      <button type="button" onClick={() => change((index + 1) % cards.length)}>Next →</button>
    </div>
    <article className="space-y-4 rounded-xl bg-white p-5">
      {face === "edit" ? <form className="space-y-3" onSubmit={event => {
        event.preventDefault();
        update(Object.fromEntries(new FormData(event.currentTarget)), true);
      }}>
        <label className="block">Front<input name="front" className="block w-full rounded border p-2" required maxLength={240} defaultValue={card.front} /></label>
        <label className="block">Back<textarea name="back" className="block w-full rounded border p-2" required maxLength={1600} defaultValue={card.back} /></label>
        <button className="button-primary">Save edits</button> <button type="button" onClick={() => setFace("front")}>Cancel</button>
      </form> : <>
        <p className="text-xs text-slate-500">{card.right} correct · {card.wrong} incorrect · {due(card) ? "Due now" : "Next review " + new Date(card.due_at).toLocaleString()}</p>
        <h4 className="text-lg font-semibold">{card.front}</h4>
        {card.edited && <p className="text-xs text-amber-800">Manually edited. The source refers to the original card.</p>}
        {face === "back" ? <>
          <p>{card.back}</p>
          <Source citation={card.citation} {...props} />
          {due(card) && <div className="flex flex-wrap gap-2">
            <button className="button-secondary" onClick={() => update({ correct: false })}>Incorrect · retry in 10 min</button>
            <button className="button-primary" onClick={() => update({ correct: true })}>Correct</button>
          </div>}
        </> : <button className="button-primary" onClick={() => setFace("back")}>Show answer</button>}
        <button type="button" onClick={() => setFace("edit")} className="ml-3 text-blue-700">Edit card</button>
      </>}
    </article>
  </>;
}

function Questions({ material, setMaterial, run, ...props }) {
  const practice = material.settings.kind === "practice";
  const [answers, setAnswers] = useState({});
  const [marks, setMarks] = useState({});
  const [result, setResult] = useState(null);
  const complete = material.items.every((q, i) =>
    answers[i]?.trim() && (q.format !== "descriptive" || marks[i] !== undefined));
  function submit() {
    run("Saving quiz…", async () => {
      const { data } = await API.post(`/learning/quiz/${material.id}/attempts`, {
        answers: material.items.map((_, i) => answers[i]), self_marks: marks,
      });
      setMaterial(data);
      setResult(data.attempts[0]);
    });
  }
  function reset() { setAnswers({}); setMarks({}); setResult(null); }
  return <>
    {!practice && material.attempts.length > 0 && <div className="flex flex-wrap items-center gap-2">
      <span>Recent scores</span>
      {material.attempts.map((attempt, i) => <button key={i} onClick={() => setResult(attempt)}
        className="rounded-lg bg-blue-100 px-2 py-1 text-blue-800" title={new Date(attempt.created_at).toLocaleString()}>
        {attempt.score}/{attempt.total}
      </button>)}
      {result && <button onClick={reset} className="font-semibold text-blue-700">Retake</button>}
    </div>}
    {result && <p role="status" className="font-bold">Score {result.score} / {result.total}</p>}
    {material.items.map((q, i) => {
      const review = result?.responses[i];
      const guide = review || q;
      return <article key={i} className="space-y-3 rounded-xl bg-white p-4">
        <h4 className="font-semibold">{i + 1}. {q.question}</h4>
        {review ? <p className={review.correct ? "text-emerald-700" : "text-rose-700"}>
          {review.correct ? "Correct" : "Incorrect"} {review.self_assessed && "(self-assessed)"} · {review.response}
        </p> : q.options.length ? q.options.map(option => <label key={option} className="flex items-center gap-2">
          <input type="radio" name={material.id + i} checked={answers[i] === option}
            onChange={() => setAnswers({ ...answers, [i]: option })} /> {option}
        </label>) : <textarea aria-label={`Answer ${i + 1}`} maxLength={1600} className="w-full rounded-lg border p-2"
          value={answers[i] || ""} placeholder="Write your answer…"
          onChange={e => { setAnswers({ ...answers, [i]: e.target.value }); setMarks({ ...marks, [i]: undefined }); }} />}
        {(practice || review || (q.format === "descriptive" && answers[i]?.trim())) &&
          <details open={!!review} className="rounded-lg bg-slate-50 p-3">
            <summary className="cursor-pointer font-semibold text-blue-700">Answer and explanation</summary>
            <p className="my-2 font-semibold">{guide.answer}</p><p>{guide.explanation}</p>
            <Source citation={guide.citation} {...props} />
            {!review && !practice && <label className="mt-3 block">Self-assessment
              <select className="ml-2 rounded border p-1" value={marks[i] ?? ""}
                onChange={e => setMarks({ ...marks, [i]: e.target.value === "true" })}>
                <option value="" disabled>Choose</option><option value="true">Correct</option><option value="false">Incorrect</option>
              </select>
            </label>}
          </details>}
      </article>;
    })}
    {!practice && !result && <>
      {material.items.some(q => q.format === "descriptive") && <p>After writing a descriptive answer, open the explanation to self-assess it.</p>}
      <button disabled={!complete} onClick={submit} className="button-primary disabled:opacity-50">Submit quiz</button>
    </>}
  </>;
}

export default function StudyMaterial(props) {
  const { title, settings } = props.material;
  const { coverage, kind } = settings;
  const Panel = kind === "flashcards" ? Deck : ["summary", "notes"].includes(kind) ? Notes : Questions;
  return <div className="space-y-4 text-sm leading-6 [overflow-wrap:anywhere]">
    <h3 className="text-lg font-bold">{title}</h3>
    <p className="text-xs text-slate-600">
      {coverage.total == null ? `Topic search · ${coverage.used} passages`
        : coverage.used < coverage.total ? `Sampled ${coverage.used} of ${coverage.total} passages. Narrow the scope for more detail.`
        : `Based on ${coverage.used} indexed passages`} · Check AI explanations against the quoted sources.
    </p>
    <Panel {...props} />
  </div>;
}
