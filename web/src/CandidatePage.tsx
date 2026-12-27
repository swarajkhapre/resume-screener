import { useEffect, useRef, useState } from "react";
import { call, type Candidate, type Detail, errorText, type Outcome, useLoad } from "./api";
import { Badge, Confirm, Loading, Mark, OUTCOME, Problem, useToast } from "./ui";

export function CandidatePage({ job, id }: { job: number; id: number }) {
  const { data: c, setData, error, reload } = useLoad<Detail>(`/candidates/${id}`);
  const { data: all } = useLoad<Candidate[]>(`/jobs/${job}/candidates`);
  const [picked, setPicked] = useState<string | null>(null);
  const [removing, setRemoving] = useState(false);
  const paper = useRef<HTMLDivElement>(null);
  const toast = useToast();

  const check = c?.checks.find((k) => k.source + k.id === picked);
  const lit = new Set(check?.lines ?? c?.checks.flatMap((k) => k.lines) ?? []);
  useEffect(() => {
    if (!check?.lines.length || !paper.current) return;
    const line = paper.current.querySelector<HTMLElement>(`[data-n="${check.lines[0]}"]`);
    // Scroll the resume, not the page, unless the resume is stacked under the rules.
    const box = paper.current;
    if (!line) return;
    if (box.scrollHeight > box.clientHeight + 4) box.scrollTo({ top: line.offsetTop - box.clientHeight / 3, behavior: "smooth" });
    else line.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [check]);

  if (!c) return <main>{error ? <Problem text={error} retry={reload} /> : <Loading />}</main>;
  const at = all?.findIndex((x) => x.id === id) ?? -1;
  const [prev, next] = [all?.[at - 1], at >= 0 ? all?.[at + 1] : undefined];
  const facts = [
    c.city, c.years !== null && `${c.years} ${c.years === 1 ? "year" : "years"} of work`, c.degree,
    c.notice !== null && (c.notice === 0 ? "Can join at once" : `${c.notice} days' notice`),
  ].filter(Boolean);
  const remove = async () => {
    setRemoving(false);
    try {
      await call("DELETE", `/candidates/${id}`);
      toast("Candidate deleted.");
      location.hash = `#/job/${job}`;
    } catch (e) {
      toast(errorText(e));
    }
  };

  return (
    <main className="wide">
      <p className="crumb">
        <a href={`#/job/${job}`}>{c.job.title}</a>
        <span className="pager">{prev && <a href={`#/job/${job}/c/${prev.id}`}>Previous</a>}{next && <a href={`#/job/${job}/c/${next.id}`}>Next</a>}</span>
      </p>
      <div className="title"><h1>{c.name}</h1><button className="link quiet" onClick={() => setRemoving(true)}>Delete candidate</button></div>
      <p className="facts">{facts.join(" · ")}</p>
      {c.hidden ? <p className="quiet">Name and contact details are hidden until you shortlist this person.</p>
        : <p className="facts">{c.email && <a href={`mailto:${c.email}`}>{c.email}</a>}{c.phone && <span>{c.phone}</span>}</p>}

      <div className="panes">
        <div>
          <section className="verdict card">
            <p><Badge outcome={c.outcome}>{`Suggested: ${OUTCOME[c.outcome]}`}</Badge> <b className="big">{c.score}</b> <span className="quiet">out of 100</span></p>
            <p>{c.why}</p>
            <Decide key={`${c.id}-${c.decision}-${c.note}`} c={c} onSaved={(d) => (setData(d), toast(d.decision ? `Decision saved: ${OUTCOME[d.decision]}.` : "Decision cleared."))} />
          </section>
          <h2>Rule by rule</h2>
          <ul className="checks">
            {c.checks.map((k) => {
              const key = k.source + k.id;
              return (
                <li key={key} className={picked === key ? "on" : ""}>
                  <Mark state={k.state} />
                  <div>
                    <h3>{k.label}{k.must && <em>Must</em>}{k.source === "company" && <em className="co">Company</em>}</h3>
                    <p>{k.reason}</p>
                    {k.lines.length > 0 && <button className="link" aria-pressed={picked === key} onClick={() => setPicked(picked === key ? null : key)}>{picked === key ? "Show all evidence" : "Show in resume"}</button>}
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
        <section>
          <h2>Resume text{c.file && <span className="quiet"> {c.file}</span>}</h2>
          <div className="paper card" ref={paper} tabIndex={0} role="region" aria-label="Resume text">
            {c.text.split("\n").map((ln, i) => <p key={i} data-n={i} className={lit.has(i) ? (check ? "lit strong" : "lit") : ""}>{ln || "\u00a0"}</p>)}
          </div>
        </section>
      </div>
      {removing && <Confirm title="Delete this candidate?" body="Their resume text and result are deleted for good." action="Delete candidate" onYes={remove} onNo={() => setRemoving(false)} />}
    </main>
  );
}

function Decide({ c, onSaved }: { c: Detail; onSaved: (d: Detail) => void }) {
  const [note, setNote] = useState(c.note);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const save = async (decision: Outcome | null) => {
    setBusy(true);
    setError("");
    try {
      onSaved(await call<Detail>("PUT", `/candidates/${c.id}/decision`, { decision, note: decision ? note : "" }));
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  };
  return (
    <div className="decide">
      <h3 id="decide">Your decision</h3>
      <div className="row" role="group" aria-labelledby="decide">
        {(Object.keys(OUTCOME) as Outcome[]).map((o) => (
          <button key={o} className={`btn pick ${o}`} aria-pressed={c.decision === o} disabled={busy} onClick={() => save(o)}>{OUTCOME[o]}</button>
        ))}
        {c.decision && <button className="link" disabled={busy} onClick={() => save(null)}>Clear</button>}
      </div>
      <label>Note (saved with your decision)<input value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} /></label>
      {c.decision && note.trim() !== c.note && <button className="btn" disabled={busy} onClick={() => save(c.decision)}>Save note</button>}
      {error && <Problem text={error} />}
    </div>
  );
}
