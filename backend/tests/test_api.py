import csv
import io
from datetime import timedelta
from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.config import Settings
from app.db import Base, Candidate, Company, Event, utcnow
from app.main import create_app

SAMPLES = Path(__file__).parent.parent / "app/data/samples"
PYTHON = {"kind": "skills", "skills": ["Python"], "must": True}


def files(*names):
    return [("files", (n, (SAMPLES / n).read_bytes())) for n in names]


def new_job(c, *rules):
    r = c.post("/api/jobs", json={"title": "Analyst", "policy": {"rules": list(rules)}})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_demo_is_ready_and_private(app, client):
    assert client.get("/api/me").status_code == 401
    a, b = TestClient(app), TestClient(app)
    assert a.post("/api/demo").json()["demo_until"]
    b.post("/api/demo")
    jobs = a.get("/api/jobs").json()
    assert [sum(j["counts"].values()) for j in jobs] == [7, 5]
    assert all(jobs[0]["counts"].values())  # someone in every group
    assert {j["id"] for j in jobs}.isdisjoint(j["id"] for j in b.get("/api/jobs").json())


def test_one_company_cannot_touch_another(signed_in):
    a, b = signed_in("a@a.example"), signed_in("b@b.example")
    job = new_job(a, PYTHON)
    cand = a.post(f"/api/jobs/{job}/candidates", files=files("ananya_iyer.pdf")).json()[0]["candidate"]["id"]
    body = {"title": "x", "policy": {}}
    tries = [
        b.get(f"/api/jobs/{job}"), b.put(f"/api/jobs/{job}", json=body), b.delete(f"/api/jobs/{job}"), b.get(f"/api/jobs/{job}/candidates"),
        b.post(f"/api/jobs/{job}/preview", json={}), b.get(f"/api/jobs/{job}/history"), b.get(f"/api/jobs/{job}/export.csv"),
        b.post(f"/api/jobs/{job}/candidates", files=files("rohan_deshpande.docx")), b.get(f"/api/candidates/{cand}"),
        b.put(f"/api/candidates/{cand}/decision", json={"decision": "reject"}), b.delete(f"/api/candidates/{cand}"),
    ]  # fmt: skip
    assert [r.status_code for r in tries] == [404] * len(tries)
    assert a.get(f"/api/candidates/{cand}").status_code == 200


def test_upload_reports_each_file(signed_in):
    c = signed_in()
    job = new_job(c, PYTHON)
    r = c.post(
        f"/api/jobs/{job}/candidates", files=files("ananya_iyer.pdf", "scanned_resume.pdf", "ananya_iyer.pdf", "vikram_singh.pdf")
    ).json()
    assert [x["status"] for x in r] == ["added", "error", "duplicate", "added"]
    assert [x["candidate"]["outcome"] for x in r if x["status"] == "added"] == ["shortlist", "reject"]
    assert [x["name"] for x in c.get(f"/api/jobs/{job}/candidates").json()] == ["Ananya Iyer", "Vikram Singh"]


def test_changing_rules_rescreens_but_keeps_decisions(signed_in):
    c = signed_in()
    job = new_job(c, PYTHON)
    c.post(f"/api/jobs/{job}/candidates", files=files("ananya_iyer.pdf", "vikram_singh.pdf"))
    ananya, vikram = (x["id"] for x in c.get(f"/api/jobs/{job}/candidates").json())
    c.put(f"/api/candidates/{ananya}/decision", json={"decision": "review", "note": "Call first"})
    java = {"rules": [{"kind": "skills", "skills": ["Java"], "must": True}]}

    seen = c.post(f"/api/jobs/{job}/preview", json=java).json()
    assert [(m["id"], m["from"], m["to"]) for m in seen["moves"]] == [(vikram, "reject", "shortlist")]
    assert c.get(f"/api/candidates/{vikram}").json()["outcome"] == "reject"  # a preview saves nothing

    saved = c.put(f"/api/jobs/{job}", json={"title": "Analyst", "policy": java}).json()
    assert saved["outcomes_changed"] == 2 and saved["version"] == 2 and saved["counts"] == {"shortlist": 1, "review": 1, "reject": 0}
    a = c.get(f"/api/candidates/{ananya}").json()
    assert (a["outcome"], a["decision"], a["final"], a["note"]) == ("reject", "review", "review", "Call first")
    what = [e["what"] for e in c.get(f"/api/jobs/{job}/history").json()]
    assert what == ["Changed the rules (version 2)", f"Decided on candidate {ananya}", "Screened 2 resumes", "Created the job"]


def test_company_rules_reach_every_job(signed_in):
    c = signed_in()
    job = new_job(c, PYTHON)
    c.post(f"/api/jobs/{job}/candidates", files=files("ananya_iyer.pdf"))
    body = {"name": "Acme", "hide_names": False, "rules": [{"kind": "notice", "days": 7, "must": True}]}
    assert c.put("/api/company", json=body).json()["outcomes_changed"] == 1
    assert c.get("/api/jobs").json()[0]["counts"]["reject"] == 1


def test_hidden_names_stay_hidden_everywhere(signed_in):
    c = signed_in()
    job = new_job(c, PYTHON)
    c.put("/api/company", json={"name": "Acme", "hide_names": True, "rules": []})
    up = c.post(f"/api/jobs/{job}/candidates", files=files("arjun_menon.pdf"))
    cand = up.json()[0]["candidate"]["id"]
    places = [up, c.get(f"/api/jobs/{job}/candidates"), c.get(f"/api/candidates/{cand}"), c.get(f"/api/jobs/{job}/export.csv"),
              c.post(f"/api/jobs/{job}/preview", json={"rules": [{"kind": "skills", "skills": ["Rust"]}]}), c.get(f"/api/jobs/{job}/history")]  # fmt: skip
    up_body = up.json()[0]
    up_body.pop("file")  # the uploader's own file name is echoed back to them
    for text in [str(up_body), *[p.text for p in places[1:]]]:
        assert not any(s in text.lower() for s in ("arjun", "menon", "example.com", "90000"))
    before = c.get(f"/api/candidates/{cand}").json()
    c.put(f"/api/candidates/{cand}/decision", json={"decision": "shortlist"})
    after = c.get(f"/api/candidates/{cand}").json()
    assert after["name"] == "Arjun Menon" and after["email"] == "arjun.menon@example.com"
    assert len(before["text"].split("\n")) == len(after["text"].split("\n"))  # evidence lines still match


def test_api_key_can_screen_but_not_manage(signed_in, app):
    c = signed_in()
    job = new_job(c, PYTHON)
    key = c.post("/api/company/key").json()["key"]
    other = TestClient(app, headers={"X-API-Key": key})
    assert other.post(f"/api/jobs/{job}/candidates", files=files("ananya_iyer.pdf")).json()[0]["status"] == "added"
    assert len(other.get(f"/api/jobs/{job}/candidates").json()) == 1
    assert other.delete(f"/api/jobs/{job}").status_code == 401 and other.post("/api/company/key").status_code == 401
    c.delete("/api/company/key")
    assert other.get("/api/jobs").status_code == 401


def test_accounts(signed_in, client):
    c = signed_in("HR@Acme.example")
    assert client.post("/api/signup", json={"email": "hr@acme.example", "password": "another pass", "company": "B"}).status_code == 409
    assert client.post("/api/signup", json={"email": "x@y.example", "password": "short", "company": "B"}).status_code == 422
    assert client.post("/api/login", json={"email": "hr@acme.example", "password": "wrong"}).status_code == 401
    assert client.post("/api/login", json={"email": "nobody@acme.example", "password": "wrong"}).status_code == 401
    r = client.post("/api/login", json={"email": "hr@acme.example", "password": "correct horse"})
    assert r.status_code == 200 and "HttpOnly" in r.headers["set-cookie"] and "samesite=lax" in r.headers["set-cookie"].lower()
    c.post("/api/logout")
    assert c.get("/api/me").status_code == 401 and client.get("/api/me").status_code == 200


def test_csv_cannot_carry_formulas(signed_in):
    c = signed_in()
    job = new_job(c, PYTHON)
    cand = c.post(f"/api/jobs/{job}/candidates", files=files("ananya_iyer.pdf")).json()[0]["candidate"]["id"]
    c.put(f"/api/candidates/{cand}/decision", json={"decision": "review", "note": "=HYPERLINK(1)"})
    rows = list(csv.reader(io.StringIO(c.get(f"/api/jobs/{job}/export.csv").text.lstrip("\ufeff"))))
    row = dict(zip(rows[0], rows[1], strict=True))
    assert row["Note"] == "'=HYPERLINK(1)" and row["Phone"].startswith("'+91") and row["Python"] == "met"


def test_bad_requests_are_refused_clearly(signed_in):
    c = signed_in()
    r = c.post("/api/jobs", json={"title": "x", "policy": {"rules": [{"kind": "keywords", "terms": ["female"]}]}})
    assert r.status_code == 422 and "personal characteristic" in r.json()["detail"]
    assert c.post("/api/jobs", json={"title": "x", "policy": {"shortlist_at": 40, "review_at": 60}}).status_code == 422
    assert c.post("/api/jobs", json={"title": "x"}, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert c.post("/api/jobs", content=b"x" * 600_000, headers={"Content-Type": "application/json"}).status_code == 413
    assert c.get("/api/nothing").status_code == 404 and c.get("/api/samples/..%2Fdemo.py").status_code == 404


def test_expired_demos_disappear(app, client):
    client.post("/api/demo")
    with app.state.sessions() as db:
        db.scalar(select(Company)).expires_at = utcnow() - timedelta(minutes=1)
        db.commit()
    assert client.get("/api/me").status_code == 401
    TestClient(app).post("/api/demo")
    with app.state.sessions() as db:
        assert db.scalar(select(func.count(Company.id))) == 1
        assert db.scalar(select(func.count(Candidate.id))) == 12 and db.scalar(select(func.count(Event.id))) == 5


def test_rate_limit_and_closed_signup(tmp_path):
    app = create_app(Settings(database_url=f"sqlite:///{(tmp_path / 'r.db').as_posix()}", allow_signup=False, web_dir=tmp_path / "none"))
    with TestClient(app) as c:
        assert c.post("/api/signup", json={"email": "a@b.example", "password": "long enough", "company": "A"}).status_code == 403
        codes = [c.post("/api/login", json={"email": "a@b.example", "password": "x"}).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]


def test_migrations_match_the_models(app, client):
    with app.state.engine.connect() as conn:
        assert compare_metadata(MigrationContext.configure(conn), Base.metadata) == []
