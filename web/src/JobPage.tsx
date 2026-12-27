import { IN_BROWSER, send as request } from "#backend";
import { useEffect, useMemo, useRef, useState } from "react";
import { call, type Candidate, cleanRules, type Company, errorText, type HistoryEvent, type Job, type Outcome, type Preview, type Rule, type Uploaded, useLoad, useOptions } from "./api";
import { incomplete, newId, Num, RuleEditor } from "./Rules";
import { Badge, Confirm, Loading, Mark, OUTCOME, Problem, STATE, useToast } from "./ui";

export function JobPage({ id, tab, company }: { id: number; tab: string; company: Company }) {
  const { data: job, setData: setJob, error, reload } = useLoad<Job>(`/jobs/${id}`);
  const [removing, setRemoving] = useState(false);
  const toast = useToast();
  if (!job) return <main>{error ? <Problem text={error} retry={reload} /> : <Loading />}</main>;
  const remove = async () => {
    setRemoving(false);
    try {
      await call("DELETE", `/jobs/${id}`);
      toast(`Deleted ${job.title}.`);
      location.hash = "#/";
    } catch (e) {
      toast(errorText(e));
    }
  };
  return (
    <main className={tab === "candidates" ? "wide" : ""}>
      <p className="crumb"><a href="#/">Jobs</a></p>
      <div className="title"><h1>{job.title}</h1><button className="link quiet" onClick={() => setRemoving(true)}>Delete job</button></div>
      <nav className="tabs" aria-label="Job sections">
        {[["candidates", "Candidates"], ["rules", "Rules"], ["history", "History"]].map(([k, name]) => (
          <a key={k} href={`#/job/${id}${k === "candidates" ? "" : `/${k}`}`} aria-current={tab === k ? "page" : undefined}>{name}</a>
        ))}
      </nav>
      {tab === "rules" ? <RulesTab key={job.version} job={job} company={company} onSaved={setJob} /> : tab === "history" ? <History id={id} /> : <Candidates job={job} />}
      {removing && (
        <Confirm title={`Delete ${job.title}?`} body="Its rules, candidates and decisions are deleted for good." action="Delete job" onYes={remove} onNo={() => setRemoving(false)} />
      )}
    </main>
  );
}

// ---------- candidates ----------

type Progress = { file: string; state: "waiting" | "sending" | Uploaded["status"]; message?: string };

function Candidates({ job }: { job: Job }) {
  const { data: list, error, reload } = useLoad<Candidate[]>(`/jobs/${job.id}/candidates`);
  const { samples } = useOptions();
  const [filter, setFilter] = useState<Outcome | "all">("all");
  const [progress, setProgress] = useState<Progress[]>([]);
  const [dragging, setDragging] = useState(false);
  const picker = useRef<HTMLInputElement>(null);
  const busy = progress.some((p) => p.state === "waiting" || p.state === "sending");

  const send = async (files: File[]) => {
    if (!files.length || busy) return;
    setProgress(files.map((f) => ({ file: f.name, state: "waiting" })));
    const mark = (i: number, p: Partial<Progress>) => setProgress((all) => all.map((x, n) => (n === i ? { ...x, ...p } : x)));
    let next = 0;
    // Three at a time, one file per request, so each file reports for itself.
    const worker = async () => {
      while (next < files.length) {
        const i = next++;
        mark(i, { state: "sending" });
        const form = new FormData();
        form.append("files", files[i]);
        try {
          const [r] = files[i].size > 5 * 1024 * 1024
            ? [{ status: "error" as const, message: "The file is larger than 5 MB." }]
            : await call<Uploaded[]>("POST", `/jobs/${job.id}/candidates`, form);
          mark(i, { state: r.status, message: r.message });
        } catch (e) {
          mark(i, { state: "error", message: errorText(e) });
        }
      }
    };
    await Promise.all([worker(), worker(), worker()]);
    await reload();
  };

  const trySamples = async () => {
    try {
      const files = await Promise.all(samples.map(async (n) => {
        const r = await request(`/api/samples/${n}`);
        if (!r.ok) throw new Error("The sample files could not be loaded.");
        return new File([await r.blob()], n);
      }));
      await send(files);
    } catch (e) {
      setProgress([{ file: "Sample files", state: "error", message: errorText(e) }]);
    }
  };

  // There is no server to link to in the browser version, so the file is made here.
  const saveCsv = async () => {
    try {
      const url = URL.createObjectURL(await (await request(`/api/jobs/${job.id}/export.csv`)).blob());
      const a = Object.assign(document.createElement("a"), { href: url, download: "candidates.csv" });
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 10_000);
    } catch (e) {
      setProgress([{ file: "CSV", state: "error", message: errorText(e) }]);
    }
  };

  const counts = useMemo(() => {
    const c = { all: list?.length ?? 0, shortlist: 0, review: 0, reject: 0 };
    list?.forEach((x) => c[x.final]++);
    return c;
  }, [list]);
  const shown = list?.filter((c) => filter === "all" || c.final === filter) ?? [];
  const heads = list?.[0]?.checks ?? [];
  const finished = progress.filter((p) => p.state !== "waiting" && p.state !== "sending").length;
  const failed = progress.filter((p) => p.state === "error" || p.state === "duplicate");
  const added = progress.filter((p) => p.state === "added").length;

  return (
    <div
      onDragOver={(e) => e.dataTransfer.types.includes("Files") && (e.preventDefault(), setDragging(true))}
      onDragLeave={(e) => e.currentTarget.contains(e.relatedTarget as Node) || setDragging(false)}
      onDrop={(e) => (e.preventDefault(), setDragging(false), void send([...e.dataTransfer.files]))}
    >
      <div className={`drop ${dragging ? "on" : ""}`}>
        <input ref={picker} type="file" multiple hidden accept=".pdf,.docx,.txt" onChange={(e) => (void send([...(e.target.files ?? [])]), (e.target.value = ""))} />
        <button className="btn primary" disabled={busy} onClick={() => picker.current?.click()}>Upload resumes</button>
        <span className="quiet">or drop PDF, DOCX or TXT files here. The files themselves are not kept, only their text.</span>
        {samples.length > 0 && <button className="link" disabled={busy} onClick={trySamples}>Try {samples.length} sample files</button>}
      </div>
      {progress.length > 0 && (
        <div className="progress" role="status">
          {busy ? <p>Screening {finished + 1 > progress.length ? progress.length : finished + 1} of {progress.length}…</p> : (
            <p>
              {added > 0 ? `Screened ${added} ${added === 1 ? "resume" : "resumes"}.` : "Nothing was added."}
              {failed.length > 0 && ` ${failed.length} skipped:`} <button className="link" onClick={() => setProgress([])}>Dismiss</button>
            </p>
          )}
          {failed.length > 0 && <ul>{failed.map((f, i) => <li key={i}><b>{f.file}</b> {f.message}</li>)}</ul>}
        </div>
      )}

      {error && <Problem text={error} retry={reload} />}
      {!list && !error && <Loading />}
      {list?.length === 0 && <div className="empty"><h2>No resumes yet</h2><p>Upload some and they are screened right away.</p></div>}
      {list && list.length > 0 && (
        <>
          <div className="filters">
            {(["all", "shortlist", "review", "reject"] as const).map((k) => (
              <button key={k} aria-pressed={filter === k} onClick={() => setFilter(k)}>{k === "all" ? "Everyone" : OUTCOME[k]} <b>{counts[k]}</b></button>
            ))}
            {IN_BROWSER ? <button className="link" onClick={saveCsv}>Download CSV</button>
              : <a className="link" href={`/api/jobs/${job.id}/export.csv`} download>Download CSV</a>}
          </div>
          {shown.length === 0 ? <p className="quiet pad">Nobody here yet.</p> : (
            <div className="gridwrap" tabIndex={0} role="region" aria-label="Candidates and rules">
              <table className="grid">
                <thead>
                  <tr>
                    <th scope="col">Candidate</th><th scope="col">Outcome</th><th scope="col" className="r">Score</th>
                    {heads.map((h) => (
                      <th scope="col" key={h.source + h.id} className="rulecol" title={h.source === "company" ? "Company rule" : undefined}>
                        {h.must && <em>Must</em>}{h.source === "company" && <em className="co">Company</em>}<span>{h.label}</span>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {shown.map((c) => (
                    <tr key={c.id} onClick={(e) => (e.target as HTMLElement).closest("a") || (location.hash = `#/job/${job.id}/c/${c.id}`)}>
                      <th scope="row"><a href={`#/job/${job.id}/c/${c.id}`}>{c.name}</a></th>
                      <td><Badge outcome={c.final} />{c.decision && <small>Your decision</small>}</td>
                      <td className="r score">{c.score}</td>
                      {c.checks.map((k) => <td key={k.source + k.id} className="m"><Mark state={k.state} title={k.reason} /></td>)}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="key">{(Object.keys(STATE) as (keyof typeof STATE)[]).map((s) => <span key={s}><Mark state={s} /> {STATE[s]}</span>)}</p>
        </>
      )}
    </div>
  );
}

// ---------- rules ----------

function RulesTab({ job, company, onSaved }: { job: Job; company: Company; onSaved: (j: Job) => void }) {
  const [rules, setRules] = useState<Rule[]>(job.policy.rules);
  const [high, setHigh] = useState(job.policy.shortlist_at);
  const [low, setLow] = useState(job.policy.review_at);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [text, setText] = useState(job.description);
  const [drafting, setDrafting] = useState(false);
  const toast = useToast();

  const ready = rules.filter((r) => !incomplete(r));
  const policy = JSON.stringify({ rules: cleanRules(ready), shortlist_at: high, review_at: low });
  const saved = JSON.stringify({ rules: cleanRules(job.policy.rules), shortlist_at: job.policy.shortlist_at, review_at: job.policy.review_at });
  const dirty = policy !== saved || ready.length !== rules.length;
  const total = job.counts.shortlist + job.counts.review + job.counts.reject;

  useEffect(() => {
    const stop = new AbortController();
    const t = setTimeout(async () => {
      try {
        const p = await call<Preview>("POST", `/jobs/${job.id}/preview`, JSON.parse(policy), stop.signal);
        if (!stop.signal.aborted) (setPreview(p), setError(""));
      } catch (e) {
        if (!stop.signal.aborted) (setPreview(null), setError(errorText(e)));
      }
    }, 300);
    return () => (clearTimeout(t), stop.abort());
  }, [policy, job.id]);

  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    addEventListener("beforeunload", warn);
    return () => removeEventListener("beforeunload", warn);
  }, [dirty]);

  const save = async () => {
    setSaving(true);
    try {
      const j = await call<Job & { outcomes_changed: number }>("PUT", `/jobs/${job.id}`, { title: job.title, description: text, policy: JSON.parse(policy) });
      toast(total ? `Saved. ${j.outcomes_changed} of ${total} suggestions changed.` : "Rules saved.");
      onSaved(j);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setSaving(false);
    }
  };
  const draft = async () => {
    setDrafting(true);
    try {
      const d = await call<{ rules: Rule[] }>("POST", "/jobs/draft", { description: text });
      if (d.rules.length) (setRules(d.rules.map((r) => ({ ...r, id: newId() }))), toast(`Drafted ${d.rules.length} rules. Nothing is saved yet.`));
      else setError("No skills, years, degree or city could be found in that text.");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setDrafting(false);
    }
  };

  return (
    <div className="split">
      <div>
        <details className="jd">
          <summary>Draft rules from a job description</summary>
          <textarea aria-label="Job description" rows={9} value={text} maxLength={20000} onChange={(e) => setText(e.target.value)} />
          <button className="btn" disabled={!text.trim() || drafting} onClick={draft}>Replace the rules with a draft</button>
        </details>
        <RuleEditor rules={rules} onChange={setRules} />
        <section className="lines">
          <h3>Score needed</h3>
          <p className="inline">Shortlist from <Num label="Shortlist from" value={high} min={low + 1} max={100} onChange={setHigh} /> and review from <Num label="Review from" value={low} min={0} max={high - 1} onChange={setLow} /></p>
          <p className="quiet">Out of 100. Missing a must-have is never shortlisted, whatever the score. If the resume doesn't answer a must-have, it goes to review.</p>
        </section>
        <p className="quiet">
          {company.rules.length ? <>Company rules also apply: {company.rules.map((r) => r.label).join("; ")}. </> : "No company-wide rules are set. "}
          <a href="#/company">Edit company rules</a>
        </p>
      </div>
      <aside className="card preview" aria-live="polite">
        <h2>{dirty ? "If you save this" : "With these rules"}</h2>
        {error && <Problem text={error} />}
        {preview && (
          <>
            {total === 0 ? <p className="quiet">Upload resumes to see what the rules do.</p> : (
              <dl>{(Object.keys(OUTCOME) as Outcome[]).map((o) => <div key={o}><dt><Badge outcome={o} /></dt><dd>{preview.counts[o]}</dd></div>)}</dl>
            )}
            {dirty && total > 0 && (preview.moves.length === 0 ? <p className="quiet">Nobody's suggested outcome changes.</p> : (
              <ul className="moves">
                {preview.moves.slice(0, 8).map((m) => <li key={m.id}><b>{m.name}</b><span>{OUTCOME[m.from]} to <strong className={m.to}>{OUTCOME[m.to]}</strong></span><small>{m.why}</small></li>)}
                {preview.moves.length > 8 && <li className="quiet">and {preview.moves.length - 8} more</li>}
              </ul>
            ))}
          </>
        )}
        {ready.length !== rules.length && <p className="warn">Finish or remove the empty rule before saving.</p>}
        <div className="row">
          <button className="btn primary" disabled={!dirty || saving || !!error || ready.length !== rules.length} onClick={save}>{saving ? "Saving…" : "Save rules"}</button>
          {dirty && <button className="link" onClick={() => (setRules(job.policy.rules), setHigh(job.policy.shortlist_at), setLow(job.policy.review_at))}>Undo changes</button>}
        </div>
      </aside>
    </div>
  );
}

// ---------- history ----------

function History({ id }: { id: number }) {
  const { data, error, reload } = useLoad<HistoryEvent[]>(`/jobs/${id}/history`);
  if (!data) return error ? <Problem text={error} retry={reload} /> : <Loading />;
  const list = (v: unknown) => (Array.isArray(v) ? (v as string[]) : []);
  return (
    <ol className="history">
      {data.map((e) => {
        const before = list(e.data.before), after = list(e.data.after ?? e.data.rules);
        const gone = before.filter((x) => !after.includes(x)), fresh = after.filter((x) => !before.includes(x));
        const chosen = typeof e.data.after === "string" ? (e.data.after as Outcome) : null;
        return (
          <li key={e.id}>
            <time dateTime={e.at}>{new Date(e.at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })}</time>
            <div>
              <p><b>{e.what}</b>{chosen && <>: {OUTCOME[chosen]}</>} <span className="quiet">by {e.who}</span></p>
              {chosen && chosen !== e.data.suggested && <p className="quiet">The rules suggested {OUTCOME[e.data.suggested as Outcome]}.</p>}
              {typeof e.data.note === "string" && e.data.note && <p>“{e.data.note}”</p>}
              {fresh.length > 0 && <p className="added">Added: {fresh.join("; ")}</p>}
              {gone.length > 0 && <p className="gone">Removed: {gone.join("; ")}</p>}
              {typeof e.data.outcomes_changed === "number" && <p className="quiet">{e.data.outcomes_changed} suggested {e.data.outcomes_changed === 1 ? "outcome" : "outcomes"} changed.</p>}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
