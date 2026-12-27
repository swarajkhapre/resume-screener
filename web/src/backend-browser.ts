/** GitHub Pages has no server, so the same Python backend runs in a web worker on the visitor's computer. */

import { useSyncExternalStore } from "react";
import { StartError } from "./api";
import type { Reply, Request } from "./worker";

export const IN_BROWSER: boolean = true;
const FLAG = "resume-screener-session";

let status = "";
const watchers = new Set<() => void>();
const say = (s: string) => ((status = s), watchers.forEach((w) => w()));
export const useStatus = () => useSyncExternalStore((w) => (watchers.add(w), () => watchers.delete(w)), () => status);

type Waiting = { resolve: (r: Response) => void; reject: (e: Error) => void };
const waiting = new Map<number, Waiting>();
let worker: Worker | null = null;
let next = 1;

function fail(message: string) {
  worker?.terminate();
  worker = null; // the next request starts afresh
  say("");
  waiting.forEach((w) => w.reject(new StartError(message)));
  waiting.clear();
}

function start(): Worker {
  const w = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
  w.onmessage = ({ data }: MessageEvent<Reply>) => {
    if (data.kind === "status") return say(data.text);
    if (data.kind === "failed") return fail(data.text);
    const wait = waiting.get(data.id);
    waiting.delete(data.id);
    wait?.resolve(new Response(data.status === 204 ? null : data.body, { status: data.status, headers: data.headers }));
  };
  w.onerror = () => fail("The app could not start in this browser. Try a recent version of Chrome, Edge, Firefox or Safari.");
  return w;
}

const store = (on: boolean) => {
  try {
    if (on) localStorage.setItem(FLAG, "1");
    else localStorage.removeItem(FLAG);
  } catch { /* private browsing: the demo still works, it just isn't remembered */ }
};
export const hasSession = () => {
  try {
    return localStorage.getItem(FLAG) === "1";
  } catch {
    return false;
  }
};

export async function send(path: string, init: RequestInit = {}): Promise<Response> {
  const method = init.method ?? "GET";
  const pdfs: ArrayBuffer[] = [];
  if (init.body instanceof FormData) {
    for (const f of init.body.values()) if (f instanceof File && /\.pdf$/i.test(f.name)) pdfs.push(await f.arrayBuffer());
  }
  // Letting Request build the body gives the same bytes a server would get.
  const packed = new globalThis.Request("http://local/", { method: "POST", body: init.body ?? "", headers: init.headers });
  const body = await packed.arrayBuffer();
  init.signal?.throwIfAborted();
  worker ??= start();
  const id = next++;
  const res = await new Promise<Response>((resolve, reject) => {
    waiting.set(id, { resolve, reject });
    worker!.postMessage({ id, method, path, type: packed.headers.get("content-type") ?? "", body, pdfs } satisfies Request, [body, ...pdfs]);
  });
  init.signal?.throwIfAborted();
  if (res.ok && path === "/api/demo") store(true);
  if (path === "/api/logout" || (res.status === 401 && path === "/api/me")) store(false);
  return res;
}

// Start downloading while the visitor reads the first page.
worker = start();
