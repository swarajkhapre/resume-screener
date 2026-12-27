"""Compare what the parser reads with the hand-written facts. Run from backend/: python scripts/accuracy.py [-v]"""

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from truth import TODAY, TRUTH  # noqa: E402

from app import parse  # noqa: E402
from app.rules import _Resume  # noqa: E402


def score():
    today, tally, wrong = date(*TODAY), {}, []
    for file, t in TRUTH.items():
        text = parse.read_file(file, (ROOT / "app/data/samples" / file).read_bytes())
        f = parse.extract(text)
        cv = _Resume(text, f, today)
        years = parse.months_covered(f["jobs"], today) / 12
        got = {
            "Name": (f["name"], t["name"]),
            "City": (f["location"] and f["location"]["city"], t["city"]),
            "Years (within 0.2)": (round(years, 1), t["years"]),
            "Number of jobs": (len(f["jobs"]), t["jobs"]),
            "Highest degree": (max((d["level"] for d in f["education"]), default=None), t["level"]),
            "Notice period": (f["notice"] and f["notice"]["days"], t["notice"]),
            "Will relocate": (f["relocate"] is not None, t["relocate"]),
        }
        for k, (a, b) in got.items():
            ok = abs(a - b) <= 0.2 if k.startswith("Years") else a == b
            hit, n = tally.get(k, (0, 0))
            tally[k] = (hit + ok, n + 1)
            if not ok:
                wrong.append(f"{file}: {k} read as {a!r}, should be {b!r}")
        for k, want in (("Skills present", True), ("Skills absent", False)):
            for s in t["has" if want else "lacks"]:
                ok = (cv.skill(s) is not None) == want
                hit, n = tally.get(k, (0, 0))
                tally[k] = (hit + ok, n + 1)
                if not ok:
                    wrong.append(f"{file}: {s} should be {'found' if want else 'absent'}")
    return tally, wrong


if __name__ == "__main__":
    tally, wrong = score()
    for k, (hit, n) in tally.items():
        print(f"{k:20} {hit}/{n}")
    print(*wrong, sep="\n")
