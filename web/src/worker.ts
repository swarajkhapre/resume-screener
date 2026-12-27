import { PDFiumLibrary } from "@hyzyla/pdfium";
import pdfiumWasm from "@hyzyla/pdfium/pdfium.wasm?url";
import type { loadPyodide as Load } from "pyodide";
import boot from "./boot.py?raw";

export type Request = { id: number; method: string; path: string; type: string; body: ArrayBuffer; pdfs: ArrayBuffer[] };
export type Reply =
  | { kind: "status"; text: string }
  | { kind: "failed"; text: string }
  | { kind: "response"; id: number; status: number; headers: [string, string][]; body: ArrayBuffer };

const MAX_PAGES = 15; // as in parse.py
const post = (r: Reply, move: Transferable[] = []) => (self as unknown as Worker).postMessage(r, move);
const say = (text: string) => post({ kind: "status", text });
const site = new URL(import.meta.env.BASE_URL, self.location.origin);

async function start() {
  say("Downloading Python…");
  const home = new URL("pyodide/", site).href;
  const { loadPyodide } = (await import(/* @vite-ignore */ `${home}pyodide.mjs`)) as { loadPyodide: typeof Load };
  const parts: { packages: string[]; wheels: string[] } = await get("python/parts.json").then((r) => r.json());
  const [py, code, ...wheels] = await Promise.all([
    loadPyodide({ indexURL: home, packages: parts.packages }),
    ...["app.zip", ...parts.wheels].map((n) => get(`python/${n}`).then((r) => r.arrayBuffer())),
  ]);
  say("Starting the app…");
  const packages = py.runPython("import site; site.getsitepackages()[0]") as string;
  for (const w of wheels) py.unpackArchive(w, "wheel", { extractDir: packages });
  py.unpackArchive(code, "zip", { extractDir: "/srv" });

  // /data is kept in this browser's IndexedDB, so a reload finds the same workspace.
  const sync = (load: boolean) => new Promise<void>((done) => py.FS.syncfs(load, (e: unknown) => (e && console.warn("Workspace not saved", e), done())));
  py.FS.mkdirTree("/data");
  py.FS.mount(py.FS.filesystems.IDBFS, {}, "/data");
  await sync(true);
  const pdfium = await PDFiumLibrary.init({ wasmUrl: new URL(pdfiumWasm, self.location.href).href });
  const [handle, remember] = await py.runPythonAsync(boot);
  const read = async (data: ArrayBuffer | Uint8Array<ArrayBuffer>) => remember(data, JSON.stringify(await pdfText(pdfium, data)));
  const samples = "/srv/app/data/samples";
  for (const name of py.FS.readdir(samples) as string[]) if (name.endsWith(".pdf")) await read(py.FS.readFile(`${samples}/${name}`));
  say("");
  return { handle, sync, read };
}

async function get(path: string) {
  const r = await fetch(new URL(path, site));
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r;
}

const app = start();
app.catch((e) => {
  console.error(e);
  post({ kind: "failed", text: "The app could not start. Check your connection and try again; it needs a recent browser." });
});

/** PDFium is the engine the server uses too, so the text comes out the same. */
async function pdfText(pdfium: PDFiumLibrary, data: ArrayBuffer | Uint8Array<ArrayBuffer>): Promise<{ text?: string; error?: string }> {
  try {
    const doc = await pdfium.loadDocument(new Uint8Array(data));
    try {
      const pages = [];
      for (let i = 0; i < Math.min(doc.getPageCount(), MAX_PAGES); i++) pages.push(doc.getPage(i).getText());
      return { text: pages.join("\n") };
    } finally {
      doc.destroy();
    }
  } catch (e) {
    return { error: /password/i.test(String(e)) ? "password" : "damaged" };
  }
}

let queue: Promise<unknown> = app.catch(() => {});
self.onmessage = ({ data: r }: MessageEvent<Request>) => {
  // One at a time: Python has a single thread here.
  queue = queue.then(async () => {
    const { handle, sync, read } = await app;
    for (const p of r.pdfs) await read(p);
    const [status, headers, body] = (await handle(r.method, r.path, r.type, r.body)) as [number, string, Uint8Array];
    if (r.method !== "GET") await sync(false);
    const copy = body.slice().buffer as ArrayBuffer;
    post({ kind: "response", id: r.id, status, headers: JSON.parse(headers), body: copy }, [copy]);
  }).catch((e) => {
    console.error(e);
    const body = new TextEncoder().encode(JSON.stringify({ detail: "Something went wrong. Try again." })).buffer as ArrayBuffer;
    post({ kind: "response", id: r.id, status: 500, headers: [["content-type", "application/json"]], body });
  });
};
