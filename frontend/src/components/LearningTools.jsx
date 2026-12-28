import { PageTitle } from "./Elements";
import { useEffect, useState } from "react";
import API from "../api/api";
import StudyMaterial from "./StudyMaterial";

const tools = {
  summary: ["Summary", "Review a document or select a chapter by page range."],
  quiz: ["Quiz", "Test your understanding and save each attempt."],
  flashcards: ["Flashcards", "Recall the answer, then schedule your next review."],
  notes: ["Study notes", "Save concepts, definitions and revision points as a text file."],
  practice: ["Practice", "Try an exam question before revealing the explanation."],
};
const field = "mt-1 w-full rounded-xl border border-slate-200 bg-white p-2 font-normal";

function Workspace({ kind, documents, onPreview }) {
  const [saved, setSaved] = useState([]);
  const [more, setMore] = useState(null);
  const [material, setMaterial] = useState(null);
  const [busy, setBusy] = useState("Loading library…");
  const [error, setError] = useState("");
  const [ids, setIds] = useState([]);
  const [chapter, setChapter] = useState(false);
  const [style, setStyle] = useState("exam");
  const ready = documents.filter(d => d.status === "ready" && !d.needs_reindex);
  const selected = ready.filter(d => ids.includes(d.id));
  const questions = kind === "quiz" || kind === "practice";
  const root = "/learning/" + kind;

  useEffect(() => {
    let active = true;
    API.get(root).then(({ data }) => {
      if (active) {
        setSaved(data.materials);
        setMore(data.next_offset);
      }
    }).catch(() => { if (active) setError("Could not load saved materials."); })
      .finally(() => { if (active) setBusy(""); });
    return () => { active = false; };
  }, [root]);

  async function run(label, action) {
    if (busy) return;
    setBusy(label);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not complete this action. Please retry.");
    } finally {
      setBusy("");
    }
  }

  function generate(event) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const request = { kind, document_ids: selected.map(d => d.id), topic: String(form.get("topic") || "").trim() };
    if (chapter) {
      request.first_page = Number(form.get("first"));
      request.last_page = Number(form.get("last"));
      if (request.first_page > request.last_page) return setError("The last page must follow the first.");
    }
    if (questions || kind === "flashcards") request.count = Number(form.get("count"));
    if (questions) {
      request.difficulty = form.get("difficulty");
      request.format = form.get("format");
      if (kind === "practice") request.style = style;
    }
    run("Generating and checking sources…", async () => {
      const { data } = await API.post("/learning/generate", request);
      setMaterial(data);
      const page = await API.get(root);
      setSaved(page.data.materials);
      setMore(page.data.next_offset);
    });
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[19rem_minmax(0,1fr)]">
      <form onSubmit={generate}>
        <fieldset disabled={!!busy} className="min-w-0 space-y-4 text-sm font-semibold">
          <legend className="mb-2">Choose up to four documents</legend>
          <div className="max-h-36 space-y-2 overflow-auto font-normal">
            {!ready.length && <p className="text-slate-600">Index a document above to begin.</p>}
            {ready.map(d => <label key={d.id} className="flex items-center gap-2">
              <input type="checkbox" checked={ids.includes(d.id)}
                disabled={!ids.includes(d.id) && selected.length >= (chapter ? 1 : 4)}
                onChange={e => setIds(e.target.checked ? [...ids, d.id] : ids.filter(id => id !== d.id))} />
              <span className="truncate" title={d.filename}>{d.filename}</span>
            </label>)}
          </div>
          {kind === "summary" && <label className="flex items-center gap-2">
            <input type="checkbox" checked={chapter} onChange={e => {
              setChapter(e.target.checked);
              if (e.target.checked) setIds(selected.slice(0, 1).map(d => d.id));
            }} /> Chapter by page range
          </label>}
          {chapter ? <div className="flex gap-2">
            <label>First page<input className={field} name="first" type="number" defaultValue="1" min="1" max={selected[0]?.pages} required /></label>
            <label>Last page<input className={field} name="last" type="number" min="1" max={selected[0]?.pages} required /></label>
          </div> : <>
            {kind === "practice" && <label className="block">Style
              <select className={field} value={style} onChange={e => setStyle(e.target.value)}>
                <option value="exam">Exam-style</option><option value="topic">Topic-specific</option>
              </select>
            </label>}
            <label className="block">Topic {style !== "topic" && "(optional)"}
              <input className={field} name="topic" placeholder="e.g. Binary search" maxLength={180} required={style === "topic"} />
            </label>
          </>}
          {questions && <label className="block">Question type
            <select className={field} name="format">
              <option value="mixed">Mixed</option><option value="mcq">Multiple choice</option>
              <option value="true_false">True or false</option><option value="descriptive">Descriptive</option>
            </select>
          </label>}
          <div className="flex gap-3">
            {questions && <label className="flex-1">Difficulty
              <select className={field} name="difficulty" defaultValue="medium">
                <option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option>
              </select>
            </label>}
            {(questions || kind === "flashcards") && <label className="flex-1">{questions ? "Questions" : "Cards"}
              <input className={field} name="count" type="number" defaultValue={5} min={1} max={10} required />
            </label>}
          </div>
          <button className="button-primary w-full disabled:opacity-50" disabled={!selected.length || !!busy}>Generate</button>
        </fieldset>
      </form>
      <div className="min-w-0 rounded-2xl bg-slate-50 p-4 sm:p-5">
        <div className="flex flex-wrap items-center gap-2">
          <select aria-label="Saved materials" className="min-w-0 flex-1 truncate rounded-xl border border-slate-200 bg-white p-2 text-sm"
            disabled={!!busy} value={material?.id || ""} onChange={e => {
              const key = e.target.value;
              run("Opening…", async () => setMaterial((await API.get(root + "/" + key)).data));
            }}>
            <option value="" disabled>{saved.length ? "Open saved material" : "No saved material yet"}</option>
            {saved.map(row => <option key={row.id} value={row.id}>{row.title} · {new Date(row.created_at).toLocaleString()}</option>)}
          </select>
          {more != null && <button className="text-sm text-blue-700" disabled={!!busy} onClick={() => run("Loading…", async () => {
            const { data } = await API.get(root, { params: { offset: more } });
            setSaved([...saved, ...data.materials]);
            setMore(data.next_offset);
          })}>Load more</button>}
        </div>
        {busy && <p role="status" className="my-4 text-sm text-blue-700">{busy}</p>}
        {error && <p role="alert" className="my-4 rounded-xl bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}
        {!material && !busy && <p className="mx-auto max-w-sm py-16 text-center text-sm leading-6 text-slate-600">{tools[kind][1]}</p>}
        {material && <fieldset disabled={!!busy} className="mt-4 min-w-0">
          <StudyMaterial key={material.id} {...{ material, setMaterial, run, documents, onPreview }} />
        </fieldset>}
      </div>
    </div>
  );
}

const groups = {
  quizzes: ["Quizzes", ["quiz", "practice"]],
  flashcards: ["Flashcards", ["flashcards"]],
  notes: ["Study Notes", ["notes", "summary"]],
};

export default function LearningTools({ section, ...props }) {
  const [title, choices] = groups[section];
  const [kind, setKind] = useState(choices[0]);
  return <>
    <PageTitle title={title} hint={tools[kind][1]} />
    <section aria-label="Learning tools" className="surface-card panel learning">
      {choices.length > 1 && <div className="switches">
        {choices.map(id => <button key={id} aria-pressed={id === kind}
          onClick={() => setKind(id)}>{tools[id][0]}</button>)}
      </div>}
      <Workspace key={kind} kind={kind} {...props} />
    </section>
  </>;
}
