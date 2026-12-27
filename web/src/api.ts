import { send } from "#backend";
import { useCallback, useEffect, useState } from "react";

export type Outcome = "shortlist" | "review" | "reject";
export type State = "met" | "partial" | "missed" | "unknown";
type Base = { id: string; must: boolean; weight: number; label?: string };
export type Rule = Base &
  (
    | { kind: "skills"; skills: string[]; at_least: number | null; at_work: boolean }
    | { kind: "skill_years"; skills: string[]; years: number }
    | { kind: "experience"; years: number; internships: boolean }
    | { kind: "education"; level: number; terms: string[] }
    | { kind: "location"; cities: string[]; relocate: boolean }
    | { kind: "notice"; days: number }
    | { kind: "title"; titles: string[] }
    | { kind: "keywords"; terms: string[]; at_least: number }
  );
export type Kind = Rule["kind"];
export type Policy = { rules: Rule[]; shortlist_at: number; review_at: number };
export type Counts = Record<Outcome, number>;
export type Company = { name: string; who: string; hide_names: boolean; has_key: boolean; rules: Rule[]; demo_until: string | null };
export type Job = { id: number; title: string; description: string; version: number; policy: Policy; counts: Counts };
export type Check = { id: string; source: "company" | "job"; label: string; state: State; must: boolean; reason: string };
export type FullCheck = Check & { weight: number; points: number; lines: number[] };
export type Candidate = {
  id: number; name: string; hidden: boolean; score: number; outcome: Outcome; decision: Outcome | null; final: Outcome; why: string; checks: Check[];
};
export type Detail = Omit<Candidate, "checks"> & {
  checks: FullCheck[]; job: { id: number; title: string }; note: string; file: string | null; email: string | null; phone: string | null;
  city: string | null; years: number | null; degree: string | null; notice: number | null; text: string;
  jobs: { title: string; start: number; end: number | null; internship: boolean; line: number }[];
};
export type Uploaded = { file: string; status: "added" | "duplicate" | "error"; message?: string; candidate?: Candidate };
export type Preview = { counts: Counts; moves: { id: number; name: string; from: Outcome; to: Outcome; why: string }[] };
export type HistoryEvent = { id: number; at: string; who: string; what: string; data: Record<string, unknown> };
export type Options = { signup: boolean; skills: string[]; cities: string[]; samples: string[] };

/** The in-browser version could not start; the message is for the visitor. */
export class StartError extends Error {}

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

export const signedOut = new EventTarget();

export async function call<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let res: Response;
  try {
    const form = body instanceof FormData;
    res = await send(`/api${path}`, {
      method, signal,
      headers: body && !form ? { "Content-Type": "application/json" } : undefined,
      body: form ? body : body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new ApiError(e instanceof StartError ? e.message : "Can't reach the server. Check your connection and try again.", 0);
  }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401 && path !== "/login" && path !== "/me") signedOut.dispatchEvent(new Event("out"));
    throw new ApiError(typeof data?.detail === "string" ? data.detail : "Something went wrong. Try again.", res.status);
  }
  return data as T;
}

export const errorText = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong. Try again.");

/** Load on mount and whenever the path changes. */
export function useLoad<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(
    async (signal?: AbortSignal) => {
      try {
        const d = await call<T>("GET", path, undefined, signal);
        if (!signal?.aborted) (setData(d), setError(""));
      } catch (e) {
        if (!signal?.aborted) setError(errorText(e));
      }
    },
    [path],
  );
  useEffect(() => {
    const stop = new AbortController();
    setData(null);
    void load(stop.signal);
    return () => stop.abort();
  }, [load]);
  return { data, setData, error, reload: () => load() };
}

let optionsOnce: Promise<Options> | null = null;
export function useOptions(): Options {
  const [o, set] = useState<Options>({ signup: false, skills: [], cities: [], samples: [] });
  useEffect(() => {
    optionsOnce ??= call<Options>("GET", "/options").catch((e) => ((optionsOnce = null), Promise.reject(e)));
    optionsOnce.then(set, () => {});
  }, []);
  return o;
}

export const cleanRules = (rules: Rule[]) => rules.map(({ label: _, ...r }) => r);
