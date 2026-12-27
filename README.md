# Resume Screener

[![CI](https://github.com/swarajkhapre/resume-screener/actions/workflows/ci.yml/badge.svg)](https://github.com/swarajkhapre/resume-screener/actions/workflows/ci.yml)

Screens resumes against each company's own rules, and shows the line behind every answer. FastAPI, React, Postgres or SQLite, Docker.

**[Open the live demo](https://swarajkhapre.github.io/resume-screener/)** (no sign-up; the first start downloads about 15 MB)

![A job's candidates, with one column per rule](docs/candidates.jpg)

- **Your rules.** Eight rule types: skills, years with a skill, total experience, education, location, notice period, job titles, and words. Any rule can be a must-have. Company-wide rules apply to every job.
- **Evidence.** Each result says why, and highlights the lines it came from.
- **Try before you save.** Change a rule and see who would move, and where to, before anything is saved.
- **Draft from a job description.** Paste one in and edit the rules it suggests.
- **A person decides.** When a resume doesn't say, it goes to review, not to the reject pile. A person's decision is never overwritten by a rule change, and every change is in the history.
- **Fairer screening.** Names can stay hidden until someone is shortlisted. Rules on age, gender, religion, marital status and similar traits are refused.
- **API.** Other systems can send resumes in with an API key. Reference at `/api/docs`.

![One candidate: the result for each rule, and the resume lines behind it](docs/evidence.jpg)

![Editing rules, with a live preview of who moves](docs/rules.jpg)

## Run it

```sh
docker compose up -d --build
```

Open http://localhost:8010 and choose **Open the demo**. Settings, including Postgres, are in [.env.example](.env.example).

Without Docker (Python 3.12+, Node.js 22+):

```sh
cd web && npm ci && npm run build && cd ../backend
python -m venv .venv && .venv/Scripts/activate      # Linux and macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn --factory app.main:create_app --port 8010
```

## Put it online

**GitHub Pages (the live demo).** Pages can't run a server, so [the build](backend/scripts/build_pages.py) puts the backend in the page: the same FastAPI app, rules and SQLite database run inside the visitor's browser through [Pyodide](https://pyodide.org). Resumes never leave their computer, and there is no server to sleep or pay for. Only threads, sockets and the PDF engine are swapped, in [boot.py](web/src/boot.py). Every push to `main` [publishes it](.github/workflows/pages.yml).

**A real server**, for company accounts, shared data and the API: run the Docker image anywhere. [render.yaml](render.yaml) sets up Render's free plan:

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/swarajkhapre/resume-screener)

That plan sleeps after 15 minutes without visitors and wipes its disk on every restart, so sign-up is off there. To turn it on, set `DATABASE_URL` to a Postgres database and `ALLOW_SIGNUP` to `true`.

## How it works

```
PDF / DOCX / TXT  ->  text  ->  facts  ->  rules  ->  shortlist / review / not a match
                              (jobs, dates, degrees,     (evidence line for each)
                               city, notice, skills)
```

There is no language model in the scoring. The same resume and rules give the same answer on the same day, and each answer can be explained to a candidate.

- **Skills** are matched with aliases (`k8s` is Kubernetes) and implications (PostgreSQL counts as SQL, and the result says so). Everyday words are handled: "I excel at" is not Excel.
- **Experience** comes from job dates. Overlaps count once, and internships only if the rule says so. If someone states more years than their dates show, a person decides.
- **Score** is the weighted share of rules met, over the rules the resume answers. A missed must-have means not a match, whatever the score.

| Part | File |
|---|---|
| File to text to facts | [parse.py](backend/app/parse.py) |
| Skill names, aliases, implications | [skills.py](backend/app/skills.py) |
| Rule types and scoring | [rules.py](backend/app/rules.py) |
| Rules from a job description | [jd.py](backend/app/jd.py) |
| API, accounts, exports | [main.py](backend/app/main.py) |

## Results

Facts read correctly the first time the parser saw each set, before any fixes:

| Set | Correct |
|---|---|
| 14 sample files: PDF and Word, one and two columns, tables | 216 of 219 |
| 6 text resumes in styles it had not been tuned on | 79 of 81 |

The misses were then fixed, and both sets are now regression tests. The resumes are fictional and were written for this project, along with their expected facts. Real resumes are messier, so expect lower numbers on them.

Limited to Render's free plan (0.1 CPU, 512 MB), in Docker on a laptop: 24 seconds to start, about 0.4 seconds to screen a resume, 95 MB of memory.

## Security

- Every visitor to the demo gets a private workspace that expires after 24 hours. Companies can't reach each other's data; [the tests](backend/tests/test_api.py) try every route.
- Uploaded files are never stored, only their text. Size, page and line limits keep a crafted file from tying up the server.
- Passwords are hashed with scrypt. Session tokens and API keys are stored only as hashes.
- Rate limits, a strict content security policy, cross-site request checks, and CSV cells that can't run as formulas.
- The container runs without root, with a read-only disk and no Linux capabilities.

## Limits

- English resumes only. Scans are reported as unreadable; there is no OCR.
- Rate limits live in memory, so run one process, or move them to Redis first.
- No password reset or email verification yet.
- It suggests; it doesn't decide. Check local hiring law before relying on any automated screening.

## Tests

```sh
cd backend && python -m pytest
python scripts/accuracy.py       # the sample set, fact by fact
```

CI runs them on SQLite and Postgres, then builds the image and uses the demo inside it.
