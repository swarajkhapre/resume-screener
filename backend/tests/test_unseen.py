"""Resumes in styles the parser was not tuned on. The expected facts were written before the first run.

The first run is recorded in the README. Anything fixed afterwards is a regression test from then on.
"""

from datetime import date

import pytest

from app import parse
from app.rules import _Resume

TODAY = date(2026, 12, 27)

CASES = {
    "apostrophe years, no bullets": (
        """Harsh Vardhan Gupta
Hyderabad | harsh@example.com | +91-9000000021
Career Summary
SQL developer having 5+ yrs of experience in retail.
Work Experience:
ABC Tech Pvt Ltd (Jan'19 – Mar'22)
SQL Developer
Worked on stored procedures in MS SQL Server and SSRS.
XYZ Solutions (Apr'22 – till date)
Senior SQL Developer
Handling Azure Data Factory pipelines.
Education:
B.E. (Computer Science), JNTU, 2018
""",
        dict(name="Harsh Vardhan Gupta", city="Hyderabad", years=8.0, level=2, notice=None, jobs=2, has=["SQL Server", "Azure", "ETL"], lacks=["Python", "Oracle Database"]),
    ),
    "dates before the title, US style": (
        """EMILY CARTER
Austin, TX 78701 | (512) 555-0142 | emily.carter@example.com | linkedin.com/in/emilycarter-example

EXPERIENCE

Northwind Software, Austin, TX
Senior Frontend Engineer, March 2021 to Present
* Lead the React and TypeScript design system
* Mentor three engineers
Frontend Engineer, June 2018 to February 2021
* Shipped the Vue.js checkout, raising conversion 8%

EDUCATION
University of Texas at Austin
Bachelor of Arts in Linguistics, May 2018

SKILLS
Languages: JavaScript, TypeScript, HTML/CSS
Frameworks: React, Vue, Next.js
""",
        dict(name="Emily Carter", city="Austin", years=8.6, level=2, notice=None, jobs=2, has=["React", "TypeScript", "JavaScript", "Vue", "HTML", "CSS"], lacks=["Java", "Angular", "C"]),
    ),
    "gap between jobs and a trap in the prose": (
        """Imran Ansari
Lucknow, UP
Phone: 9000000023
Objective
To excel in a go-getting team and express my ideas in a swift, agile way.
Employment
Accountant - Sharma Traders - 04/2015 to 03/2018
Tally ERP entries, GST returns
Senior Accountant - Awadh Foods - 04/2020 to Present
Bank reconciliation, TDS filing
Qualification
M.Com, Lucknow University, 2015
Notice period: 1 month
""",
        dict(name="Imran Ansari", city="Lucknow", years=9.75, level=3, notice=30, jobs=2, has=["Tally", "GST", "Taxation", "Accounting"], lacks=["Excel", "Go", "Swift", "Express"]),
    ),
    "education first with its own dates": (
        """Sneha Pillai
sneha.pillai@example.com
Location: Kochi, Kerala
EDUCATION
2019 - 2021  MBA in Marketing, CUSAT
2016 - 2019  BBA, Mahatma Gandhi University
PROFESSIONAL EXPERIENCE
Digital Marketing Executive
Backwater Media | July 2021 - Dec 2023
• SEO audits and Google Ads campaigns worth ₹40 lakh
Marketing Manager
Spice Route Exports | Jan 2024 - Present
• Lead a team of 3, HubSpot CRM
Currently serving notice period of 15 days
""",
        dict(name="Sneha Pillai", city="Kochi", years=5.5, level=3, notice=15, jobs=2, has=["SEO", "SEM", "HubSpot", "CRM"], lacks=["SAP", "R"]),
    ),
    "career changer, internship and freelance": (
        """Resume
Joseph Mathew
Chennai - 600001 | joseph.mathew@example.com
Willing to relocate anywhere in India
Experience
Machine Learning Intern | Lotus AI | Jun 2023 - Nov 2023
• Fine-tuned LLMs with PyTorch
Data Scientist | Lotus AI | Dec 2023 - Present
• RAG chatbot with LangChain, deployed on AWS using Docker
• Reports to the Master Data team
Academics
Bachelor of Technology - Electronics, Anna University, 2019-2023
""",
        dict(name="Joseph Mathew", city="Chennai", years=3.1, level=2, notice=None, jobs=2, has=["PyTorch", "LLMs", "RAG", "Docker", "AWS", "Machine Learning"], lacks=["SQL", "Azure"]),
    ),
    "skills matrix and numeric months": (
        """CURRICULUM VITAE
Name: Ritika Bose
Address: Salt Lake, Kolkata
Mobile: +91 90000 00025
PROFILE
QA engineer with 6 years 4 months of experience in test automation.
WORK HISTORY
2023-02 - Present: Lead QA Engineer, Teesta Systems
Selenium framework in Java, Jenkins pipelines
2020-08 - 2023-01: QA Engineer, Hooghly Soft
Manual testing, JIRA, API testing with Postman
EDUCATION
MCA, Jadavpur University (2020)
SKILLS
Java | Selenium | SQL | Jenkins | Git
""",
        dict(name="Ritika Bose", city="Kolkata", years=6.4, level=3, notice=None, jobs=2, has=["Java", "Selenium", "SQL", "Jenkins", "Git", "JIRA", "CI/CD"], lacks=["JavaScript", "Python"]),
    ),
}  # fmt: skip


def read(raw):
    text = parse.clean(raw)
    return text, parse.extract(text)


def facts(raw):
    text, f = read(raw)
    return {
        "name": f["name"], "city": f["location"] and f["location"]["city"], "level": max((d["level"] for d in f["education"]), default=None),
        "notice": f["notice"] and f["notice"]["days"], "jobs": len(f["jobs"]), "years": parse.months_covered(f["jobs"], TODAY) / 12,
    }  # fmt: skip


@pytest.mark.parametrize("field", ["name", "city", "level", "notice", "jobs", "years"])
@pytest.mark.parametrize("case", CASES)
def test_facts(case, field):
    raw, want = CASES[case]
    got = facts(raw)[field]
    assert got == (pytest.approx(want["years"], abs=0.2) if field == "years" else want[field])


@pytest.mark.parametrize("case, skill, want", [(c, s, k == "has") for c, (_, w) in CASES.items() for k in ("has", "lacks") for s in w[k]])
def test_skills(case, skill, want):
    text, f = read(CASES[case][0])
    assert (_Resume(text, f, TODAY).skill(skill) is not None) == want
