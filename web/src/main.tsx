import "@fontsource-variable/hanken-grotesk";
import "./styles.css";
import { hasSession, IN_BROWSER, useStatus } from "#backend";
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { ApiError, call, type Company, errorText, signedOut } from "./api";
import { CandidatePage } from "./CandidatePage";
import { CompanyPage } from "./CompanyPage";
import { JobPage } from "./JobPage";
import { Jobs, NewJob } from "./Jobs";
import { Landing } from "./Landing";
import { Loading, Problem, Toasts } from "./ui";

function useHash() {
  const [hash, set] = useState(location.hash);
  useEffect(() => {
    const on = () => (set(location.hash), scrollTo(0, 0));
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  return hash.replace(/^#\/?/, "").split("/");
}

function Page({ company, setCompany }: { company: Company; setCompany: (c: Company) => void }) {
  const [a, b, c, d] = useHash();
  if (a === "") return <Jobs />;
  if (a === "new") return <NewJob />;
  if (a === "company") return <CompanyPage company={company} onChange={setCompany} />;
  if (a === "job" && Number(b)) {
    if (c === "c" && Number(d)) return <CandidatePage key={d} job={Number(b)} id={Number(d)} />;
    return <JobPage key={b} id={Number(b)} tab={c === "rules" || c === "history" ? c : "candidates"} company={company} />;
  }
  return <main><h1>Page not found</h1><p><a href="#/">Go to jobs</a></p></main>;
}

function App() {
  const [company, setCompany] = useState<Company | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const [error, setError] = useState("");
  const status = useStatus();
  const load = () => {
    if (!hasSession()) return setState("ready");
    setState("loading");
    call<Company>("GET", "/me").then(
      (c) => (setCompany(c), setState("ready")),
      (e) => (e instanceof ApiError && e.status === 401 ? setState("ready") : (setError(errorText(e)), setState("error"))),
    );
  };
  useEffect(() => {
    load();
    const out = () => setCompany(null);
    signedOut.addEventListener("out", out);
    return () => signedOut.removeEventListener("out", out);
  }, []);
  const leave = async () => {
    await call("POST", "/logout").catch(() => {});
    setCompany(null);
    history.replaceState(null, "", "#/");
  };

  return (
    <>
      <a className="skip" href="#root" onClick={(e) => (e.preventDefault(), document.querySelector("main")?.scrollIntoView())}>Skip to content</a>
      <header className="top">
        <a className="brand" href="#/"><img src={`${import.meta.env.BASE_URL}icon.svg`} alt="" width="24" height="24" />Resume Screener</a>
        {company && (
          <nav aria-label="Main">
            <a href="#/">Jobs</a><a href="#/company">Company</a>
            <button className="link quiet" onClick={leave}>{company.demo_until ? "Leave demo" : "Sign out"}</button>
          </nav>
        )}
      </header>
      {company?.demo_until && <p className="demo">{IN_BROWSER ? "Demo workspace, kept only in this browser." : "Demo workspace, only you can see it."} Deleted {new Date(company.demo_until).toLocaleString(undefined, { weekday: "short", hour: "numeric", minute: "2-digit" })}.</p>}
      {state === "loading" ? <main>{status ? <p className="quiet" role="status">{status}</p> : <Loading />}</main> : state === "error" ? <main><Problem text={error} retry={load} /></main>
        : company ? <Page company={company} setCompany={setCompany} /> : <Landing onIn={(c) => (history.replaceState(null, "", "#/"), setCompany(c))} />}
    </>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><Toasts><App /></Toasts></StrictMode>);
