import { useEffect, useId, useState } from "react";
import { type Kind, type Rule, useOptions } from "./api";
import { Terms } from "./ui";

const KINDS: { kind: Kind; name: string; hint: string }[] = [
  { kind: "skills", name: "Skills", hint: "All of a list, or at least some of it" },
  { kind: "skill_years", name: "Years with a skill", hint: "Added up from the jobs that mention it" },
  { kind: "experience", name: "Total experience", hint: "Overlapping jobs are counted once" },
  { kind: "education", name: "Education", hint: "Lowest degree, and fields if you like" },
  { kind: "location", name: "Location", hint: "Cities, with or without relocation" },
  { kind: "notice", name: "Notice period", hint: "The longest wait you accept" },
  { kind: "title", name: "Job titles held", hint: "Any past or current title" },
  { kind: "keywords", name: "Words in the resume", hint: "Certificates, industries, tools" },
];

export const newId = () => Math.random().toString(36).slice(2, 10);

function blank(kind: Kind): Rule {
  const base = { id: newId(), must: false, weight: 2 };
  switch (kind) {
    case "skills": return { ...base, kind, skills: [], at_least: null, at_work: false };
    case "skill_years": return { ...base, kind, skills: [], years: 2 };
    case "experience": return { ...base, kind, years: 3, internships: false };
    case "education": return { ...base, kind, level: 2, terms: [] };
    case "location": return { ...base, kind, cities: [], relocate: true };
    case "notice": return { ...base, kind, days: 60 };
    case "title": return { ...base, kind, titles: [] };
    case "keywords": return { ...base, kind, terms: [], at_least: 1 };
  }
}

/** A rule that is still missing its list can't be saved or previewed. */
export const incomplete = (r: Rule) =>
  (r.kind === "skills" && !r.skills.length) || (r.kind === "skill_years" && !r.skills.length) || (r.kind === "location" && !r.cities.length) ||
  (r.kind === "title" && !r.titles.length) || (r.kind === "keywords" && !r.terms.length);

function Num({ value, onChange, min, max, step = 1, label }: { value: number; onChange: (n: number) => void; min: number; max: number; step?: number; label: string }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText((t) => (Number(t) === value && t !== "" ? t : String(value))), [value]);
  return (
    <input
      type="number" className="num" aria-label={label} value={text} min={min} max={max} step={step}
      onChange={(e) => {
        setText(e.target.value);
        const n = Number(e.target.value);
        if (e.target.value !== "" && n >= min && n <= max && Number.isInteger(n / step)) onChange(n);
      }}
      onBlur={() => setText(String(value))}
    />
  );
}

function Check({ checked, onChange, children }: { checked: boolean; onChange: (b: boolean) => void; children: string }) {
  return <label className="check"><input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />{children}</label>;
}

function Fields({ rule: r, set }: { rule: Rule; set: (r: Rule) => void }) {
  const { skills, cities } = useOptions();
  switch (r.kind) {
    case "skills": {
      const need = r.at_least ?? r.skills.length;
      return (
        <>
          <Terms label="Skills" value={r.skills} suggest={skills} placeholder="Type a skill and press Enter"
            onChange={(v) => set({ ...r, skills: v, at_least: r.at_least && r.at_least < v.length ? r.at_least : null })} />
          <div className="row">
            {r.skills.length > 1 && (
              <label className="inline">Needs
                <select value={need} onChange={(e) => set({ ...r, at_least: Number(e.target.value) === r.skills.length ? null : Number(e.target.value) })}>
                  {r.skills.map((_, i) => <option key={i} value={i + 1}>{i + 1 === r.skills.length ? `all ${i + 1}` : `at least ${i + 1}`}</option>)}
                </select>
              </label>
            )}
            <Check checked={r.at_work} onChange={(b) => set({ ...r, at_work: b })}>Only count skills used in a job</Check>
          </div>
        </>
      );
    }
    case "skill_years":
      return (
        <div className="row">
          <span className="inline">At least <Num label="Years" value={r.years} min={0.5} max={30} step={0.5} onChange={(years) => set({ ...r, years })} /> years of</span>
          <div className="grow"><Terms label="Skill" max={1} value={r.skills} suggest={skills} placeholder="One skill" onChange={(v) => set({ ...r, skills: v })} /></div>
        </div>
      );
    case "experience":
      return (
        <div className="row">
          <span className="inline">At least <Num label="Years" value={r.years} min={0.5} max={40} step={0.5} onChange={(years) => set({ ...r, years })} /> years</span>
          <Check checked={r.internships} onChange={(b) => set({ ...r, internships: b })}>Count internships</Check>
        </div>
      );
    case "education":
      return (
        <>
          <label className="inline">At least a
            <select value={r.level} onChange={(e) => set({ ...r, level: Number(e.target.value) })}>
              <option value={1}>diploma</option><option value={2}>bachelor's</option><option value={3}>master's</option><option value={4}>doctorate</option>
            </select>
          </label>
          <Terms label="Fields of study" max={15} value={r.terms} placeholder="Any field, or list the ones you accept" onChange={(v) => set({ ...r, terms: v })}
            suggest={["Computer Science", "Information Technology", "Engineering", "Statistics", "Mathematics", "Economics", "Commerce", "Finance", "Business"]} />
        </>
      );
    case "location":
      return (
        <>
          <Terms label="Cities" value={r.cities} suggest={cities} placeholder="Type a city and press Enter" onChange={(v) => set({ ...r, cities: v })} />
          <Check checked={r.relocate} onChange={(b) => set({ ...r, relocate: b })}>Accept people who say they will relocate</Check>
        </>
      );
    case "notice":
      return <span className="inline">Can join within <Num label="Days" value={r.days} min={0} max={365} onChange={(days) => set({ ...r, days })} /> days</span>;
    case "title":
      return <Terms label="Job titles" value={r.titles} placeholder="Type a title and press Enter" onChange={(v) => set({ ...r, titles: v })} />;
    case "keywords":
      return (
        <>
          <Terms label="Words or phrases" value={r.terms} placeholder="Type a word or phrase and press Enter"
            onChange={(v) => set({ ...r, terms: v, at_least: Math.max(1, Math.min(r.at_least, v.length)) })} />
          {r.terms.length > 1 && (
            <label className="inline">Needs
              <select value={r.at_least} onChange={(e) => set({ ...r, at_least: Number(e.target.value) })}>
                {r.terms.map((_, i) => <option key={i} value={i + 1}>{i + 1 === r.terms.length ? `all ${i + 1}` : `at least ${i + 1}`}</option>)}
              </select>
            </label>
          )}
        </>
      );
  }
}

export function RuleEditor({ rules, onChange, limit = 20 }: { rules: Rule[]; onChange: (r: Rule[]) => void; limit?: number }) {
  const [adding, setAdding] = useState(false);
  const menu = useId();
  const set = (i: number, r: Rule) => onChange(rules.map((x, n) => (n === i ? r : x)));
  return (
    <div className="rules">
      {rules.map((r, i) => {
        const name = KINDS.find((k) => k.kind === r.kind)!.name;
        return (
          <fieldset className="rule" key={r.id}>
            <legend className="sr">{name}</legend>
            <div className="rulehead">
              <h3>{name}</h3>
              <label className="check must"><input type="checkbox" checked={r.must} onChange={(e) => set(i, { ...r, must: e.target.checked })} />Must have</label>
              <label className="inline">Importance
                <select value={r.weight} onChange={(e) => set(i, { ...r, weight: Number(e.target.value) })}>
                  <option value={1}>Low</option><option value={2}>Medium</option><option value={3}>High</option>
                </select>
              </label>
              <button type="button" className="link quiet" aria-label={`Remove the ${name.toLowerCase()} rule`} onClick={() => onChange(rules.filter((_, n) => n !== i))}>Remove</button>
            </div>
            <Fields rule={r} set={(x) => set(i, x)} />
          </fieldset>
        );
      })}
      {rules.length < limit && (
        <div className="adder">
          <button type="button" className="btn" aria-expanded={adding} aria-controls={menu} onClick={() => setAdding(!adding)}>Add a rule</button>
          {adding && (
            <div className="kinds" id={menu}>
              {KINDS.map((k) => (
                <button type="button" key={k.kind} onClick={() => (onChange([...rules, blank(k.kind)]), setAdding(false))}>
                  <b>{k.name}</b><span>{k.hint}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export { Num };
