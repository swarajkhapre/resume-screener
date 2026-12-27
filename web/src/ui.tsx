import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import type { Counts, Outcome, State } from "./api";

export const OUTCOME: Record<Outcome, string> = { shortlist: "Shortlist", review: "Review", reject: "Not a match" };
export const STATE: Record<State, string> = { met: "Met", partial: "Partly met", missed: "Not met", unknown: "Resume doesn't say" };

const PATHS: Record<State, string> = {
  met: "M3.5 8.5l3 3 6-7",
  partial: "M3 9.5c1.6-3 3.4-3 5-1.5s3.4 1.5 5-1.5",
  missed: "M4 4l8 8M12 4l-8 8",
  unknown: "M5.6 6a2.4 2.4 0 1 1 3.6 2.1c-.8.45-1.2.9-1.2 1.7M8 12.3v.1",
};

export function Mark({ state, title }: { state: State; title?: string }) {
  return (
    <span className={`mark ${state}`} title={title}>
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d={PATHS[state]} /></svg>
      <span className="sr">{STATE[state]}</span>
    </span>
  );
}

export const Badge = ({ outcome, children }: { outcome: Outcome; children?: ReactNode }) => (
  <span className={`badge ${outcome}`}>{children ?? OUTCOME[outcome]}</span>
);

export function Tally({ counts }: { counts: Counts }) {
  const total = counts.shortlist + counts.review + counts.reject;
  if (!total) return <p className="quiet">No resumes yet</p>;
  return (
    <div className="tally">
      <div className="tallybar" aria-hidden="true">
        {(Object.keys(OUTCOME) as Outcome[]).map((o) => counts[o] > 0 && <i key={o} className={o} style={{ flexGrow: counts[o] }} />)}
      </div>
      <p>
        {(Object.keys(OUTCOME) as Outcome[]).map((o) => (
          <span key={o}><b>{counts[o]}</b> {OUTCOME[o].toLowerCase()}</span>
        ))}
      </p>
    </div>
  );
}

export const Problem = ({ text, retry }: { text: string; retry?: () => void }) => (
  <div className="problem" role="alert">
    <span>{text}</span>
    {retry && <button className="link" onClick={retry}>Try again</button>}
  </div>
);

export const Loading = () => <p className="quiet loading" role="status">Loading…</p>;

// ---------- toast ----------

const ToastContext = createContext<(text: string) => void>(() => {});
export const useToast = () => useContext(ToastContext);

export function Toasts({ children }: { children: ReactNode }) {
  const [text, setText] = useState("");
  const timer = useRef(0);
  const show = (t: string) => {
    clearTimeout(timer.current);
    setText(t);
    timer.current = window.setTimeout(() => setText(""), 5000);
  };
  return (
    <ToastContext value={show}>
      {children}
      <div className="toast" role="status">{text && <span>{text}</span>}</div>
    </ToastContext>
  );
}

// ---------- confirm ----------

export function Confirm({ title, body, action, onYes, onNo }: { title: string; body: string; action: string; onYes: () => void; onNo: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => ref.current?.showModal(), []);
  return (
    <dialog ref={ref} onClose={onNo} aria-labelledby="confirm-title">
      <h2 id="confirm-title">{title}</h2>
      <p>{body}</p>
      <div className="row end">
        <button className="btn" onClick={onNo} autoFocus>Cancel</button>
        <button className="btn danger" onClick={onYes}>{action}</button>
      </div>
    </dialog>
  );
}

// ---------- list of short terms ----------

export function Terms({ label, value, onChange, suggest = [], placeholder, max = 25 }: {
  label: string; value: string[]; onChange: (v: string[]) => void; suggest?: string[]; placeholder: string; max?: number;
}) {
  const [text, setText] = useState("");
  const [active, setActive] = useState(0);
  const [open, setOpen] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const q = text.trim().toLowerCase();
  const have = new Set(value.map((v) => v.toLowerCase()));
  const options = q
    ? suggest.filter((s) => s.toLowerCase().includes(q) && !have.has(s.toLowerCase()))
        .sort((a, b) => Number(b.toLowerCase().startsWith(q)) - Number(a.toLowerCase().startsWith(q))).slice(0, 6)
    : [];
  const listId = `opts-${label.replace(/\W+/g, "-")}`;

  const add = (raw: string) => {
    const known = new Map(suggest.map((s) => [s.toLowerCase(), s]));
    const next = [...value];
    for (const part of raw.split(/[,;\n]/)) {
      const t = part.trim().slice(0, 60);
      if (t && next.length < max && !next.some((n) => n.toLowerCase() === t.toLowerCase())) next.push(known.get(t.toLowerCase()) ?? t);
    }
    if (next.length !== value.length) onChange(next);
    setText("");
    setActive(0);
  };

  return (
    <div className="terms" onClick={() => input.current?.focus()}>
      {value.map((v) => (
        <span className="chip" key={v}>
          {v}
          <button type="button" aria-label={`Remove ${v}`} onClick={(e) => (e.stopPropagation(), onChange(value.filter((x) => x !== v)))}>×</button>
        </span>
      ))}
      <input
        ref={input} value={text} aria-label={label} placeholder={value.length ? "" : placeholder} maxLength={600}
        role="combobox" aria-expanded={open && options.length > 0} aria-controls={listId} aria-autocomplete="list"
        aria-activedescendant={open && options[active - 1] ? `${listId}-${active - 1}` : undefined}
        onFocus={() => setOpen(true)}
        onBlur={() => (setOpen(false), text.trim() && add(text))}
        onChange={(e) => (/[,;\n]/.test(e.target.value) ? add(e.target.value) : (setText(e.target.value), setActive(0), setOpen(true)))}
        onPaste={(e) => {
          const t = e.clipboardData.getData("text");
          if (/[,;\n]/.test(t)) (e.preventDefault(), add(t));
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter") (e.preventDefault(), add(open && options[active - 1] ? options[active - 1] : text));
          else if (e.key === "ArrowDown" && options.length) (e.preventDefault(), setActive((a) => (a % options.length) + 1));
          else if (e.key === "ArrowUp" && options.length) (e.preventDefault(), setActive((a) => (a <= 1 ? options.length : a - 1)));
          else if (e.key === "Escape") setOpen(false);
          else if (e.key === "Backspace" && !text && value.length) onChange(value.slice(0, -1));
        }}
      />
      {open && options.length > 0 && (
        <ul className="options" role="listbox" id={listId}>
          {options.map((o, i) => (
            <li key={o} id={`${listId}-${i}`} role="option" aria-selected={i === active - 1} onMouseDown={(e) => (e.preventDefault(), add(o))}>{o}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
