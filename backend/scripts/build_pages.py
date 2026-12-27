"""Add Python and the backend to the GitHub Pages build: python backend/scripts/build_pages.py  (after npm run build:pages)

Everything the page needs is served from the site itself. Pyodide's packages are checked against the hashes in its
lock file, and the other wheels against the versions in requirements.lock.
"""

import hashlib
import json
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "web" / "dist-pages"
PYODIDE = ROOT / "web" / "node_modules" / "pyodide"
PACKAGES = ["fastapi", "sqlalchemy", "lxml", "sqlite3"]  # built for the browser by Pyodide
WHEELS = ["alembic", "mako", "python-docx", "python-multipart"]  # plain Python, from PyPI


def main():
    lock = json.loads((PYODIDE / "pyodide-lock.json").read_text("utf-8"))
    version = json.loads((PYODIDE / "package.json").read_text("utf-8"))["version"]
    core, python = OUT / "pyodide", OUT / "python"
    for d in (core, python):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True, exist_ok=True)
    for name in ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"):
        shutil.copy(PYODIDE / name, core / name)

    wanted = [p for p in PACKAGES if p in lock["packages"]]
    need, todo = {}, [*wanted, "markupsafe"]
    while todo:
        p = lock["packages"][todo.pop().replace("_", "-").lower()]
        if p["name"] not in need:
            need[p["name"]] = p
            todo += p["depends"]

    def fetch(p):
        with urllib.request.urlopen(f"https://cdn.jsdelivr.net/pyodide/v{version}/full/{p['file_name']}", timeout=60) as r:
            data = r.read()
        if hashlib.sha256(data).hexdigest() != p["sha256"]:
            raise SystemExit(f"{p['file_name']} does not match its hash")
        (core / p["file_name"]).write_bytes(data)

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(fetch, need.values()))

    pins = dict(re.findall(r"^([\w.-]+)==(\S+)", (ROOT / "backend/requirements.lock").read_text("utf-8").lower(), re.M))
    specs = [f"{w}=={pins[w]}" for w in WHEELS]
    subprocess.run([sys.executable, "-m", "pip", "download", "-q", "--no-deps", "--only-binary=:all:", "-d", python, *specs], check=True)
    wheels = sorted(p.name for p in python.glob("*.whl"))

    with zipfile.ZipFile(python / "app.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted((ROOT / "backend/app").rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                z.write(f, f.relative_to(ROOT / "backend"))
    (python / "parts.json").write_text(json.dumps({"packages": [*wanted, "markupsafe"], "wheels": wheels}), "utf-8")
    (OUT / ".nojekyll").touch()
    print(f"{sum(f.stat().st_size for f in OUT.rglob('*') if f.is_file()) / 1e6:.1f} MB in {OUT}")


if __name__ == "__main__":
    main()
