import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CalendarDays, Clock3 } from "lucide-react";
import API from "../api/api";
import { Empty, Failure, Loading, PageTitle } from "../components/Elements";

const labels = {
  upload: "Document uploaded", conversation: "Conversation started", question: "Question asked",
  legacy: "Question asked", quiz: "Quiz completed", review: "Card reviewed", note: "Notes saved",
};
const pct = value => value == null ? "—" : value + "%";

function Results({ path, params, children }) {
  const [data, setData] = useState(null);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    API.get(path, { params, signal: controller.signal }).then(response => {
      if (!controller.signal.aborted) setData(response.data);
    }).catch(() => { if (!controller.signal.aborted) setData(false); });
    return () => controller.abort();
  }, [path, params, retry]);
  if (data === null) return <Loading>Calculating results…</Loading>;
  if (!data) return <Failure retry={() => { setData(null); setRetry(retry + 1); }}>
    Could not load {path === "/analytics" ? "progress" : "activity"}.</Failure>;
  return children(data);
}

function Overview({ data }) {
  const { cards, topics } = data;
  return <>
    <div className="actions">{[
      ["Documents uploaded", data.documents], ["Conversations", data.conversations],
      ["Questions asked", data.questions], ["Quizzes completed", data.quizzes_completed],
    ].map(([label, value]) => <div className="surface-card metric" key={label}>
      <small>{label}</small><strong>{value}</strong>
    </div>)}</div>
    <div className="overview-grid">
      <section className="surface-card panel">
        <div className="row"><h2>Quiz performance</h2><Link className="text-link" to="/quizzes">Take a quiz</Link></div>
        {data.attempts ? <>
          <div className="score">
            <div className="row"><strong>Average score</strong><strong>{pct(data.average_score)}</strong></div>
            <progress aria-label="Average score" value={data.average_score} max="100" />
            <small>{data.attempts} attempts including retakes and self-assessed answers</small>
          </div>
          <div className="row"><strong>Question accuracy</strong><span>{data.correct} / {data.total} · {pct(data.accuracy)}</span></div>
        </> : <p className="muted mt-3">No completed attempts in this period.</p>}
      </section>
      <section className="surface-card panel">
        <div className="row"><h2>Flashcards</h2><Link className="text-link" to="/flashcards">Review cards</Link></div>
        <div className="score">
          <div className="row"><strong>Recall</strong><span>{pct(cards.recall)}</span></div>
          <progress aria-label="Correct reviews" value={cards.correct} max={cards.correct + cards.incorrect || 1} />
          <small>{cards.correct} correct · {cards.incorrect} incorrect · {cards.reviewed} cards reviewed</small>
        </div>
        <strong>{cards.due_now} of {cards.total_now} cards due now</strong>
      </section>
    </div>
    <section className="surface-card panel">
      <h2>Topic performance</h2>
      <p className="muted mt-2">Up to five topics per group, ranked by question accuracy. Untagged quizzes use the quiz title.</p>
      <div className="overview-grid mt-5">
        {[["weak", "Needs practice · below 60%"], ["strong", "Strong · 80% or more"]].map(([key, title]) =>
          <div key={key}><h3>{title}</h3>
            {topics[key].length ? topics[key].map(t => <div className="score" key={t.topic}>
              <div className="row"><strong>{t.topic}</strong><span>{t.correct} / {t.total} · {pct(t.accuracy)}</span></div>
              <progress aria-label={t.topic} value={t.correct} max={t.total} />
            </div>) : <p className="muted mt-2">No topics in this range.</p>}
          </div>)}
      </div>
    </section>
  </>;
}

function Activity({ dates }) {
  const [params, setParams] = useState({ ...dates, offset: 0, limit: 10 });
  function go(offset) { setParams({ ...params, offset }); }
  return <section className="surface-card panel">
    <h2>Study activity</h2>
    <Results key={params.offset} path="/analytics/activity" params={params}>{({ items, next_offset }) => <>
      {items.length ? <ol>{items.map(item =>
        <li key={item.kind + item.key} className="score row">
          <div><small>{labels[item.kind]}</small><p>{item.title}</p></div>
          {item.kind === "quiz" && <strong>{item.score} / {item.total}</strong>}
          <time dateTime={item.at}>{new Date(item.at).toLocaleString(undefined, { timeZone: "UTC" })} UTC</time>
        </li>)}</ol> : <Empty icon={Clock3} title="No activity in this period" />}
      {(params.offset > 0 || next_offset != null) && <div className="row">
        <button className="button-secondary" disabled={!params.offset} onClick={() => go(params.offset - params.limit)}>Previous</button>
        <span>Page {1 + params.offset / params.limit}</span>
        <button className="button-secondary" disabled={next_offset == null} onClick={() => go(next_offset)}>Next</button>
      </div>}
    </>}</Results>
  </section>;
}

export default function Analytics() {
  const [dates, setDates] = useState({});
  const [error, setError] = useState("");
  function apply(event) {
    event.preventDefault();
    const { start, end } = Object.fromEntries(new FormData(event.currentTarget));
    if (start && end && start > end) return setError("Start date must be on or before end date.");
    setError("");
    setDates({ start: start || undefined, end: end || undefined });
  }
  const key = JSON.stringify(dates);
  return <>
    <PageTitle title="Learning analytics" hint="Explore your saved activity and see which topics need more practice." />
    <form className="surface-card panel flex flex-wrap items-end gap-3" onSubmit={apply}
      onReset={() => { setDates({}); setError(""); }}>
      <label className="grid gap-1 min-w-0">Start date<input type="date" name="start" /></label>
      <label className="grid gap-1 min-w-0">End date<input type="date" name="end" /></label>
      <button className="button-primary"><CalendarDays size={16} />Apply dates</button>
      <button className="button-secondary" type="reset">All time</button>
      {error && <Failure>{error}</Failure>}
      <small className="w-full" role="status">{dates.start || dates.end
        ? (dates.start || "Beginning") + " – " + (dates.end || "Present") + " · Inclusive UTC dates. Only dated reviews are included."
        : "All time · Earlier flashcard reviews without dates count toward totals only."}</small>
    </form>
    <Results key={"overview" + key} path="/analytics" params={dates}>{data => <Overview data={data} />}</Results>
    <Activity key={key} dates={dates} />
  </>;
}
