"""Facts read off each sample resume by hand, before the parser was run on them.

years: total work experience on 27 Dec 2026, internships left out. notice: days.
has / lacks: skills a careful reader would, and would not, credit.
"""

TODAY = (2026, 12, 27)

TRUTH = {
    "ananya_iyer.pdf": dict(name="Ananya Iyer", city="Mumbai", years=7.5, level=2, notice=30, relocate=False, jobs=2,
        has=["SQL", "Python", "Power BI", "Snowflake", "PostgreSQL", "A/B Testing", "Power Query"], lacks=["Tableau", "R", "Java"]),
    "rohan_deshpande.docx": dict(name="Rohan Deshpande", city="Pune", years=6.6, level=2, notice=60, relocate=True, jobs=2,
        has=["Tableau", "SQL", "SQL Server", "SSIS", "VBA", "Excel"], lacks=["Python", "Power BI"]),
    "meera_nair.pdf": dict(name="Meera Nair", city="Bengaluru", years=9.3, level=3, notice=None, relocate=True, jobs=2,
        has=["Python", "R", "SQL", "Tableau", "dbt", "BigQuery", "Machine Learning"], lacks=["Power BI", "Excel"]),
    "farhan_sheikh.pdf": dict(name="Farhan Sheikh", city="Mumbai", years=0, level=2, notice=0, relocate=False, jobs=1,
        has=["Python", "SQL", "Excel", "Power BI", "Streamlit"], lacks=["Tableau", "Snowflake"]),
    "kavita_rao.docx": dict(name="Kavita Rao", city="Hyderabad", years=9.9, level=3, notice=None, relocate=False, jobs=2,
        has=["Excel", "Power Query", "VBA", "Tally"], lacks=["SQL", "Python", "Power BI"]),
    "dev_malhotra.pdf": dict(name="Dev Malhotra", city="Gurugram", years=9.0, level=2, notice=60, relocate=False, jobs=2,
        has=["SQL", "Looker", "Google Analytics", "Google Tag Manager", "Excel", "JIRA"], lacks=["Python", "Tableau"]),
    "sara_thomas.pdf": dict(name="Sara Thomas", city="Mumbai", years=5.6, level=2, notice=None, relocate=False, jobs=2,
        has=["SQL", "BigQuery", "Looker", "SEO", "HubSpot", "SEM"], lacks=["Excel", "Python"]),
    "arjun_menon.pdf": dict(name="Arjun Menon", city="Mumbai", years=7.5, level=2, notice=45, relocate=False, jobs=2,
        has=["Python", "FastAPI", "Django", "PostgreSQL", "Redis", "Docker", "Kubernetes", "AWS", "CI/CD"], lacks=["Java", "Go"]),
    "priya_kulkarni.docx": dict(name="Priya Kulkarni", city="Pune", years=3.4, level=3, notice=None, relocate=True, jobs=1,
        has=["Python", "Flask", "Celery", "MySQL", "Docker", "Git", "CI/CD"], lacks=["FastAPI", "PostgreSQL", "AWS"]),
    "vikram_singh.pdf": dict(name="Vikram Singh", city="Delhi", years=9.0, level=2, notice=90, relocate=False, jobs=2,
        has=["Java", "Spring Boot", "Kafka", "Microservices", "Docker", "SQL"], lacks=["Python", "JavaScript"]),
    "leah_dsouza.pdf": dict(name="Leah D'Souza", city="Mumbai", years=7.0, level=1, notice=15, relocate=False, jobs=2,
        has=["Node.js", "TypeScript", "GraphQL", "React", "Python", "PHP", "Docker"], lacks=["Java", "Django"]),
    "omar_qureshi.pdf": dict(name="Omar Qureshi", city="Dubai", years=5.6, level=2, notice=None, relocate=True, jobs=3,
        has=["Go", "gRPC", "Python", "Django", "PostgreSQL", "Docker", "GCP", "Web Scraping"], lacks=["Java", "AWS"]),
    "nikhil_bhat.pdf": dict(name="Nikhil Bhat", city="Mumbai", years=8.4, level=2, notice=15, relocate=False, jobs=2,
        has=["Power BI", "DAX", "SQL", "Python", "Airflow", "Excel"], lacks=["Tableau", "R"]),
    "tanvi_joshi.docx": dict(name="Tanvi Joshi", city="Nagpur", years=5.0, level=4, notice=None, relocate=False, jobs=1,
        has=["SQL", "Python", "Tableau", "R", "SPSS", "Statistics"], lacks=["Power BI", "SAS"]),
}  # fmt: skip
