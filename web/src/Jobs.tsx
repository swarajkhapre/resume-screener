import { useState } from "react";
import { call, cleanRules, errorText, type Job, type Rule, useLoad } from "./api";
import { Loading, Problem, Tally, useToast } from "./ui";

export function Jobs() {
  const { data: jobs, error, reload } = useLoad<Job[]>("/jobs");
  return (
    <main>
      <div className="title"><h1>Jobs</h1><a className="btn primary" href="#/new">New job</a></div>
      {error && <Problem text={error} retry={reload} />}
      {!jobs && !error && <Loading />}
      {jobs?.length === 0 && (
        <div className="empty">
          <h2>Add your first job</h2>
          <p>Paste a job description and the rules are drafted for you to edit.</p>
          <a className="btn primary" href="#/new">New job</a>
        </div>
      )}
      <ul className="jobs">
        {jobs?.map((j) => (
          <li key={j.id}>
            <a className="card" href={`#/job/${j.id}`}>
              <div><h2>{j.title}</h2><p className="quiet">{j.policy.rules.length} {j.policy.rules.length === 1 ? "rule" : "rules"}</p></div>
              <Tally counts={j.counts} />
            </a>
          </li>
        ))}
      </ul>
    </main>
  );
}

export function NewJob() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const toast = useToast();
  const submit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const description = String(f.get("description")).trim();
    setBusy(true);
    setError("");
    try {
      const rules = description ? (await call<{ rules: Rule[] }>("POST", "/jobs/draft", { description })).rules : [];
      const job = await call<Job>("POST", "/jobs", { title: f.get("title"), description, policy: { rules: cleanRules(rules), shortlist_at: 70, review_at: 45 } });
      toast(rules.length ? `Drafted ${rules.length} rules from the description. Check them before you upload.` : "Job created. Add its rules next.");
      location.hash = `#/job/${job.id}/rules`;
    } catch (err) {
      setError(errorText(err));
      setBusy(false);
    }
  };
  return (
    <main className="narrow">
      <h1>New job</h1>
      {error && <Problem text={error} />}
      <form className="stack" onSubmit={submit}>
        <label>Job title<input name="title" required maxLength={120} autoFocus /></label>
        <label>
          Job description
          <span className="quiet">Skills, years, degree, city and notice period become draft rules you can edit.</span>
          <textarea name="description" rows={14} maxLength={20000} />
        </label>
        <div className="row"><button className="btn primary" disabled={busy}>{busy ? "Creating…" : "Create job"}</button><a className="btn" href="#/">Cancel</a></div>
      </form>
    </main>
  );
}
