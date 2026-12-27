import { IN_BROWSER } from "#backend";
import { useState } from "react";
import { call, cleanRules, type Company, errorText, type Rule } from "./api";
import { incomplete, RuleEditor } from "./Rules";
import { Confirm, Problem, useToast } from "./ui";

export function CompanyPage({ company, onChange }: { company: Company; onChange: (c: Company) => void }) {
  const [name, setName] = useState(company.name);
  const [rules, setRules] = useState<Rule[]>(company.rules);
  const [hide, setHide] = useState(company.hide_names);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const unfinished = rules.some(incomplete);
  const dirty = name !== company.name || hide !== company.hide_names || JSON.stringify(cleanRules(rules)) !== JSON.stringify(cleanRules(company.rules));

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const c = await call<Company & { outcomes_changed: number }>("PUT", "/company", { name, hide_names: hide, rules: cleanRules(rules) });
      onChange(c);
      setRules(c.rules);
      setName(c.name);
      toast(c.outcomes_changed ? `Saved. ${c.outcomes_changed} suggestions changed across your jobs.` : "Saved.");
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="narrow">
      <h1>Company</h1>
      <form onSubmit={save} className="stack">
        <label>Name<input value={name} required maxLength={80} onChange={(e) => setName(e.target.value)} /></label>
        <section>
          <h2>Rules for every job</h2>
          <p className="quiet">These are added to each job's own rules. Saving screens every candidate again.</p>
          <RuleEditor rules={rules} onChange={setRules} limit={10} />
        </section>
        <section>
          <h2>Fair screening</h2>
          <label className="check"><input type="checkbox" checked={hide} onChange={(e) => setHide(e.target.checked)} />Hide names and contact details until someone is shortlisted by a person</label>
          <p className="quiet">Rules about age, gender, religion, marital status and similar traits are always refused.</p>
        </section>
        {error && <Problem text={error} />}
        <div className="row">
          <button className="btn primary" disabled={!dirty || busy || unfinished}>{busy ? "Saving…" : "Save company"}</button>
          {unfinished && <span className="warn">Finish or remove the empty rule first.</span>}
        </div>
      </form>
      {!IN_BROWSER && <ApiKey has={company.has_key} onChange={(has_key) => onChange({ ...company, has_key })} />}
    </main>
  );
}

function ApiKey({ has, onChange }: { has: boolean; onChange: (has: boolean) => void }) {
  const [key, setKey] = useState("");
  const [error, setError] = useState("");
  const [asking, setAsking] = useState(false);
  const toast = useToast();
  const create = async () => {
    setAsking(false);
    try {
      setKey((await call<{ key: string }>("POST", "/company/key")).key);
      setError("");
      onChange(true);
    } catch (e) {
      setError(errorText(e));
    }
  };
  const remove = async () => {
    try {
      await call("DELETE", "/company/key");
      setKey("");
      onChange(false);
      toast("API key removed. Systems using it are cut off.");
    } catch (e) {
      setError(errorText(e));
    }
  };
  return (
    <section className="apikey">
      <h2>Connect another system</h2>
      <p className="quiet">With an API key, your careers page or hiring software can send resumes in and read the results. <a href="/api/docs" target="_blank" rel="noreferrer">API reference</a></p>
      {error && <Problem text={error} />}
      {key && (
        <>
          <p>Copy the key now. It won't be shown again.</p>
          <div className="row"><code className="key-text">{key}</code><button className="btn" onClick={() => navigator.clipboard.writeText(key).then(() => toast("Key copied."), () => toast("Select the key and copy it by hand."))}>Copy</button></div>
          <pre>{`curl -H "X-API-Key: YOUR_KEY" -F "files=@resume.pdf" \\\n  ${location.origin}/api/jobs/JOB_ID/candidates`}</pre>
        </>
      )}
      <div className="row">
        <button className="btn" onClick={() => (has ? setAsking(true) : create())}>{has ? "Replace the key" : "Create an API key"}</button>
        {has && <button className="link" onClick={remove}>Remove the key</button>}
      </div>
      {asking && <Confirm title="Replace the API key?" body="Systems using the current key stop working until you give them the new one." action="Replace key" onYes={create} onNo={() => setAsking(false)} />}
    </section>
  );
}
