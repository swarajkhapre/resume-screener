from datetime import date

import pytest
from pydantic import TypeAdapter, ValidationError

from app import jd, parse, skills
from app.rules import Policy, Rules, screen

TODAY = date(2026, 12, 27)
CV = """Asha Verma
Pune | asha@example.com
Summary
Notice period: 30 days
Experience
Data Engineer, Alpha | Jan 2023 - Present
Built pipelines in Python and PostgreSQL
Support Intern, Beta | Jan 2022 - Dec 2022
Answered tickets
Education
B.Tech in Mechanical Engineering, 2021
Skills
Python, Tableau, Kafka
"""


def judge(*rules, text=CV, shared=(), **lines):
    text = parse.clean(text)
    policy = Policy(rules=list(rules), **lines)
    company = TypeAdapter(Rules).validate_python(list(shared))
    return screen(text, parse.extract(text), policy, company, TODAY)


def one(rule, text=CV):
    return judge(rule, text=text)["checks"][0]


@pytest.mark.parametrize(
    "rule, state",
    [
        ({"kind": "skills", "skills": ["Python", "Kafka"]}, "met"),
        ({"kind": "skills", "skills": ["Python", "Go"]}, "partial"),
        ({"kind": "skills", "skills": ["Python", "Go"], "at_least": 1}, "met"),
        ({"kind": "skills", "skills": ["Go"]}, "missed"),
        ({"kind": "skills", "skills": ["Kafka"], "at_work": True}, "missed"),
        ({"kind": "skills", "skills": ["Python"], "at_work": True}, "met"),
        ({"kind": "skill_years", "skills": ["python"], "years": 3}, "met"),
        ({"kind": "skill_years", "skills": ["Python"], "years": 5}, "partial"),
        ({"kind": "skill_years", "skills": ["Kafka"], "years": 1}, "unknown"),
        ({"kind": "skill_years", "skills": ["Go"], "years": 1}, "missed"),
        ({"kind": "experience", "years": 4}, "met"),
        ({"kind": "experience", "years": 5}, "partial"),
        ({"kind": "experience", "years": 5, "internships": True}, "met"),
        ({"kind": "education", "level": 2}, "met"),
        ({"kind": "education", "level": 2, "terms": ["Engineering"]}, "met"),
        ({"kind": "education", "level": 2, "terms": ["Commerce"]}, "partial"),
        ({"kind": "education", "level": 4}, "missed"),
        ({"kind": "location", "cities": ["pune"]}, "met"),
        ({"kind": "location", "cities": ["Bombay"]}, "missed"),
        ({"kind": "notice", "days": 30}, "met"),
        ({"kind": "notice", "days": 15}, "missed"),
        ({"kind": "title", "titles": ["data engineer"]}, "met"),
        ({"kind": "title", "titles": ["Manager"]}, "missed"),
        ({"kind": "keywords", "terms": ["pipelines"]}, "met"),
        ({"kind": "keywords", "terms": ["pipelines", "bank"], "at_least": 2}, "partial"),
    ],
)
def test_each_rule(rule, state):
    assert one(rule)["state"] == state


def test_evidence_points_at_the_right_line():
    check = one({"kind": "skills", "skills": ["SQL"]})
    assert "from PostgreSQL" in check["reason"]
    assert "PostgreSQL" in parse.clean(CV).split("\n")[check["lines"][0]]


def test_a_missed_must_have_outweighs_the_score():
    r = judge({"kind": "skills", "skills": ["Python"], "weight": 3}, {"kind": "notice", "days": 10, "must": True, "weight": 1})
    assert (r["score"], r["outcome"]) == (75, "reject")


def test_a_silent_resume_goes_to_a_person_not_the_bin():
    text = CV.replace("Notice period: 30 days", "Hello there")
    r = judge({"kind": "skills", "skills": ["Python"]}, {"kind": "notice", "days": 10, "must": True}, text=text)
    assert r["outcome"] == "review" and "doesn't say" in r["why"]


def test_claimed_years_that_dates_do_not_show_go_to_a_person():
    text = CV.replace("Notice period: 30 days", "Engineer with 9 years of experience")
    assert judge({"kind": "experience", "years": 8, "must": True}, text=text)["outcome"] == "review"


def test_score_lines():
    half = {"kind": "skills", "skills": ["Python", "Go"]}
    assert judge(half, shortlist_at=50, review_at=20)["outcome"] == "shortlist"
    assert judge(half, shortlist_at=60, review_at=50)["outcome"] == "review"
    assert judge(half, shortlist_at=60, review_at=51)["outcome"] == "reject"
    assert judge()["outcome"] == "review"  # no rules at all


def test_company_rules_come_first():
    r = judge({"kind": "skills", "skills": ["Python"]}, shared=[{"kind": "notice", "days": 5, "must": True}])
    assert [c["source"] for c in r["checks"]] == ["company", "job"] and r["outcome"] == "reject"


@pytest.mark.parametrize("term", ["female", "Unmarried", "under 30 years of age", "Hindu", "single"])
@pytest.mark.parametrize("kind, field", [("keywords", "terms"), ("skills", "skills"), ("title", "titles")])
def test_rules_on_personal_characteristics_are_refused(term, kind, field):
    with pytest.raises(ValidationError, match="personal characteristic"):
        Policy(rules=[{"kind": kind, field: [term]}])


def test_postgraduate_diploma_is_not_a_plain_diploma():
    rule = {"kind": "education", "level": 2}
    assert one(rule, CV.replace("B.Tech in Mechanical Engineering", "Post Graduate Diploma in Data Science"))["state"] == "met"
    assert one(rule, CV.replace("B.Tech in Mechanical Engineering", "Diploma in Mechanical Engineering"))["state"] == "partial"


def test_overlapping_jobs_count_once():
    text = CV.replace("Jan 2022 - Dec 2022", "Jan 2023 - Present").replace("Support Intern", "Consultant")
    assert "4 years across 2 dated jobs" in one({"kind": "experience", "years": 4}, text)["reason"]


@pytest.mark.parametrize(
    "skill, line, want",
    [
        ("C", "Languages: C, C++", True), ("C", "C++ and C# only", False), ("Java", "JavaScript", False), ("Java", "Java, Go", True),
        ("Go", "ready to go", False), ("Go", "Go, Rust", True), ("R", "Vitamin R us", False), ("R", "Python, R, SQL", True),
        ("R", "worked in R&D", False), ("R", "J. R. Smith", False), ("Excel", "I excel at sums", False), ("Excel", "MS EXCEL", True),
        (".NET", "ASP.NET Core", True), ("Node.js", "NodeJS", True), ("CI/CD", "ci/cd pipelines", True), ("React", "I react fast", False),
    ],
)  # fmt: skip
def test_tricky_skill_names(skill, line, want):
    assert skills.mentions(skill, line) == want


def test_draft_from_a_job_description():
    rules = {r.kind + ("+" if r.must else ""): r for r in jd.draft(
        "Data Analyst\nLocation: Mumbai (hybrid)\nRequirements:\n- 3-5 years of experience in analytics\n"
        "- Strong SQL and Python\n- Bachelor's degree in Statistics or Engineering\n- Notice period of 30 days or less\n"
        "Nice to have:\n- Tableau\n- dbt")}  # fmt: skip
    assert rules["skills+"].skills == ["Python", "SQL"] and rules["skills"].skills == ["Tableau", "dbt"]
    assert rules["experience+"].years == 3 and rules["education"].level == 2 and rules["education"].terms == ["Engineering", "Statistics"]
    assert rules["location"].cities == ["Mumbai"] and rules["notice"].days == 30


def test_hostile_text_does_not_hang():
    import time

    slowest = 0
    for junk in (
        "a" * 60_000,
        "1 " * 30_000,
        "- " * 30_000,
        "notice " * 8_000,
        "Jan 2020 - " * 5_000,
        "a.b-" * 15_000 + "@",
        "\n" * 60_000,
        "x\n" * 30_000,
        "Jan 2020 - May 2021\n" * 3_000,
        "SQL Python R, " * 4_000,
    ):
        start = time.perf_counter()
        judge({"kind": "skills", "skills": ["Python", "R"]}, {"kind": "experience", "years": 2}, text=junk)
        slowest = max(slowest, time.perf_counter() - start)
    assert slowest < 2
