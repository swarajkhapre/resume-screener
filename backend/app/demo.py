"""The demo company. Every visitor gets their own copy, so nobody sees what someone else uploads."""

import hashlib
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from . import parse
from .db import Candidate, Company, Event, Job, utcnow
from .rules import (
    EducationRule,
    ExperienceRule,
    KeywordsRule,
    LocationRule,
    NoticeRule,
    Policy,
    SkillsRule,
    SkillYearsRule,
    label,
    screen,
)

SAMPLES = Path(__file__).parent / "data" / "samples"
# Not in the demo at first; the page offers them for upload. The last one is a scan with no text.
EXTRA = ["nikhil_bhat.pdf", "tanvi_joshi.docx", "scanned_resume.pdf"]

COMPANY_RULES = [NoticeRule(id="notice", days=60, weight=1)]

JOBS = [
    (
        "Senior Data Analyst",
        "Own reporting for 40 stores. Mumbai office, three days a week.",
        Policy(
            shortlist_at=80,
            review_at=50,
            rules=[
                SkillsRule(id="core", skills=["SQL", "Python", "Excel", "Power BI", "Tableau"], at_least=2, must=True, weight=3),
                ExperienceRule(id="years", years=3, must=True, weight=2),
                SkillYearsRule(id="sqlyears", skills=["SQL"], years=2, weight=2),
                LocationRule(id="place", cities=["Mumbai"], weight=2),
                EducationRule(id="degree", level=2, terms=["Statistics", "Mathematics", "Computer Science", "Engineering", "Commerce"], weight=1),
                SkillsRule(id="extra", skills=["Snowflake", "BigQuery", "dbt", "A/B Testing"], at_least=1, weight=1),
            ],
        ),
        ["ananya_iyer.pdf", "rohan_deshpande.docx", "meera_nair.pdf", "farhan_sheikh.pdf", "kavita_rao.docx", "dev_malhotra.pdf", "sara_thomas.pdf"],
    ),
    (
        "Backend Engineer (Python)",
        "Build the services behind online ordering. Mumbai, or remote within India.",
        Policy(
            shortlist_at=70,
            review_at=45,
            rules=[
                SkillsRule(id="python", skills=["Python"], at_work=True, must=True, weight=3),
                SkillsRule(id="frame", skills=["FastAPI", "Django", "Flask"], at_least=1, must=True, weight=3),
                ExperienceRule(id="years", years=3, weight=2),
                SkillsRule(id="db", skills=["PostgreSQL", "MySQL"], at_least=1, weight=2),
                SkillsRule(id="ops", skills=["Docker", "Kubernetes", "AWS", "CI/CD"], at_least=2, weight=2),
                LocationRule(id="place", cities=["Mumbai", "Pune", "Bengaluru"], weight=1),
                KeywordsRule(id="domain", terms=["payment", "logistics", "e-commerce"], weight=1),
            ],
        ),
        ["arjun_menon.pdf", "priya_kulkarni.docx", "vikram_singh.pdf", "leah_dsouza.pdf", "omar_qureshi.pdf"],
    ),
]  # fmt: skip


@lru_cache(maxsize=32)
def _sample(name: str) -> tuple[str, str, dict]:
    text = parse.read_file(name, (SAMPLES / name).read_bytes())
    return text, hashlib.sha256(text.encode()).hexdigest(), parse.extract(text)


def create(db: Session, hours: int) -> Company:
    company = Company(
        name="Meridian Retail (demo)",
        rules=[r.model_dump() for r in COMPANY_RULES],
        hide_names=False,
        expires_at=utcnow() + timedelta(hours=hours),
    )
    db.add(company)
    db.flush()
    db.add(Event(company_id=company.id, who="Demo", what="Set the company rules", data={"rules": [label(r) for r in COMPANY_RULES]}))
    for title, description, policy, files in JOBS:
        job = Job(company_id=company.id, title=title, description=description, policy=policy.model_dump())
        db.add(job)
        db.flush()
        db.add(
            Event(
                company_id=company.id, job_id=job.id, who="Demo", what="Created the job", data={"rules": [label(r) for r in policy.rules]}
            )
        )
        for name in files:
            text, digest, facts = _sample(name)
            result = screen(text, facts, policy, COMPANY_RULES, date.today())
            db.add(
                Candidate(job_id=job.id, file_name=name, text_hash=digest, text=text, facts=facts, result=result, outcome=result["outcome"])
            )
        db.add(Event(company_id=company.id, job_id=job.id, who="Demo", what=f"Screened {len(files)} resumes"))
    db.flush()
    return company


def remove_expired(db: Session) -> int:
    return db.execute(delete(Company).where(Company.expires_at < utcnow())).rowcount
