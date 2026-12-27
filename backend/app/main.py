import csv
import hashlib
import io
import logging
import re
import time
from contextlib import asynccontextmanager
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from . import demo, jd, parse, places, skills
from .config import MAX_CANDIDATES, MAX_CANDIDATES_DEMO, MAX_FILES, MAX_JOBS, Settings
from .db import Candidate, Company, Event, Job, Login, User, make_engine, migrate, utcnow
from .rules import Policy, Rules, label, screen
from .security import RateLimiter, check_password, hash_password, new_token, token_hash

log = logging.getLogger("screener")
COOKIE = "session"
MAX_BODY = 26 * 1024 * 1024
MAX_JSON = 512 * 1024

Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Outcome = Literal["shortlist", "review", "reject"]


# ---------- request bodies ----------


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(_Body):
    email: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
    password: str = Field(min_length=1, max_length=200)


class SignUp(Credentials):
    company: Line
    password: str = Field(min_length=10, max_length=200)


class CompanyIn(_Body):
    name: Line
    rules: Rules
    hide_names: bool


class JobIn(_Body):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    description: str = Field("", max_length=20_000)
    policy: Policy = Policy()


class DraftIn(_Body):
    description: str = Field(min_length=1, max_length=20_000)


class DecisionIn(_Body):
    decision: Outcome | None
    note: str = Field("", max_length=500)

    @field_validator("note")
    @classmethod
    def _strip(cls, v):
        return v.strip()


# ---------- who is asking ----------


class Caller:
    def __init__(self, company: Company, who: str):
        self.company, self.who = company, who


def get_db(request: Request):
    with request.app.state.sessions() as db:
        yield db


Db = Annotated[Session, Depends(get_db)]


def _alive(company: Company | None) -> bool:
    return company is not None and (company.expires_at is None or company.expires_at > utcnow())


def person(request: Request, db: Db) -> Caller:
    """Someone signed in through the browser."""
    token = request.cookies.get(COOKIE)
    login = db.get(Login, token_hash(token)) if token else None
    if login is None or login.expires_at < utcnow() or not _alive(login.company):
        raise HTTPException(401, "Please sign in.")
    return Caller(login.company, login.who)


def person_or_key(request: Request, db: Db) -> Caller:
    """A signed-in person, or another system using the company's API key."""
    key = request.headers.get("x-api-key")
    if not key:
        return person(request, db)
    limit(request, "key", 300, 60)
    company = db.scalar(select(Company).where(Company.api_key_hash == token_hash(key)))
    if not _alive(company):
        raise HTTPException(401, "The API key is not valid.")
    return Caller(company, "API key")


Person = Annotated[Caller, Depends(person)]
AnyCaller = Annotated[Caller, Depends(person_or_key)]


def limit(request: Request, bucket: str, count: int, seconds: float, everyone: int | None = None) -> None:
    if not request.app.state.settings.rate_limits:
        return
    limiter: RateLimiter = request.app.state.limiter
    ip = request.client.host if request.client else "?"
    # "everyone" caps the whole site too, because an address can be faked or changed.
    if not limiter.allow(bucket, ip, count, seconds) or (everyone and not limiter.allow(bucket, "*", everyone, seconds)):
        raise HTTPException(429, "Too many tries. Wait a minute and try again.")


def own_job(db: Session, caller: Caller, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if job is None or job.company_id != caller.company.id:
        raise HTTPException(404, "That job doesn't exist.")
    return job


def own_candidate(db: Session, caller: Caller, candidate_id: int) -> tuple[Candidate, Job]:
    c = db.get(Candidate, candidate_id)
    if c is None:
        raise HTTPException(404, "That candidate doesn't exist.")
    job = db.get(Job, c.job_id)
    if job is None or job.company_id != caller.company.id:
        raise HTTPException(404, "That candidate doesn't exist.")
    return c, job


def company_rules(company: Company) -> list:
    return Policy(rules=company.rules).rules


def record(db: Session, caller: Caller, what: str, job: Job | None = None, **data) -> None:
    db.add(Event(company_id=caller.company.id, job_id=job.id if job else None, who=caller.who, what=what[:300], data=data))


# ---------- what the browser gets ----------


def rules_out(rules: list) -> list[dict]:
    return [{**r.model_dump(), "label": label(r)} for r in rules]


def _hidden(c: Candidate, company: Company) -> bool:
    """With names hidden, a person's shortlist decision is what reveals them."""
    return company.hide_names and c.decision != "shortlist"


def _redact(body: str, facts: dict) -> str:
    for value in (facts["name"], facts["email"]):
        if value:
            body = re.sub(re.escape(value), "█████", body, flags=re.I)
    for part in re.findall(r"[\w'’]{3,}", facts["name"] or ""):
        body = re.sub(rf"\b{re.escape(part)}\b", "█████", body, flags=re.I)
    body = parse.LINK.sub("█████", parse.EMAIL.sub("█████", body))
    # Same number of lines, so the evidence still points at the right ones.
    return "\n".join(parse.PHONE.sub(lambda m: "█████" if len(re.sub(r"\D", "", m[0])) >= 10 else m[0], ln) for ln in body.split("\n"))


def candidate_out(c: Candidate, company: Company) -> dict:
    hidden = _hidden(c, company)
    return {
        "id": c.id,
        "name": f"Candidate {c.id}" if hidden else (c.facts["name"] or c.file_name),
        "hidden": hidden,
        "score": c.result["score"],
        "outcome": c.outcome,
        "decision": c.decision,
        "final": c.decision or c.outcome,
        "why": c.result["why"],
        "checks": [{k: x[k] for k in ("id", "source", "label", "state", "must", "reason")} for x in c.result["checks"]],
        "added": c.created_at.isoformat(),
    }


def job_out(job: Job, counts: dict | None = None) -> dict:
    policy = Policy.model_validate(job.policy)
    out = {
        "id": job.id, "title": job.title, "description": job.description, "version": job.version, "created": job.created_at.isoformat(),
        "policy": {"rules": rules_out(policy.rules), "shortlist_at": policy.shortlist_at, "review_at": policy.review_at},
    }  # fmt: skip
    if counts is not None:
        out["counts"] = {k: counts.get(k, 0) for k in ("shortlist", "review", "reject")}
    return out


def company_out(company: Company, who: str) -> dict:
    return {
        "name": company.name, "who": who, "hide_names": company.hide_names, "has_key": company.api_key_hash is not None,
        "rules": rules_out(company_rules(company)), "demo_until": company.expires_at.isoformat() if company.expires_at else None,
    }  # fmt: skip


def _counts(db: Session, company: Company) -> dict[int, dict[str, int]]:
    final = func.coalesce(Candidate.decision, Candidate.outcome)
    rows = db.execute(
        select(Candidate.job_id, final, func.count()).join(Job).where(Job.company_id == company.id).group_by(Candidate.job_id, final)
    )
    out: dict[int, dict[str, int]] = {}
    for job_id, outcome, n in rows:
        out.setdefault(job_id, {})[outcome] = n
    return out


def _candidates(db: Session, job: Job) -> list[Candidate]:
    return list(db.scalars(select(Candidate).where(Candidate.job_id == job.id).order_by(Candidate.id)))


def _rescreen(db: Session, job: Job, shared: list) -> int:
    """Judge everyone in the job again. Returns how many suggested outcomes changed."""
    policy, today, changed = Policy.model_validate(job.policy), date.today(), 0
    for c in _candidates(db, job):
        c.result = screen(c.text, c.facts, policy, shared, today)
        changed += c.result["outcome"] != c.outcome
        c.outcome = c.result["outcome"]
    return changed


# ---------- accounts ----------

api = APIRouter(prefix="/api")


def _sign_in(request: Request, response: Response, db: Session, company: Company, who: str) -> dict:
    settings: Settings = request.app.state.settings
    db.execute(delete(Login).where(Login.expires_at < utcnow()))
    expires = utcnow() + timedelta(days=settings.session_days)
    if company.expires_at:
        expires = min(expires, company.expires_at)
    token, digest = new_token()
    db.add(Login(token_hash=digest, company_id=company.id, who=who, expires_at=expires))
    db.commit()
    response.set_cookie(
        COOKIE, token, max_age=int((expires - utcnow()).total_seconds()),
        httponly=True, samesite="lax", secure=settings.secure_cookies, path="/",
    )  # fmt: skip
    return company_out(company, who)


@api.post("/demo", tags=["account"], summary="Start a private demo workspace")
def start_demo(request: Request, response: Response, db: Db):
    limit(request, "demo", 10, 3600, everyone=200)
    demo.remove_expired(db)
    company = demo.create(db, request.app.state.settings.demo_hours)
    return _sign_in(request, response, db, company, "Demo visitor")


@api.post("/signup", tags=["account"], status_code=201)
def sign_up(body: SignUp, request: Request, response: Response, db: Db):
    if not request.app.state.settings.allow_signup:
        raise HTTPException(403, "New accounts are turned off here. The demo is open to everyone.")
    limit(request, "signup", 5, 3600, everyone=100)
    company = Company(name=body.company, rules=[])
    db.add(company)
    db.flush()
    db.add(User(company_id=company.id, email=body.email, password_hash=hash_password(body.password)))
    try:
        db.flush()
    except IntegrityError as e:
        db.rollback()
        raise HTTPException(409, "That email already has an account. Sign in instead.") from e
    return _sign_in(request, response, db, company, body.email)


@api.post("/login", tags=["account"])
def log_in(body: Credentials, request: Request, response: Response, db: Db):
    limit(request, "login", 10, 300, everyone=300)
    user = db.scalar(select(User).where(User.email == body.email))
    if not check_password(body.password, user.password_hash if user else None):
        raise HTTPException(401, "The email or password is wrong.")
    return _sign_in(request, response, db, user.company, user.email)


@api.post("/logout", tags=["account"], status_code=204)
def log_out(request: Request, response: Response, db: Db):
    if token := request.cookies.get(COOKIE):
        db.execute(delete(Login).where(Login.token_hash == token_hash(token)))
        db.commit()
    response.delete_cookie(COOKIE, path="/")


@api.get("/me", tags=["account"])
def me(caller: Person):
    return company_out(caller.company, caller.who)


# ---------- company ----------


@api.put("/company", tags=["company"], summary="Save company settings and re-screen every job")
def save_company(body: CompanyIn, caller: Person, db: Db):
    company = caller.company
    before = [label(r) for r in company_rules(company)]
    changed = 0
    rules_changed = [r.model_dump() for r in body.rules] != company.rules
    if body.hide_names != company.hide_names:
        record(db, caller, "Turned name hiding " + ("on" if body.hide_names else "off"))
    company.name, company.hide_names = body.name, body.hide_names
    if rules_changed:
        company.rules = [r.model_dump() for r in body.rules]
        for job in company.jobs:
            changed += _rescreen(db, job, body.rules)
        record(db, caller, "Changed the company rules", before=before, after=[label(r) for r in body.rules], outcomes_changed=changed)
    db.commit()
    return {**company_out(company, caller.who), "outcomes_changed": changed}


@api.post("/company/key", tags=["company"], summary="Create or replace the API key; it is shown once")
def new_key(caller: Person, db: Db):
    key, caller.company.api_key_hash = new_token("rs_")
    record(db, caller, "Created an API key")
    db.commit()
    return {"key": key}


@api.delete("/company/key", tags=["company"], status_code=204)
def remove_key(caller: Person, db: Db):
    caller.company.api_key_hash = None
    record(db, caller, "Removed the API key")
    db.commit()


# ---------- jobs ----------


@api.get("/jobs", tags=["jobs"])
def list_jobs(caller: AnyCaller, db: Db):
    counts = _counts(db, caller.company)
    jobs = db.scalars(select(Job).where(Job.company_id == caller.company.id).order_by(Job.id))
    return [job_out(j, counts.get(j.id, {})) for j in jobs]


@api.post("/jobs", tags=["jobs"], status_code=201)
def add_job(body: JobIn, caller: Person, db: Db):
    if db.scalar(select(func.count(Job.id)).where(Job.company_id == caller.company.id)) >= MAX_JOBS:
        raise HTTPException(409, f"A company can have up to {MAX_JOBS} jobs.")
    job = Job(company_id=caller.company.id, title=body.title, description=body.description, policy=body.policy.model_dump())
    db.add(job)
    db.flush()
    record(db, caller, "Created the job", job, rules=[label(r) for r in body.policy.rules])
    db.commit()
    return job_out(job, {})


@api.post("/jobs/draft", tags=["jobs"], summary="Suggest rules from a job description")
def draft_rules(body: DraftIn, caller: Person):
    return {"rules": rules_out(jd.draft(body.description))}


@api.get("/jobs/{job_id}", tags=["jobs"])
def get_job(job_id: int, caller: AnyCaller, db: Db):
    job = own_job(db, caller, job_id)
    return job_out(job, _counts(db, caller.company).get(job.id, {}))


@api.put("/jobs/{job_id}", tags=["jobs"], summary="Save a job; changed rules re-screen everyone in it")
def save_job(job_id: int, body: JobIn, caller: Person, db: Db):
    job = own_job(db, caller, job_id)
    old = Policy.model_validate(job.policy)
    job.title, job.description = body.title, body.description
    changed = 0
    if body.policy.model_dump() != old.model_dump():
        job.policy = body.policy.model_dump()
        job.version += 1
        changed = _rescreen(db, job, company_rules(caller.company))
        record(
            db, caller, f"Changed the rules (version {job.version})", job,
            before=[label(r) for r in old.rules], after=[label(r) for r in body.policy.rules],
            shortlist_at=body.policy.shortlist_at, review_at=body.policy.review_at, outcomes_changed=changed,
        )  # fmt: skip
    db.commit()
    return {**job_out(job, _counts(db, caller.company).get(job.id, {})), "outcomes_changed": changed}


@api.delete("/jobs/{job_id}", tags=["jobs"], status_code=204)
def remove_job(job_id: int, caller: Person, db: Db):
    job = own_job(db, caller, job_id)
    record(db, caller, f'Deleted the job "{job.title}" and its candidates')
    db.delete(job)
    db.commit()


@api.post("/jobs/{job_id}/preview", tags=["jobs"], summary="Try rules on current candidates without saving")
def preview(job_id: int, body: Policy, caller: Person, db: Db):
    job = own_job(db, caller, job_id)
    shared, today, moves = company_rules(caller.company), date.today(), []
    counts = {"shortlist": 0, "review": 0, "reject": 0}
    for c in _candidates(db, job):
        new = screen(c.text, c.facts, body, shared, today)
        counts[c.decision or new["outcome"]] += 1
        if new["outcome"] != c.outcome and c.decision is None:
            name = candidate_out(c, caller.company)["name"]
            moves.append({"id": c.id, "name": name, "from": c.outcome, "to": new["outcome"], "why": new["why"]})
    return {"counts": counts, "moves": moves, "labels": [label(r) for r in body.rules]}


@api.get("/jobs/{job_id}/history", tags=["jobs"], summary="Who changed what, newest first")
def history(job_id: int, caller: Person, db: Db):
    job = own_job(db, caller, job_id)
    rows = db.scalars(
        select(Event)
        .where(Event.company_id == caller.company.id, (Event.job_id == job.id) | Event.job_id.is_(None))
        .order_by(Event.id.desc()).limit(200)
    )  # fmt: skip
    return [{"id": e.id, "at": e.at.isoformat(), "who": e.who, "what": e.what, "data": e.data} for e in rows]


# ---------- candidates ----------


@api.get("/jobs/{job_id}/candidates", tags=["candidates"])
def list_candidates(job_id: int, caller: AnyCaller, db: Db):
    job = own_job(db, caller, job_id)
    out = [candidate_out(c, caller.company) for c in _candidates(db, job)]
    order = {"shortlist": 0, "review": 1, "reject": 2}
    return sorted(out, key=lambda c: (order[c["final"]], -c["score"], c["id"]))


@api.post("/jobs/{job_id}/candidates", tags=["candidates"], summary="Upload resumes and screen them")
def upload(job_id: int, request: Request, caller: AnyCaller, db: Db, files: Annotated[list[UploadFile], File()]):
    limit(request, "upload", 200, 600)
    job = own_job(db, caller, job_id)
    if len(files) > MAX_FILES:
        raise HTTPException(422, f"Send up to {MAX_FILES} files at a time.")
    policy, shared, today = Policy.model_validate(job.policy), company_rules(caller.company), date.today()
    room = MAX_CANDIDATES_DEMO if caller.company.expires_at else MAX_CANDIDATES
    room -= db.scalar(select(func.count(Candidate.id)).where(Candidate.job_id == job.id))
    out, added = [], 0
    for f in files:
        name = (f.filename or "resume").replace("\\", "/").rsplit("/", 1)[-1][-200:]
        name = re.sub(r"[\x00-\x1f]", "", name) or "resume"
        if added >= room:
            out.append({"file": name, "status": "error", "message": "This job is full. Delete some candidates first."})
            continue
        try:
            body = parse.read_file(name, f.file.read(parse.MAX_BYTES + 1))
        except parse.Unreadable as e:
            out.append({"file": name, "status": "error", "message": str(e)})
            continue
        facts = parse.extract(body)
        result = screen(body, facts, policy, shared, today)
        c = Candidate(
            job_id=job.id, file_name=name, text_hash=hashlib.sha256(body.encode()).hexdigest(),
            text=body, facts=facts, result=result, outcome=result["outcome"],
        )  # fmt: skip
        try:
            with db.begin_nested():
                db.add(c)
        except IntegrityError:
            out.append({"file": name, "status": "duplicate", "message": "This resume is already in the job."})
            continue
        added += 1
        out.append({"file": name, "status": "added", "candidate": candidate_out(c, caller.company)})
    if added:
        record(db, caller, f"Screened {added} resume{'' if added == 1 else 's'}", job)
    db.commit()
    return out


@api.get("/candidates/{candidate_id}", tags=["candidates"])
def get_candidate(candidate_id: int, caller: AnyCaller, db: Db):
    c, job = own_candidate(db, caller, candidate_id)
    hidden = _hidden(c, caller.company)
    f = c.facts
    jobs = [
        {
            "title": _redact(j["title"], f) if hidden else j["title"],
            "start": j["start"],
            "end": j["end"],
            "internship": j["internship"],
            "line": j["line"],
        }
        for j in f["jobs"]
    ]
    return {
        **candidate_out(c, caller.company),
        "job": {"id": job.id, "title": job.title},
        "checks": c.result["checks"],
        "note": c.note,
        "file": None if hidden else c.file_name,
        "email": None if hidden else f["email"],
        "phone": None if hidden else f["phone"],
        "city": f["location"]["city"] if f["location"] else None,
        "years": round(parse.months_covered(f["jobs"], date.today()) / 12, 1) if f["jobs"] else None,
        "degree": parse.LEVELS[max(d["level"] for d in f["education"])] if f["education"] else None,
        "notice": f["notice"]["days"] if f["notice"] else None,
        "jobs": jobs,
        "text": _redact(c.text, f) if hidden else c.text,
    }


@api.put("/candidates/{candidate_id}/decision", tags=["candidates"], summary="Record a person's decision")
def decide(candidate_id: int, body: DecisionIn, caller: Person, db: Db):
    c, job = own_candidate(db, caller, candidate_id)
    if (body.decision, body.note) != (c.decision, c.note):
        before = c.decision
        c.decision, c.note = body.decision, body.note
        # Named by number: the history must not undo name hiding.
        what = f"Cleared the decision on candidate {c.id}" if body.decision is None else f"Decided on candidate {c.id}"
        record(db, caller, what, job, suggested=c.outcome, before=before, after=body.decision, note=body.note)
        db.commit()
    return get_candidate(candidate_id, caller, db)


@api.delete("/candidates/{candidate_id}", tags=["candidates"], status_code=204)
def remove_candidate(candidate_id: int, caller: Person, db: Db):
    c, job = own_candidate(db, caller, candidate_id)
    record(db, caller, f"Deleted candidate {c.id}", job)
    db.delete(c)
    db.commit()


def _cell(value) -> str:
    """Excel runs cells that start with these characters as formulas."""
    s = "" if value is None else str(value)
    return "'" + s if s[:1] in "=+-@\t\r" and s else s


@api.get("/jobs/{job_id}/export.csv", tags=["candidates"])
def export(job_id: int, caller: AnyCaller, db: Db):
    job = own_job(db, caller, job_id)
    rows = _candidates(db, job)
    heads = [(x["source"], x["id"], x["label"]) for x in rows[0].result["checks"]] if rows else []
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Candidate", "Email", "Phone", "Score", "Suggested", "Decision", "Note", "Why", *[_cell(h[2]) for h in heads]])
    for c in rows:
        hidden, out = _hidden(c, caller.company), candidate_out(c, caller.company)
        states = {(x["source"], x["id"]): x["state"] for x in c.result["checks"]}
        contact = ["", ""] if hidden else [c.facts["email"], c.facts["phone"]]
        cells = [out["name"], *contact, out["score"], c.outcome, c.decision, c.note, out["why"], *[states.get(h[:2], "") for h in heads]]
        w.writerow([_cell(v) for v in cells])
    slug = re.sub(r"[^a-z0-9]+", "-", job.title.lower()).strip("-") or "job"
    return Response(
        "\ufeff" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{slug}.csv"'},
    )


# ---------- reference ----------


@api.get("/options", tags=["reference"], summary="Known skills and cities, for suggestions")
def options(request: Request):
    return {"signup": request.app.state.settings.allow_signup, "skills": skills.NAMES, "cities": places.CITIES, "samples": demo.EXTRA}


@api.get("/samples/{name}", tags=["reference"], summary="A fictional resume to try uploading")
def sample(name: str):
    if name not in demo.EXTRA:
        raise HTTPException(404, "No such sample.")
    return FileResponse(demo.SAMPLES / name, filename=name)


@api.get("/health", tags=["reference"])
def health(db: Db):
    db.execute(text("select 1"))
    return {"status": "ok"}


# ---------- the app ----------

_CSP = "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
_CSP_DOCS = (
    "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src 'self' data: https://fastapi.tiangolo.com; frame-ancestors 'none'"
)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        migrate(app.state.engine)
        with app.state.sessions() as db:
            demo.remove_expired(db)
            db.commit()
        yield
        app.state.engine.dispose()

    app = FastAPI(
        title="Resume Screener", version="1.0.0", lifespan=lifespan, docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json",
        description="Screens resumes against each company's own rules and shows the evidence. "
        "Other systems can sign in with an `X-API-Key` header.",
    )  # fmt: skip
    app.state.settings = settings
    app.state.engine = make_engine(settings.database_url)
    app.state.sessions = sessionmaker(app.state.engine, expire_on_commit=False)
    app.state.limiter = RateLimiter()

    @app.middleware("http")
    async def guard(request: Request, call_next):
        started = time.perf_counter()
        blocked = None
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            size = request.headers.get("content-length", "")
            is_upload = request.headers.get("content-type", "").startswith("multipart/form-data")
            if "transfer-encoding" in request.headers or (size and not size.isdigit()):
                blocked = (411, "Send the request with a Content-Length.")
            elif int(size or 0) > (MAX_BODY if is_upload else MAX_JSON):
                blocked = (413, "The upload is too large. Send fewer files at a time.")
            # The cookie is SameSite=Lax as well; this also stops forms on sibling subdomains.
            elif request.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
                blocked = (403, "Requests from other sites are not accepted.")
        response = JSONResponse({"detail": blocked[1]}, blocked[0]) if blocked else await call_next(request)
        path = request.url.path
        h = response.headers
        h["Content-Security-Policy"] = _CSP_DOCS if path == "/api/docs" else _CSP
        h["X-Content-Type-Options"] = "nosniff"
        h["Referrer-Policy"] = "same-origin"
        if settings.secure_cookies:
            h["Strict-Transport-Security"] = "max-age=31536000"
        if path.startswith("/api/"):
            h["Cache-Control"] = "no-store"
            if path != "/api/health":
                log.info("%s %s %s %.0fms", request.method, path, response.status_code, 1000 * (time.perf_counter() - started))
        elif path.startswith("/assets/"):
            h["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            h["Cache-Control"] = "no-cache"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, e: RequestValidationError):
        first = e.errors()[0]
        where = [str(p) for p in first["loc"] if p not in ("body", "query", "path")]
        message = first["msg"].removeprefix("Value error, ")
        # Our own messages stand alone; Pydantic's need the field name.
        detail = message if first["type"] == "value_error" else f"{' '.join(where) or 'Request'}: {message}"
        return JSONResponse({"detail": detail, "where": where}, 422)

    @app.exception_handler(Exception)
    async def crashed(request: Request, e: Exception):
        log.exception("%s %s failed", request.method, request.url.path, exc_info=e)
        return JSONResponse({"detail": "Something went wrong on our side. Try again."}, 500)

    app.include_router(api)

    @app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "DELETE"], include_in_schema=False)
    def no_route(rest: str):
        raise HTTPException(404, "There is nothing at this address.")

    if settings.web_dir.is_dir():
        app.mount("/", StaticFiles(directory=settings.web_dir, html=True))
    return app


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
