"""Build the fictional sample resumes in app/data/samples. Run from backend/: python scripts/make_samples.py

Everyone here is invented. Phone numbers and addresses are placeholders.
Source format:  "## " heading, "- " bullet, "left >> right" puts the right part at the margin.
"""

import io
from pathlib import Path

import docx
from docx.shared import Pt
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

OUT = Path(__file__).parent.parent / "app" / "data" / "samples"

CV = {}

# ---- Data analyst applicants ----
CV["ananya_iyer.pdf"] = (
    "classic",
    """
Ananya Iyer
Senior Data Analyst
Mumbai, India | +91 90000 00001 | ananya.iyer@example.com
## Professional Summary
Analyst who turns messy retail data into decisions. Notice period: 30 days.
## Work Experience
Senior Data Analyst, Lakeshore Retail >> Apr 2022 - Present
- Own the weekly sales model in Snowflake SQL, used by 40 store managers.
- Built 12 Power BI dashboards and cut manual reporting from two days to one hour.
- Run A/B tests on pricing with Python and pandas.
Data Analyst, Bluefin Insights >> Jul 2019 - Mar 2022
- Automated client reports in Python; wrote PostgreSQL queries over 200M rows.
- Trained six analysts in Excel and Power Query.
## Education
B.Sc. in Statistics, University of Mumbai >> 2016 - 2019
## Skills
SQL, Python, Power BI, Snowflake, Excel, A/B Testing, Statistics
""",
)
CV["rohan_deshpande.docx"] = (
    "docx",
    """
ROHAN DESHPANDE
Pune, Maharashtra
rohan.deshpande@example.com | 90000 00002
## CAREER OBJECTIVE
Data analyst with 4 years of experience in insurance reporting. Open to relocation.
## PROFESSIONAL EXPERIENCE
Data Analyst
Harbour Insurance, Pune
08/2021 – Present
- Maintain claims dashboards in Tableau for the operations team.
- Write T-SQL procedures on SQL Server and schedule SSIS packages.
Reporting Executive
Harbour Insurance, Pune
06/2020 – 07/2021
- Prepared daily MIS reports in Microsoft Excel with VBA macros.
## EDUCATIONAL QUALIFICATIONS
Bachelor of Commerce, Savitribai Phule Pune University, 2020
## TECHNICAL SKILLS
Tableau, MS SQL, Advanced Excel, VBA, SSIS
Notice Period - 60 days
""",
)
CV["meera_nair.pdf"] = (
    "twocol",
    """
Meera Nair
Analytics Consultant
## Contact
Bengaluru
meera.nair@example.com
+91-90000-00003
## Skills
Python
R
SQL
Tableau
Machine Learning
dbt
## Education
M.Sc. Statistics
Indian Statistical Institute
2015 – 2017
||
## Profile
I help product teams measure what matters. Willing to relocate to Mumbai.
## Experience
Analytics Consultant | Freelance
Jan 2023 – Present
- Designed experiment programmes for three fintech clients.
- Modelled customer data with dbt and BigQuery.
Lead Data Analyst | Copperleaf Pay
Sep 2017 – Dec 2022
- Led a team of four analysts.
- Built churn forecasts in Python and scikit-learn.
- Replaced spreadsheet reporting with Tableau.
""",
)
CV["farhan_sheikh.pdf"] = (
    "classic",
    """
Farhan Sheikh
Navi Mumbai | farhan.sheikh@example.com | (+91) 90000 00004
## Summary
Recent graduate looking for a first analyst role. Immediate joiner.
## Internships
Data Analyst Intern, Kite & Co >> Jan 2026 - Jun 2026
- Cleaned survey data in Excel and pandas.
- Drafted a Power BI report for the marketing lead.
## Projects
Movie ratings explorer: Streamlit app over a SQLite database.
## Education
B.Tech in Information Technology, Mumbai University >> 2022 - 2026
## Skills
Python, SQL, Excel, Power BI, Streamlit
""",
)
CV["kavita_rao.docx"] = (
    "docxtable",
    """
Kavita Rao
Hyderabad, Telangana | kavita.rao@example.com | 90000 00005
## Profile
MIS specialist, 9+ years experience in finance teams.
## Employment History
Assistant Manager, MIS | Dunmore Finance | Mar 2020 – Present
- Monthly variance analysis and board packs in Excel.
- Pivot tables, Power Query and VBA for 30 branches.
MIS Executive | Dunmore Finance | Feb 2017 – Feb 2020
- Consolidated branch returns in Excel.
## Education
MBA (Finance), Osmania University, 2016
B.Com, Osmania University, 2014
## Key Skills
Excel, Power Query, VBA, Variance Analysis, Tally ERP
""",
)
CV["dev_malhotra.pdf"] = (
    "stacked",
    """
DEV MALHOTRA
Gurgaon, Haryana
dev.malhotra@example.com   +91 90000 00006
## EXPERIENCE
2021 - Present
Product Analyst, Orbit Mobility
- SQL and Looker for funnel reporting.
- Set up GA4 and Google Tag Manager tracking plans.
2018 - 2021
Business Analyst, Orbit Mobility
- Gathered business requirements and wrote test cases.
- Ran SQL extracts for city launch teams.
## EDUCATION
2014 - 2018
B.E. Computer Science, Thapar Institute
## TOOLS
SQL, Looker, GA4, Excel, JIRA
2 months notice
""",
)
CV["sara_thomas.pdf"] = (
    "classic",
    """
Sara Thomas
Data & Insights | Mumbai | sara.thomas@example.com
## About Me
Marketing analyst who likes clear charts. I excel at working with people.
## Work Experience
Marketing Analyst, Fern & Finch >> May 2023 - Present
- Report on paid search and social media campaigns in Looker Studio.
- Join ad data in BigQuery with SQL.
Marketing Coordinator, Fern & Finch >> Jun 2021 - Apr 2023
- Planned email campaigns in Mailchimp and HubSpot.
## Education
Bachelor of Business Administration, Christ University >> 2018 - 2021
## Skills
Google Ads, Looker Studio, SQL, SEO, HubSpot
""",
)

# ---- Backend engineer applicants ----
CV["arjun_menon.pdf"] = (
    "twocol",
    """
Arjun Menon
Backend Engineer
## Contact
Mumbai, India
arjun.menon@example.com
github.com/arjun-menon-example
## Skills
Python, FastAPI
PostgreSQL, Redis
Docker, Kubernetes
AWS, Terraform
GitHub Actions
## Education
B.Tech Computer Engineering
VJTI Mumbai
2015 - 2019
||
## Summary
Backend engineer focused on payment systems. Notice period: 45 days.
## Experience
Senior Backend Engineer, Tallow Pay
Oct 2021 - Present
- Design FastAPI services handling 3,000 requests a second.
- Moved a Django monolith to microservices on Kubernetes.
- Cut p95 latency by 60% with Redis caching.
Software Engineer, Quarry Labs
Jul 2019 - Sep 2021
- Built REST APIs in Django with PostgreSQL.
- Wrote pytest suites and Jenkins pipelines.
""",
)
CV["priya_kulkarni.docx"] = (
    "docx",
    """
P R I Y A   K U L K A R N I
Pune | priya.kulkarni@example.com | +91 90000 00009
## Summary
Python developer with 3 years of experience. Ready to relocate.
## Work History
Software Developer, Nimbus Health, Pune
Aug 2023 – Present
- Develop Flask services and Celery workers in Python.
- Dockerised the deployment and added GitHub Actions checks.
## Education
Master of Computer Applications (MCA), Pune University
2021 – 2023
Bachelor of Science in Computer Science, Fergusson College
2018 – 2021
## Skills
Python, Flask, Celery, MySQL, Docker, Git
""",
)
CV["vikram_singh.pdf"] = (
    "classic",
    """
Vikram Singh
New Delhi | vikram.singh@example.com | 90000-00010
## Profile Summary
Java developer, 8 years of experience in banking software.
## Professional Experience
Technical Lead, Granite Bank Systems >> Feb 2021 - Present
- Lead five engineers building Spring Boot microservices.
- Own Kafka event flows and Oracle SQL tuning.
Software Engineer, Granite Bank Systems >> Jan 2018 - Jan 2021
- Built Java services and JUnit tests; released through Jenkins.
## Education
Bachelor of Engineering in Electronics, Delhi Technological University >> 2013 - 2017
## Skills
Java, Spring Boot, Kafka, Oracle SQL, Docker, Jenkins
Notice: 90 days
""",
)
CV["leah_dsouza.pdf"] = (
    "stacked",
    """
Leah D'Souza
Thane, Maharashtra
leah.dsouza@example.com   +91 90000 00011
## SUMMARY
Full stack developer. I can join within 15 days notice.
## EMPLOYMENT
Mar 2022 to till date
Full Stack Developer at Paperboat Media
- Node.js and TypeScript APIs with GraphQL.
- React front ends; some Python scripts for data loads.
Jan 2020 to Feb 2022
Junior Developer at Paperboat Media
- PHP and MySQL maintenance.
## EDUCATION
Diploma in Computer Engineering, Government Polytechnic Thane, 2019
## SKILLS
JavaScript, TypeScript, Node.js, React, GraphQL, MySQL, Docker
""",
)
CV["omar_qureshi.pdf"] = (
    "classic",
    """
Omar Qureshi
Backend Developer | Dubai | omar.qureshi@example.com | willing to relocate to India
## Experience
Backend Developer, Dune Logistics >> Sep 2024 - Present
- Go and gRPC services for parcel tracking, on Google Cloud.
Backend Developer, Dune Logistics >> Jan 2022 - Aug 2024
- Django REST framework APIs, PostgreSQL, Docker.
Python Developer (part time), Souk Online >> Jun 2021 - Dec 2022
- Scraped price data with Scrapy.
## Education
BSc in Computer Science, University of Sharjah >> 2017 - 2021
## Skills
Go, Python, Django, PostgreSQL, Docker, GCP, gRPC
""",
)

# ---- Left out of the demo so visitors can upload them ----
CV["nikhil_bhat.pdf"] = (
    "classic",
    """
Nikhil Bhat
Mumbai | nikhil.bhat@example.com | +91 90000 00013
## Summary
BI analyst for supply chain teams. Notice period 15 days.
## Work Experience
BI Analyst, Coral Foods >> Nov 2020 - Present
- Power BI and DAX models over a SQL Server warehouse.
- Python jobs in Airflow to load supplier data.
Junior Analyst, Coral Foods >> Aug 2018 - Oct 2020
- Excel stock reports and SQL checks.
## Education
B.Tech in Mechanical Engineering, NIT Surathkal >> 2014 - 2018
## Certifications
Microsoft Certified: Power BI Data Analyst Associate
## Skills
Power BI, DAX, SQL Server, Python, Airflow, Excel
""",
)
CV["tanvi_joshi.docx"] = (
    "docx",
    """
Tanvi Joshi
Location: Nagpur
tanvi.joshi@example.com
## Skills
SQL, Python, Tableau, Statistics, Excel
## Experience
Research Associate, Orchid Institute
2022 – Present
- Statistical analysis of field surveys in R and SPSS.
- Publish results as Tableau dashboards.
## Education
PhD in Economics, Nagpur University (pursuing)
M.A. (Economics), Nagpur University, 2021
""",
)
SCAN = "scanned_resume.pdf"  # an image with no text, to show how unreadable files are reported


def body(text):
    return [ln for ln in text.strip().split("\n")]


class Page:
    def __init__(self):
        self.buf = io.BytesIO()
        self.c = canvas.Canvas(self.buf, pagesize=A4, invariant=1)
        self.c.setAuthor("Sample")

    def line(self, x, y, text, font="Helvetica", size=10):
        self.c.setFont(font, size)
        self.c.drawString(x, y, text)

    def column(self, lines, x, y, width, big_first=False, upper=False):
        for n, ln in enumerate(lines):
            if ln.startswith("## "):
                y -= 10
                self.line(x, y, ln[3:].upper() if upper else ln[3:], "Helvetica-Bold", 11.5)
                self.c.setLineWidth(0.5)
                self.c.line(x, y - 3, x + width, y - 3)
                y -= 18
                continue
            left, _, right = ln.partition(" >> ")
            size, font = (20, "Helvetica-Bold") if big_first and n == 0 else (10, "Helvetica")
            bullet = left.startswith("- ")
            left = "\u2022 " + left[2:] if bullet else left
            for part in simpleSplit(left, font, size, width - (110 if right else 0)):
                self.line(x, y, part, font, size)
                if right:
                    self.c.drawRightString(x + width, y, right)
                    right = ""
                y -= size * 1.45
        return y

    def done(self):
        self.c.save()
        return self.buf.getvalue()


def pdf(layout, lines):
    p = Page()
    if layout == "twocol":
        cut = lines.index("||")
        side = lines[2:cut]
        p.line(50, 780, lines[0], "Helvetica-Bold", 20)
        p.line(50, 760, lines[1])
        p.column(side, 50, 735, 150)
        p.column(lines[cut + 1 :], 225, 735, 320)
    else:
        p.column(lines, 50, 785, 495, big_first=True, upper=layout == "stacked")
    return p.done()


def word(layout, lines):
    d = docx.Document()
    d.styles["Normal"].font.size = Pt(10.5)
    d.core_properties.author = "Sample"
    parent = d
    if layout == "docxtable":  # whole resume inside a one-cell table, as many templates do
        parent = d.add_table(rows=1, cols=1).rows[0].cells[0]
    for n, ln in enumerate(lines):
        if n == 0:
            parent.add_paragraph().add_run(ln).bold = True
        elif ln.startswith("## "):
            parent.add_paragraph(ln[3:], style="Heading 2")
        elif ln.startswith("- "):
            parent.add_paragraph(ln[2:], style="List Bullet")
        else:
            parent.add_paragraph(ln)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (layout, text) in CV.items():
        make = word if name.endswith(".docx") else pdf
        (OUT / name).write_bytes(make(layout, body(text)))
    p = Page()
    p.c.setFillGray(0.85)
    p.c.rect(60, 120, 475, 640, fill=1, stroke=0)
    (OUT / SCAN).write_bytes(p.done())
    print(f"{len(CV) + 1} files in {OUT}")


if __name__ == "__main__":
    main()
