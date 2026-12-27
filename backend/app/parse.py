"""Turn a resume file into text, and text into facts. No model calls: every fact keeps the line it came from."""

import io
import re
import textwrap
import threading
import unicodedata
import zipfile
from datetime import date

import docx
import pypdfium2 as pdfium

from .places import find_city

MAX_BYTES = 5 * 1024 * 1024
MAX_PAGES = 15
MAX_CHARS = 60_000
MAX_LINES = 1_500
MAX_LINE = 400  # bounds the work any pattern can do on one line, however odd the file
_MAX_UNZIPPED = 60 * 1024 * 1024
_pdf_lock = threading.Lock()  # PDFium is not thread-safe


class Unreadable(ValueError):
    """The message is shown to the user as is."""


# ---------- file to text ----------


def read_file(name: str, data: bytes) -> str:
    if not data:
        raise Unreadable("The file is empty.")
    if len(data) > MAX_BYTES:
        raise Unreadable("The file is larger than 5 MB.")
    if data[:1024].lstrip().startswith(b"%PDF"):
        text = _pdf(data)
    elif data.startswith(b"PK\x03\x04"):
        text = _docx(data)
    elif name.lower().endswith((".txt", ".md")) and b"\0" not in data:
        text = data.decode("utf-8", "replace")
    elif name.lower().endswith(".doc"):
        raise Unreadable("Old .doc files can't be read. Save it as PDF or DOCX.")
    else:
        raise Unreadable("Only PDF, DOCX and TXT files can be read.")
    text = clean(text)
    if len(re.findall(r"\w", text)) < 80:
        raise Unreadable("No readable text. This looks like a scan or an image; upload a text version.")
    return text


def _pdf(data: bytes) -> str:
    with _pdf_lock:
        try:
            pdf = pdfium.PdfDocument(data)
        except pdfium.PdfiumError as e:
            if "password" in str(e).lower():
                raise Unreadable("The PDF is password protected.") from e
            raise Unreadable("The PDF is damaged and can't be opened.") from e
        try:
            pages = []
            for i in range(min(len(pdf), MAX_PAGES)):
                page = pdf[i]
                textpage = page.get_textpage()
                pages.append(textpage.get_text_range())
                textpage.close()
                page.close()
            return "\n".join(pages)
        except pdfium.PdfiumError as e:
            raise Unreadable("The PDF is damaged and can't be read.") from e
        finally:
            pdf.close()


def _docx(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > _MAX_UNZIPPED:
                raise Unreadable("The document is too large once unpacked.")
        doc = docx.Document(io.BytesIO(data))
    except Unreadable:
        raise
    except Exception as e:  # python-docx raises many types for files that aren't Word documents
        raise Unreadable("This isn't a readable Word document.") from e
    out: list[str] = []
    for section in doc.sections[:1]:  # contact details often sit in the page header
        out += [p.text for p in section.header.paragraphs]
    _blocks(doc, out)
    return "\n".join(out)


def _blocks(parent, out: list[str], depth: int = 0) -> None:
    for block in parent.iter_inner_content():
        if hasattr(block, "rows"):
            seen = set()  # merged cells repeat
            for row in block.rows:
                for cell in row.cells:
                    if id(cell._tc) not in seen and depth < 4:
                        seen.add(id(cell._tc))
                        _blocks(cell, out, depth + 1)
        else:
            bullet = block._p.pPr is not None and block._p.pPr.numPr is not None
            listed = bullet or (block.style is not None and "List" in (block.style.name or ""))
            out.append(("• " if listed and block.text.strip() else "") + block.text)


def clean(text: str) -> str:
    text = text[: 2 * MAX_CHARS].encode("utf-8", "ignore").decode()  # PDFs can hold broken character halves
    text = unicodedata.normalize("NFKC", text).replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u2060\ufeff\ufffe\uffff]", "", text)
    text = re.sub(r"[●▪◦‣∙■□➢❖]|[\uf000-\uf0ff]", "•", text)
    lines = []
    for line in text.split("\n"):
        words = re.split(r"[ \t\u00a0]{2,}", line.strip())
        # "P R I Y A   R A O" set with wide letter spacing
        words = [w.replace(" ", "") if re.fullmatch(r"(?:\w ){2,}\w", w) else w for w in words]
        line = re.sub(r"[ \t\u00a0]+", " ", " ".join(words)).strip()
        lines += textwrap.wrap(line, MAX_LINE) if len(line) > MAX_LINE else [line]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return "\n".join(text[:MAX_CHARS].split("\n")[:MAX_LINES]).strip()


# ---------- sections ----------

_HEADINGS = {
    "experience": "experience|work experience|professional experience|employment|employment history|work history|"
    "career history|relevant experience|experience details|professional background|internships|internship|"
    "internship experience|work experience & internships",
    "education": "education|academic background|academics|academic details|educational qualifications|"
    "educational qualification|qualifications|qualification|academic qualifications|academic qualification|education & training|education and training",
    "skills": "skills|technical skills|key skills|core skills|core competencies|competencies|skill set|skills & tools|"
    "skills and tools|tools|technologies|tools & technologies|tech stack|areas of expertise|technical proficiency",
    "projects": "projects|personal projects|academic projects|key projects|selected projects|side projects",
    "certifications": "certifications|certificates|licenses & certifications|certifications & training|courses|training",
    "summary": "summary|professional summary|profile|about|about me|objective|career objective|career summary|"
    "profile summary|executive summary",
    "other": "languages|interests|hobbies|awards|achievements|awards & achievements|honors|publications|references|"
    "volunteering|volunteer experience|declaration|personal details|personal information|additional information|"
    "activities|extracurricular activities|contact|contact details",
}
_SECTION_OF = {h: section for section, names in _HEADINGS.items() for h in names.split("|")}


def heading(line: str) -> str | None:
    key = re.sub(r"[^a-z& ]", "", line.lower()).strip()
    return _SECTION_OF.get(" ".join(key.split())) if len(line) <= 45 else None


def split_sections(lines: list[str]) -> list[str]:
    """The section each line belongs to. Lines above the first heading are "header"."""
    current, out = "header", []
    for line in lines:
        current = heading(line) or current
        out.append(current)
    return out


# ---------- dates ----------

_MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
_MON = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_POINT = rf"(?:{_MON}\.?,?\s*(?:(?:19|20)\d\d|['’]\s?\d\d)|(?:0?[1-9]|1[0-2])\s?[/.]\s?(?:19|20)\d\d|(?:19|20)\d\d[-/](?:0[1-9]|1[0-2])(?!\d)|(?:19|20)\d\d)"
_NOW = r"(?:present|current(?:ly)?|now|till date|till now|to date|today|ongoing|date)"
_RANGE = re.compile(rf"(?<![\w/])(?P<a>{_POINT})\s*(?:-|–|—|−|~|\bto\b|\buntil\b|\btill\b)+\s*(?P<b>{_POINT}|{_NOW})(?!\w)", re.I)
_SINCE = re.compile(rf"\bsince\s+(?P<a>{_POINT})", re.I)


def _month(point: str) -> tuple[int, bool]:
    """Months since year 0, and whether the month itself was given."""
    p = point.lower().strip()
    if m := re.match(rf"({_MON})\D*(\d{{2,4}})$", p):
        year = int(m[2]) if len(m[2]) == 4 else 2000 + int(m[2]) - (100 if int(m[2]) > 60 else 0)
        return year * 12 + _MONTHS[m[1][:3]] - 1, True
    if m := re.match(r"(\d{1,2})\s?[/.]\s?(\d{4})$", p):
        return int(m[2]) * 12 + int(m[1]) - 1, True
    if m := re.match(r"(\d{4})[-/](\d{2})$", p):
        return int(m[1]) * 12 + int(m[2]) - 1, True
    return int(p) * 12, False


def date_range(line: str) -> tuple[int, int | None] | None:
    """(start, end) in months, end exclusive. An end of None means "present"."""
    m = _RANGE.search(line)
    if m is None:
        since = _SINCE.search(line)
        return (_month(since["a"])[0], None) if since else None
    start, _ = _month(m["a"])
    if re.fullmatch(_NOW, m["b"].strip(), re.I):
        return start, None
    end, has_month = _month(m["b"])
    # "Jun 2019 - May 2021" includes May. "2019 - 2021" is two years; "2019 - 2019" is taken as half a year.
    end = end + 1 if has_month else max(end, start + 6)
    return (start, end) if end > start else None


def months_covered(jobs: list[dict], today: date, internships: bool = False) -> int:
    """Months worked, with overlapping jobs counted once."""
    now = today.year * 12 + today.month
    spans = sorted((j["start"], min(now if j["end"] is None else j["end"], now)) for j in jobs if internships or not j["internship"])
    total, reach = 0, 0
    for start, end in spans:
        if end > max(start, reach):
            total += end - max(start, reach)
            reach = end
    return total


# ---------- facts ----------


def wrapped(lines: list[str]) -> list[str]:
    """Each line joined with the next, so a phrase split by a line break is still found."""
    out = []
    for i, line in enumerate(lines):
        below = lines[i + 1] if i + 1 < len(lines) else ""
        joins = line and below and not below.startswith("•") and not heading(below) and not heading(line)
        out.append(f"{line} {below}" if joins else line)
    return out


EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<![\w/])(?:\+?\d{1,3}[\s\-.]?)?(?:\(\d{2,5}\)[\s\-.]?)?\d{3,5}[\s\-.]?\d{3,5}(?:[\s\-.]?\d{2,4})?(?!\w)")
LINK = re.compile(r"(?:https?://|www\.)\S+|\b(?:linkedin|github)\.com/\S+", re.I)

LEVELS = {1: "Diploma", 2: "Bachelor's", 3: "Master's", 4: "Doctorate"}
_DEGREES = [
    (4, re.compile(r"\bPh\.? ?D\b|\bDoctor(?:ate| of)\b", re.I)),
    (3, re.compile(r"\bM\.? ?Tech\b|\bM\.? ?Sc\b|\bM\.? ?Com\b|\bMCA\b|\bMBA\b|\bPGDM\b|\bPGDBM\b|\bMaster(?:['’]?s| of| in)\b", re.I)),
    (3, re.compile(r"\bM\.(?:S|E|A)\.?(?=[\s,(]|$)|\bM[SA] (?:in|\()|\bME (?:in|\()")),
    (2, re.compile(r"\bB\.? ?Tech\b|\bB\.? ?Sc\b|\bB\.? ?Com\b|\bBCA\b|\bBBA\b|\bBMS\b|\bBachelor(?:['’]?s| of| in)?\b|\bLL\.?B\b", re.I)),
    (2, re.compile(r"\bB\.(?:S|E|A)\.?(?=[\s,(]|$)|\bB[SAE] (?:in|\()|\bBE,|\bBE (?:Computer|Mechanical|Electr|Civil|IT)")),
    # A postgraduate diploma needs a degree first, so it counts as at least that.
    (2, re.compile(r"\b(?:Post[ -]?Graduate|P\.?G\.?)\s+Diploma\b", re.I)),
    (1, re.compile(r"\bDiploma\b|\bAssociate(?:['’]?s)? (?:degree|of)\b|\bPolytechnic\b", re.I)),
]  # fmt: skip
_IN_PROGRESS = re.compile(r"\b(?:pursuing|expected|ongoing|in progress|currently enrolled|final year)\b", re.I)
_STATED = re.compile(
    r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)\b(?:\s*(?:and\s*)?(\d{1,2})\s*(?:months?|mos?)\b)?(?=[^.\n]{0,60}\bexperience\b)"
    r"|\bexperience\s*(?::|of|-)\s*(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)",
    re.I,
)
_INTERN = re.compile(r"\b(?:intern|internship|trainee|apprentice)\b", re.I)
_RELOCATE = re.compile(r"\b(?:(?:open|willing|ready|happy|able) to relocat\w+|open to relocation|relocation\s*:\s*yes)", re.I)
_NO_RELOCATE = re.compile(r"\bnot\s+(?:open|willing|able|ready)\s+to\s+relocat", re.I)
_NOTICE = [
    re.compile(r"\bnotice(?:\s+period)?\s*(?:\(\w+\))?\s*(?::|-|–|is|of)?\s*(\d{1,3})\s*(days?|weeks?|months?)", re.I),
    re.compile(r"\b(\d{1,3})\s*[- ]?(days?|weeks?|months?)['’]?\s+notice\b", re.I),
]
_IMMEDIATE = re.compile(
    r"\bimmediate(?:ly)?\s+(?:joiner|available|joining|start)|\bavailable\s+immediately|\bnotice(?:\s+period)?\s*(?::|-|is)?\s*(?:immediate|nil|none)\b",
    re.I,
)
_NOT_NAME = re.compile(
    r"\b(?:resume|cv|curriculum|vitae|phone|email|mobile|address|page|engineer|analyst|developer|manager)\b|[@\d:/|]", re.I
)


def _name(lines: list[str]) -> str | None:
    for line in [ln for ln in lines if ln][:6]:
        line = re.sub(r"^(?:full )?name\s*[:\-]\s*", "", line, flags=re.I)
        first = re.split(r"\s[|•·–-]\s|,", line)[0].strip()
        words = first.split()
        if heading(first) or _NOT_NAME.search(first) or not 1 < len(words) <= 5:
            continue
        if all(re.fullmatch(r"[^\W\d_][\w.'’-]*", w) for w in words) and sum(w[0].isupper() for w in words) >= 2:
            return " ".join(w.capitalize() if w.isupper() and len(w) > 2 else w for w in words)
    return None


def _jobs(lines: list[str], sections: list[str]) -> list[dict]:
    """One entry per dated job. "from" and "to" are line numbers, "to" exclusive."""
    has_section = "experience" in sections
    idx = [
        i for i, s in enumerate(sections)
        if (s == "experience" if has_section else s in ("header", "summary"))
    ]  # fmt: skip
    dated = [(i, r) for i in idx if (r := date_range(lines[i]))]
    starts = []
    # People lay out every job the same way, so the first one shows how many lines sit above the dates.
    above_first = [i for i in idx if dated and i < dated[0][0] and lines[i] and not heading(lines[i])]
    height = len(above_first) if len(above_first) <= 2 else 1
    for n, (i, _) in enumerate(dated):
        floor = dated[n - 1][0] + 1 if n else idx[0]
        top = i
        bare = len(_RANGE.sub("", lines[i]).strip(" |,()-–")) < 4
        for back in range(1, height + 1):
            above = lines[i - back] if i - back >= floor else ""
            if not above or heading(above) or above.startswith(("•", "-", "*", "–")) or len(above) > 80 or above.endswith("."):
                break
            if not bare and not above[:1].isupper():
                break
            top = i - back
        starts.append(top)
    out = []
    for n, (i, (start, end)) in enumerate(dated):
        stop = starts[n + 1] if n + 1 < len(dated) else idx[-1] + 1
        # When nothing sits above the dates, the title is usually just below them.
        head_end = i + 1
        if starts[n] == i and len(_RANGE.sub("", lines[i]).strip(" |,()-–")) < 4:
            head_end = min(i + 3, stop)
        head = [ln for ln in lines[starts[n] : head_end] if ln and not ln.startswith("•")]
        title = _RANGE.sub("", " | ".join(head)).strip(" |,()-–")
        out.append({
            "title": re.sub(r"\s*\|\s*(?:\|\s*)+", " | ", title)[:200],
            "start": start, "end": end, "from": starts[n], "to": stop, "line": i,
            "internship": bool(_INTERN.search(title)),
        })  # fmt: skip
    return out


def _education(lines: list[str], sections: list[str]) -> list[dict]:
    where = [i for i, s in enumerate(sections) if s == "education"]
    if not where:
        where = [i for i, s in enumerate(sections) if s in ("header", "summary", "other", "skills")]
    out = []
    for i in where:
        for level, pattern in _DEGREES:
            if pattern.search(lines[i]):
                near = " ".join(lines[i : i + 3]) if i + 3 <= len(lines) else lines[i]
                here = lines[i] if any(p.search(ln) for ln in lines[i + 1 : i + 3] for _, p in _DEGREES) else near
                out.append({"level": level, "line": i, "in_progress": bool(_IN_PROGRESS.search(here))})
                break
    return out


def _notice(lines: list[str]) -> dict | None:
    for i, line in [*enumerate(lines), *enumerate(wrapped(lines))]:
        for pattern in _NOTICE:
            if m := pattern.search(line):
                per = {"d": 1, "w": 7, "m": 30}[m[2][0].lower()]
                return {"days": int(m[1]) * per, "line": i}
        if _IMMEDIATE.search(line):
            return {"days": 0, "line": i}
    return None


def _stated(lines: list[str], sections: list[str]) -> dict | None:
    for i, line in [*enumerate(lines), *enumerate(wrapped(lines))]:
        if sections[i] in ("header", "summary") and (m := _STATED.search(line)):
            years = float(m[1] or m[3]) + (int(m[2]) / 12 if m[2] else 0)
            return {"years": round(years, 1), "line": i}
    return None


def _location(lines: list[str], sections: list[str], jobs: list[dict]) -> dict | None:
    """Where the person says they are: the header first, then the current job."""
    for i, line in enumerate(lines[:15]):
        if sections[i] in ("header", "other") and not date_range(line) and (city := find_city(EMAIL.sub("", line))):
            return {"city": city, "line": i, "from_job": False}
    for i, line in enumerate(lines):
        if re.match(r"(?:current )?(?:location|address|city)\s*[:\-]", line, re.I) and (city := find_city(line)):
            return {"city": city, "line": i, "from_job": False}
    for job in jobs:
        if job["end"] is None:
            for i in range(job["from"], min(job["line"] + 2, job["to"])):
                if city := find_city(lines[i]):
                    return {"city": city, "line": i, "from_job": True}
    return None


def extract(text: str) -> dict:
    lines = text.split("\n")
    sections = split_sections(lines)
    jobs = _jobs(lines, sections)
    both = [*enumerate(lines), *enumerate(wrapped(lines))]
    relocate = next((i for i, ln in both if _RELOCATE.search(ln) and not _NO_RELOCATE.search(ln)), None)
    phone = next((m[0].strip() for ln in lines[:25] for m in PHONE.finditer(LINK.sub("", ln))
                  if 10 <= len(re.sub(r"\D", "", m[0])) <= 14 and not _RANGE.search(ln)), None)  # fmt: skip
    email = next((m for ln in lines if (m := EMAIL.search(ln))), None)
    return {
        "name": _name(lines),
        "email": email[0].rstrip(".") if email else None,
        "phone": phone,
        "location": _location(lines, sections, jobs),
        "relocate": relocate,
        "notice": _notice(lines),
        "stated_years": _stated(lines, sections),
        "jobs": jobs,
        "education": _education(lines, sections),
        "sections": sections,
    }
