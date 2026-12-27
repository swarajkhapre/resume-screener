import { IN_BROWSER, useStatus } from "#backend";
import { useState } from "react";
import { call, type Company, errorText, type State, useOptions } from "./api";
import { Badge, Mark, Problem } from "./ui";

const EXAMPLE: { name: string; out: "shortlist" | "review" | "reject"; marks: State[] }[] = [
  { name: "Ananya Iyer", out: "shortlist", marks: ["met", "met", "met", "met"] },
  { name: "Dev Malhotra", out: "review", marks: ["met", "met", "missed", "met"] },
  { name: "Farhan Sheikh", out: "reject", marks: ["met", "missed", "met", "partial"] },
];

export function Landing({ onIn }: { onIn: (c: Company) => void }) {
  const [mode, setMode] = useState<"demo" | "in" | "up">("demo");
  const { signup } = useOptions();
  const status = useStatus();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const go = async (path: string, body?: unknown) => {
    setBusy(true);
    setError("");
    try {
      onIn(await call<Company>("POST", path, body));
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  };
  const submit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    void go(mode === "in" ? "/login" : "/signup", Object.fromEntries(new FormData(e.currentTarget)));
  };
  const swap = (m: typeof mode) => (setMode(m), setError(""));

  return (
    <main className="landing">
      <section>
        <h1>Screen resumes by your own rules</h1>
        <p className="lead">Set what each job needs. Every resume is checked against it, and every answer points to the line it came from.</p>
        {error && <Problem text={error} />}
        {mode === "demo" ? (
          <>
            <button className="btn primary big" disabled={busy} onClick={() => go("/demo")}>{busy ? status || "Setting up…" : "Open the demo"}</button>
            <p className="quiet">
              {IN_BROWSER ? "No sign-up. The whole app runs in this browser tab, so resumes you open never leave your computer. The first start downloads about 15 MB."
                : "No sign-up. You get a private workspace with sample jobs and resumes, deleted after 24 hours."}
            </p>
            {signup && <p>
              <button className="link" onClick={() => swap("in")}>Sign in</button> or <button className="link" onClick={() => swap("up")}>create a company account</button>
            </p>}
          </>
        ) : (
          <form onSubmit={submit} className="stack" key={mode}>
            {mode === "up" && <label>Company name<input name="company" required maxLength={80} autoComplete="organization" autoFocus /></label>}
            <label>Work email<input name="email" type="email" required maxLength={254} autoComplete="email" autoFocus={mode === "in"} /></label>
            <label>
              Password{mode === "up" && " (10 characters or more)"}
              <input name="password" type="password" required minLength={mode === "up" ? 10 : 1} maxLength={200} autoComplete={mode === "up" ? "new-password" : "current-password"} />
            </label>
            <div className="row">
              <button className="btn primary" disabled={busy}>{mode === "up" ? "Create account" : "Sign in"}</button>
              <button type="button" className="link" onClick={() => swap(mode === "up" ? "in" : "up")}>{mode === "up" ? "I have an account" : "Create an account"}</button>
              <button type="button" className="link" onClick={() => swap("demo")}>Back to the demo</button>
            </div>
          </form>
        )}
      </section>
      <figure className="card example">
        <table>
          <caption>Senior Data Analyst</caption>
          <thead><tr><th>Candidate</th><th>SQL + Python</th><th>3 years</th><th>Mumbai</th><th>Degree</th></tr></thead>
          <tbody>
            {EXAMPLE.map((r) => (
              <tr key={r.name}><th scope="row">{r.name}<Badge outcome={r.out} /></th>{r.marks.map((m, i) => <td key={i}><Mark state={m} /></td>)}</tr>
            ))}
          </tbody>
        </table>
        <figcaption>Each column is a rule you set. All people shown are fictional.</figcaption>
      </figure>
    </main>
  );
}
