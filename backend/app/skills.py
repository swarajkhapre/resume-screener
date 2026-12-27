"""Skill names, their aliases, and what each one implies.

One line per skill:  Name | alias, alias | implied skill, implied skill
An alias starting with "=" is matched with exact capitals ("Go" is a language, "go" is not).
"""

import re
from dataclasses import dataclass
from functools import lru_cache

_TABLE = """
Python | python3 |
SQL | =SQL, structured query language |
R | =R programming, =R language, =RStudio, =R Studio, tidyverse, ggplot2, dplyr |
Java | =Java, =J2EE, =Java EE |
JavaScript | =JS, =ES6, java script |
TypeScript | =TS, type script | JavaScript
C++ | cpp |
C# | c sharp, csharp |
C | =C programming, =C language, =Embedded C |
Go | =Go, golang |
Rust | =Rust |
PHP | |
Ruby | =Ruby |
Scala | =Scala |
Kotlin | |
Swift | =Swift, =SwiftUI |
Bash | shell scripting, shell script, unix shell, bash scripting |
VBA | excel macros, visual basic for applications | Excel
DAX | =DAX | Power BI
HTML | html5 |
CSS | css3, sass, scss, tailwind, tailwind css |
React | react.js, reactjs, =React | JavaScript
Angular | angular.js, angularjs | JavaScript
Vue | vue.js, vuejs | JavaScript
Next.js | nextjs | React, JavaScript
Node.js | nodejs, node js | JavaScript
Express | express.js, expressjs, =Express | Node.js, JavaScript
Django | django rest framework, drf | Python
Flask | =Flask | Python
FastAPI | fast api | Python
Spring Boot | springboot, spring framework, spring mvc | Java
.NET | dotnet, asp.net, .net core | C#
Laravel | | PHP
Ruby on Rails | =Rails | Ruby
GraphQL | |
REST APIs | rest api, restful, restful api, restful apis, rest services, =REST |
gRPC | |
Microservices | microservice, micro services, micro-services |
PostgreSQL | postgres, postgre sql, psql | SQL
MySQL | my sql | SQL
SQL Server | ms sql, mssql, microsoft sql server, t-sql, tsql | SQL
Oracle Database | oracle db, pl/sql, plsql, =Oracle SQL | SQL
SQLite | | SQL
MongoDB | mongo |
Redis | |
Cassandra | |
Elasticsearch | elastic search, opensearch |
DynamoDB | |
Snowflake | =Snowflake | SQL
BigQuery | big query | SQL
Redshift | amazon redshift | SQL
Databricks | |
Hive | =Hive, hiveql | SQL
Excel | =Excel, ms excel, microsoft excel, advanced excel, excel |
Pivot Tables | pivot table, pivots |
Power Query | |
Google Sheets | |
Power BI | powerbi, power-bi |
Tableau | tableau desktop, tableau server, tableau prep |
Looker | looker studio, google data studio, lookml |
Qlik | qlikview, qlik sense |
SAS | =SAS |
SPSS | |
Alteryx | |
Pandas | =Pandas, =pandas | Python
NumPy | | Python
Matplotlib | | Python
Seaborn | | Python
Plotly | | Python
Streamlit | | Python
Scikit-learn | sklearn, scikit learn | Python, Machine Learning
TensorFlow | tensor flow | Deep Learning, Machine Learning
PyTorch | | Deep Learning, Machine Learning, Python
Keras | | Deep Learning, Machine Learning
XGBoost | lightgbm | Machine Learning
Machine Learning | =ML, machine-learning |
Deep Learning | neural networks, neural network | Machine Learning
NLP | natural language processing | Machine Learning
Computer Vision | opencv | Machine Learning
LLMs | llm, large language model, large language models, gpt-4, generative ai, genai, gen ai |
RAG | =RAG, retrieval augmented generation, retrieval-augmented generation | LLMs
LangChain | lang chain | LLMs
Statistics | statistical analysis, statistical modelling, statistical modeling, hypothesis testing |
A/B Testing | ab testing, a/b tests, a/b test, split testing, experimentation | Statistics
Regression | linear regression, logistic regression | Statistics
Forecasting | time series, time-series | Statistics
Data Visualization | data visualisation, dashboards, dashboarding, dashboard |
Data Analysis | data analytics, data analyst |
Data Modeling | data modelling, star schema, dimensional modeling, dimensional modelling |
Data Warehousing | data warehouse, data warehouses, =DWH |
Data Cleaning | data cleansing, data wrangling |
ETL | =ETL, =ELT, data pipeline, data pipelines |
Airflow | apache airflow | ETL
dbt | =dbt, data build tool | SQL, ETL
Spark | apache spark, pyspark, =Spark |
Hadoop | =HDFS, mapreduce |
Kafka | apache kafka |
RabbitMQ | rabbit mq |
Celery | =Celery | Python
SSIS | =SSRS | SQL Server, SQL, ETL
Informatica | | ETL
Azure Data Factory | =ADF | Azure, ETL
Microsoft Fabric | ms fabric | Azure
Google Analytics | =GA4, google analytics 4 |
Adobe Analytics | adobe analysis workspace, analysis workspace |
Customer Journey Analytics | =CJA |
Google Tag Manager | =GTM |
Web Scraping | beautifulsoup, beautiful soup, scrapy |
Selenium | | Test Automation
Playwright | =Playwright | Test Automation
Cypress | =Cypress | Test Automation, JavaScript
Test Automation | automation testing, automated testing, automated tests |
Unit Testing | unit tests, pytest, junit, jest, =TDD |
Manual Testing | =QA, quality assurance, test cases |
AWS | amazon web services, =EC2, =S3, aws lambda |
Azure | microsoft azure |
GCP | google cloud, google cloud platform |
Docker | dockerized, dockerised, containerization, containerisation |
Kubernetes | =K8s, k8s, =EKS, =GKE, =AKS, helm |
Terraform | | Infrastructure as Code
Ansible | =Ansible | Infrastructure as Code
Infrastructure as Code | =IaC, cloudformation |
CI/CD | cicd, ci cd, continuous integration, continuous delivery, continuous deployment |
Jenkins | =Jenkins | CI/CD
GitHub Actions | | CI/CD, Git
GitLab CI | gitlab ci/cd | CI/CD, Git
Git | =Git, github, gitlab, bitbucket, version control |
Linux | ubuntu, unix, red hat, =RHEL |
Prometheus | | Monitoring
Grafana | | Monitoring
Datadog | | Monitoring
Monitoring | observability |
System Design | distributed systems, system architecture |
Data Structures | algorithms, =DSA |
Agile | =Agile, agile methodology, scrum, kanban |
JIRA | =Jira, atlassian jira |
Confluence | =Confluence |
Project Management | =PMP, prince2 |
Product Management | product roadmap, product owner |
Stakeholder Management | stakeholder communication, stakeholder engagement |
Requirements Gathering | requirement gathering, business requirements, =BRD |
Business Analysis | business analyst |
Business Intelligence | =BI |
Power Automate | microsoft flow |
Power Apps | powerapps |
SharePoint | |
UiPath | | RPA
RPA | robotic process automation, automation anywhere, blue prism |
Salesforce | =SFDC, salesforce crm | CRM
HubSpot | | CRM
CRM | =CRM, customer relationship management |
SAP | =SAP, sap hana |
Tally | =Tally, tally erp, tally prime | Accounting
QuickBooks | | Accounting
Accounting | bookkeeping, accounts payable, accounts receivable, general ledger |
GST | =GST, goods and services tax | Taxation
Taxation | tax filing, =TDS |
Financial Modeling | financial modelling, =DCF |
Financial Analysis | variance analysis, financial reporting, =FP&A |
Auditing | internal audit, statutory audit |
Risk Management | risk assessment |
SEO | =SEO, search engine optimization, search engine optimisation |
SEM | =SEM, =PPC, google ads, google adwords, paid search |
Social Media Marketing | social media, =SMM |
Content Marketing | content writing, copywriting, content strategy |
Email Marketing | mailchimp |
Digital Marketing | performance marketing |
Market Research | |
Sales | =Sales, b2b sales, business development, lead generation |
Negotiation | |
Customer Service | customer support, customer success |
Recruitment | talent acquisition, recruiting, sourcing candidates |
Payroll | payroll processing |
Employee Relations | employee engagement |
Figma | =Figma | UI/UX Design
UI/UX Design | ui/ux, ux design, ui design, user experience design, =UX |
User Research | usability testing |
Photoshop | adobe photoshop |
Illustrator | adobe illustrator |
AutoCAD | auto cad |
SolidWorks | solid works |
Supply Chain | supply chain management, logistics |
Procurement | vendor management, strategic sourcing |
Six Sigma | lean six sigma, green belt, black belt |
Leadership | team lead, led a team, team leadership, people management |
Communication | communication skills, presentation skills |
Problem Solving | problem-solving |
"""


@dataclass(frozen=True)
class Skill:
    name: str
    aliases: tuple[str, ...]
    implies: tuple[str, ...]


def _load() -> dict[str, Skill]:
    out = {}
    for row in _TABLE.strip().splitlines():
        name, aliases, implies = (part.strip() for part in row.split("|"))
        out[name] = Skill(
            name,
            tuple(a.strip() for a in aliases.split(",") if a.strip()),
            tuple(i.strip() for i in implies.split(",") if i.strip()),
        )
    return out


SKILLS = _load()
NAMES = sorted(SKILLS, key=str.lower)

# Everyday words that are also skill names: the bare name only counts with its capital letter.
_CASED = {
    "R", "C", "Go", "Java", "Rust", "Ruby", "Scala", "Swift", "SQL", "DAX", "React", "Vue", "Express",
    "Flask", "Snowflake", "Hive", "Excel", "SAS", "Looker", "Spark", "Celery", "ETL", "RAG", "Git",
    "Agile", "CRM", "SAP", "Tally", "GST", "SEO", "SEM", "Sales", "Figma", "AWS", "GCP", "Playwright",
    "Cypress", "Ansible", "Confluence", "Leadership", "Communication", "Negotiation", "Regression",
}  # fmt: skip
_CASED_ALIASES = {"excel"}

# A one-letter name needs to sit in a list ("Python, R, SQL"), or it matches initials and grades.
_LISTED = r"(?:(?<=[,;|/•(:] )|(?<=[,;|/•(:])|^){0}(?=\s*(?:[,;|/)•]|$))"

_by_key: dict[str, str] = {}
for _s in SKILLS.values():
    for _k in (_s.name, *_s.aliases):
        _by_key.setdefault(_k.lstrip("=").lower(), _s.name)


def canonical(term: str) -> str:
    """The table's name for a skill, or the term itself when the table doesn't know it."""
    term = " ".join(term.split())
    return _by_key.get(term.lower(), term)


def _phrase(term: str) -> str:
    # Spaces and hyphens are interchangeable; + # . stay literal. A trailing . + or # must not
    # continue the word, so "C" does not match in "C++" and "Java" does not match in "JavaScript".
    body = r"[\s\-]+".join(re.escape(w) for w in re.split(r"[\s\-]+", term) if w)
    return rf"(?<![\w.#+]){body}(?![\w#+]|\.\w)"


@lru_cache(maxsize=4096)
def patterns(name: str) -> tuple[re.Pattern[str], ...]:
    skill = SKILLS.get(name)
    if skill is None:
        return (re.compile(_phrase(name), re.I),)
    if name in ("R", "C"):
        # ... or in a phrase that can only mean the language: "analysis in R and SPSS".
        out = [re.compile(_LISTED.format(name), re.M), re.compile(rf"\b(?:in|using|with) {name}\b(?![.&+#'’-]\w|\+| (?:and|&) D\b)")]
    else:
        out = [re.compile(_phrase(name), 0 if name in _CASED else re.I)]
    for alias in skill.aliases:
        if alias in _CASED_ALIASES:
            continue
        exact = alias.startswith("=")
        out.append(re.compile(_phrase(alias.lstrip("=")), 0 if exact else re.I))
    # Capitals-only headings such as "EXCEL" are fine too.
    if name in _CASED and len(name) > 1 and not name.isupper():
        out.append(re.compile(_phrase(name.upper())))
    return tuple(out)


@lru_cache(maxsize=1024)
def implied_by(name: str) -> tuple[str, ...]:
    """Skills that prove this one: PostgreSQL proves SQL."""
    return tuple(s.name for s in SKILLS.values() if name in s.implies)


def mentions(name: str, line: str) -> bool:
    return any(p.search(line) for p in patterns(name))


def find_all(text: str) -> list[str]:
    """Every known skill named directly in the text."""
    return [n for n in SKILLS if any(p.search(text) for p in patterns(n))]
