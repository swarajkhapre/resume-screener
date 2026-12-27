"""The rule types a company can use, and how a resume is judged against them.

Every rule ends in one of four states:
  met      the resume shows it
  partial  the resume shows some of it
  missed   the resume shows it is not met, or a skill is nowhere in the text
  unknown  the resume doesn't say. This never rejects anyone: it sends them to a person.
"""

import re
import uuid
from datetime import date
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from . import places, skills
from .parse import LEVELS, months_covered, wrapped

Term = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Terms = Annotated[list[Term], Field(min_length=1, max_length=25)]

# Rules on these would screen people on who they are, not what they can do.
_PROTECTED = re.compile(
    r"\b(?:male|female|man|woman|men|women|gender|transgender|married|unmarried|single|divorced|marital|pregnan\w+|"
    r"maternity|age|aged|young|youth\w*|date of birth|dob|religio\w+|hindu|muslim|christian|sikh|jain|buddhist|"
    r"jewish|caste|brahmin|dalit|nationality|ethnic\w*|race|disab\w+|handicapped|gay|lesbian|sexual orientation)\b",
    re.I,
)


class _Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8], max_length=32)
    must: bool = False
    weight: int = Field(2, ge=1, le=3)


class _TermRule(_Rule):
    @field_validator("skills", "titles", "terms", mode="after", check_fields=False)
    @classmethod
    def _allowed(cls, terms: list[str]) -> list[str]:
        for t in terms:
            if m := _PROTECTED.search(t):
                raise ValueError(f'"{m[0]}" can\'t be used in a rule: it screens people on a personal characteristic.')
        return list(dict.fromkeys(terms))


class SkillsRule(_TermRule):
    kind: Literal["skills"] = "skills"
    skills: Terms
    at_least: int | None = Field(None, ge=1, description="How many are needed. Empty means all of them.")
    at_work: bool = Field(False, description="Only count skills mentioned inside a job.")

    @model_validator(mode="after")
    def _tidy(self):
        self.skills = list(dict.fromkeys(skills.canonical(s) for s in self.skills))
        if self.at_least and self.at_least >= len(self.skills):
            self.at_least = None
        return self


class SkillYearsRule(_TermRule):
    kind: Literal["skill_years"] = "skill_years"
    skills: Annotated[list[Term], Field(min_length=1, max_length=1)]
    years: float = Field(ge=0.5, le=30)


class ExperienceRule(_Rule):
    kind: Literal["experience"] = "experience"
    years: float = Field(ge=0.5, le=40)
    internships: bool = Field(False, description="Count internships as experience.")


class EducationRule(_TermRule):
    kind: Literal["education"] = "education"
    level: int = Field(ge=1, le=4)
    terms: Annotated[list[Term], Field(max_length=15)] = []  # accepted fields of study


class LocationRule(_Rule):
    kind: Literal["location"] = "location"
    cities: Terms
    relocate: bool = Field(True, description="Accept people who say they will relocate.")

    @field_validator("cities")
    @classmethod
    def _tidy(cls, cities):
        return list(dict.fromkeys(places.canonical(c) for c in cities))


class NoticeRule(_Rule):
    kind: Literal["notice"] = "notice"
    days: int = Field(ge=0, le=365)


class TitleRule(_TermRule):
    kind: Literal["title"] = "title"
    titles: Terms


class KeywordsRule(_TermRule):
    kind: Literal["keywords"] = "keywords"
    terms: Terms
    at_least: int = Field(1, ge=1)

    @model_validator(mode="after")
    def _cap(self):
        self.at_least = min(self.at_least, len(self.terms))
        return self


Rule = Annotated[
    Union[SkillsRule, SkillYearsRule, ExperienceRule, EducationRule, LocationRule, NoticeRule, TitleRule, KeywordsRule],
    Field(discriminator="kind"),
]
Rules = Annotated[list[Rule], Field(max_length=20)]


class Policy(BaseModel):
    """What a job asks for: its own rules and the two score lines."""

    model_config = ConfigDict(extra="forbid")
    rules: Rules = []
    shortlist_at: int = Field(70, ge=1, le=100)
    review_at: int = Field(45, ge=0, le=100)

    @model_validator(mode="after")
    def _order(self):
        if self.review_at >= self.shortlist_at:
            raise ValueError("The review score must be below the shortlist score.")
        return self


# ---------- labels ----------


def _n(x: float) -> str:
    return f"{x:g}"


def _years(x: float) -> str:
    return f"{_n(x)} year{'' if x == 1 else 's'}"


def _some(items: list[str], limit: int = 3) -> str:
    return ", ".join(items[:limit]) + (f" +{len(items) - limit}" if len(items) > limit else "")


def label(r) -> str:
    match r.kind:
        case "skills":
            where = " at work" if r.at_work else ""
            if r.at_least:
                return f"{r.at_least} of: {_some(r.skills)}{where}"
            return _some(r.skills) + where
        case "skill_years":
            return f"{_years(r.years)} of {r.skills[0]}"
        case "experience":
            return f"{_years(r.years)} of experience"
        case "education":
            return LEVELS[r.level] + (f" in {_some(r.terms, 2)}" if r.terms else "") + (" or higher" if r.level < 4 else "")
        case "location":
            return ("In or moving to " if r.relocate else "Based in ") + _some(r.cities)
        case "notice":
            return "Can join at once" if r.days == 0 else f"Notice of {r.days} days or less"
        case "title":
            return "Has worked as " + _some(r.titles, 2)
        case "keywords":
            return ("Mentions " if r.at_least == 1 else f"Mentions {r.at_least} of: ") + _some(r.terms)


# ---------- judging one resume ----------


class _Resume:
    def __init__(self, text: str, facts: dict, today: date):
        self.lines, self.facts, self.today = text.split("\n"), facts, today
        self.jobs = facts["jobs"]
        self.wrapped = wrapped(self.lines)
        self._found: dict[tuple[str, bool], tuple[int, str | None] | None] = {}
        self._at_work = {i for j in self.jobs for i in range(j["from"], j["to"])}

    def skill(self, name: str, at_work: bool = False) -> tuple[int, str | None] | None:
        """(line, the skill that proves it) or None. A direct mention beats an implied one."""
        name = skills.canonical(name)
        key = (name, at_work)
        if key not in self._found:
            where = sorted(self._at_work) if at_work else range(len(self.lines))
            hit = None
            for proof in (name, *skills.implied_by(name)):
                line = next((i for text in (self.lines, self.wrapped) for i in where if skills.mentions(proof, text[i])), None)
                if line is not None:
                    hit = (line, None if proof == name else proof)
                    break
            self._found[key] = hit
        return self._found[key]

    def jobs_with(self, name: str) -> list[tuple[dict, int]]:
        name = skills.canonical(name)
        proofs = (name, *skills.implied_by(name))
        out = []
        for j in self.jobs:
            line = next((i for i in range(j["from"], j["to"]) if any(skills.mentions(p, self.wrapped[i]) for p in proofs)), None)
            if line is not None:
                out.append((j, line))
        return out

    def phrase(self, term: str) -> int | None:
        pattern = places.place_pattern(term) if term[0].isalnum() and term[-1].isalnum() else re.compile(re.escape(term), re.I)
        return next((i for text in (self.lines, self.wrapped) for i, ln in enumerate(text) if pattern.search(ln)), None)


def _result(state: str, points: float, reason: str, lines=()) -> dict:
    return {"state": state, "points": round(points, 3), "reason": reason, "lines": sorted(set(lines))[:8]}


def _skills(r: SkillsRule, cv: _Resume) -> dict:
    need = r.at_least or len(r.skills)
    found, missing, lines = [], [], []
    for s in r.skills:
        hit = cv.skill(s, r.at_work)
        if hit is None:
            missing.append(s)
        else:
            lines.append(hit[0])
            found.append(f"{s} (from {hit[1]})" if hit[1] else s)
    parts = []
    if found:
        parts.append("Found " + ", ".join(found) + ".")
    if missing and len(found) < need:
        parts.append(("Not in any dated job: " if r.at_work else "Not in the resume: ") + ", ".join(missing) + ".")
    points = min(1, len(found) / need)
    state = "met" if points == 1 else "partial" if found else "missed"
    if r.at_work and not cv.jobs:
        return _result("unknown", 0, "No dated jobs could be read, so there is nothing to check skills against.")
    return _result(state, points, " ".join(parts), lines)


def _skill_years(r: SkillYearsRule, cv: _Resume) -> dict:
    name, used = r.skills[0], cv.jobs_with(r.skills[0])
    if not used:
        hit = cv.skill(name)
        if hit is None:
            return _result("missed", 0, f"{name} is not in the resume.")
        return _result("unknown", 0, f"{name} is listed, but no dated job mentions it.", [hit[0]])
    years = months_covered([j for j, _ in used], cv.today, internships=True) / 12
    reason = f"Jobs that mention {name} add up to {_years(round(years, 1))}."
    lines = [x for j, line in used for x in (j["line"], line)]
    return _by_years(years, r.years, reason, lines)


def _by_years(have: float, need: float, reason: str, lines) -> dict:
    # A month of grace: "Jan 2021 - Dec 2023" and "2021 - 2023" should not fall either side of a line.
    if have + 1 / 12 >= need:
        return _result("met", 1, reason, lines)
    return _result("partial" if have >= need / 2 else "missed", have / need, reason, lines)


def _experience(r: ExperienceRule, cv: _Resume) -> dict:
    stated = cv.facts["stated_years"]
    counted = [j for j in cv.jobs if r.internships or not j["internship"]]
    if not counted:
        if stated:
            return _by_years(
                stated["years"], r.years, f"States {_years(stated['years'])}; no dated jobs to check it against.", [stated["line"]]
            )
        if cv.jobs:
            return _result("missed", 0, "Only internships, which this rule doesn't count.", [j["line"] for j in cv.jobs])
        return _result("unknown", 0, "No job dates could be read.")
    years = months_covered(cv.jobs, cv.today, r.internships) / 12
    jobs = f"{len(counted)} dated job{'' if len(counted) == 1 else 's'}"
    reason = f"{_years(round(years, 1))} across {jobs}, overlaps counted once."
    lines = [j["line"] for j in counted]
    if stated and stated["years"] - years >= 1.5:
        reason += f" The resume states {_years(stated['years'])}."
        lines.append(stated["line"])
        # The dates fall short but the person claims enough. Undated jobs are common, so a person decides.
        if years + 1 / 12 < r.years <= stated["years"]:
            return _result("unknown", years / r.years, reason, lines)
    return _by_years(years, r.years, reason, lines)


def _education(r: EducationRule, cv: _Resume) -> dict:
    degrees = cv.facts["education"]
    if not degrees:
        return _result("unknown", 0, "No degree could be read.")
    enough = [d for d in degrees if d["level"] >= r.level]
    best = max(d["level"] for d in degrees)
    if not enough:
        return _result("partial" if best == r.level - 1 else "missed", 0.5 if best == r.level - 1 else 0,
                       f"Highest degree found: {LEVELS[best]}.", [d["line"] for d in degrees if d["level"] == best])  # fmt: skip
    done = [d for d in enough if not d["in_progress"]]
    if not done:
        return _result("unknown", 0.5, f"{LEVELS[enough[0]['level']]} still in progress.", [d["line"] for d in enough])
    if not r.terms:
        top = max(done, key=lambda d: d["level"])
        return _result("met", 1, f"{LEVELS[top['level']]} found.", [top["line"]])
    for d in done:
        for i in range(d["line"], min(d["line"] + 2, len(cv.lines))):
            for t in r.terms:
                if skills.mentions(t, cv.lines[i]):
                    return _result("met", 1, f"{LEVELS[d['level']]} in {t}.", [d["line"], i])
    return _result("partial", 0.5, "Degree level is met; the field of study isn't one you listed.", [d["line"] for d in done])


def _location(r: LocationRule, cv: _Resume) -> dict:
    here, relocate = cv.facts["location"], cv.facts["relocate"]
    if here and here["city"] in r.cities:
        return _result("met", 1, f"Based in {here['city']}" + (", from the current job." if here["from_job"] else "."), [here["line"]])
    for city in r.cities:  # a place outside the known list, looked for in the contact block only
        if city not in places.CITIES:
            pattern = places.place_pattern(city)
            top = [i for i, s in enumerate(cv.facts["sections"][:15]) if s == "header" and pattern.search(cv.lines[i])]
            if top:
                return _result("met", 1, f"{city} is in the contact details.", top[:1])
    if r.relocate and relocate is not None:
        return _result("met", 1, "Says they will relocate" + (f" (now in {here['city']})." if here else "."), [relocate])
    if here is None:
        return _result("unknown", 0, "No location could be read.")
    return _result("missed", 0, f"Based in {here['city']}, with no mention of relocating.", [here["line"]])


def _notice(r: NoticeRule, cv: _Resume) -> dict:
    n = cv.facts["notice"]
    if n is None:
        return _result("unknown", 0, "The resume doesn't give a notice period.")
    say = "Can join at once." if n["days"] == 0 else f"Notice period is {n['days']} days."
    return _result("met", 1, say, [n["line"]]) if n["days"] <= r.days else _result("missed", 0, say, [n["line"]])


def _title(r: TitleRule, cv: _Resume) -> dict:
    if not cv.jobs:
        return _result("unknown", 0, "No dated jobs could be read.")
    for j in cv.jobs:
        for t in r.titles:
            if places.place_pattern(t).search(j["title"]):
                return _result("met", 1, f"Held a {t} role: {j['title']}", [j["line"], j["from"]])
    return _result("missed", 0, "No job title matches.")


def _keywords(r: KeywordsRule, cv: _Resume) -> dict:
    hits = {t: i for t in r.terms if (i := cv.phrase(t)) is not None}
    points = min(1, len(hits) / r.at_least)
    reason = "Found " + ", ".join(hits) + "." if hits else "None of these are in the resume."
    return _result("met" if points == 1 else "partial" if hits else "missed", points, reason, hits.values())


_JUDGES = {
    "skills": _skills, "skill_years": _skill_years, "experience": _experience, "education": _education,
    "location": _location, "notice": _notice, "title": _title, "keywords": _keywords,
}  # fmt: skip


def screen(text: str, facts: dict, policy: Policy, company_rules: list, today: date) -> dict:
    """Judge one resume. Same resume, same rules, same day: always the same answer."""
    cv = _Resume(text, facts, today)
    checks = []
    for source, rules in (("company", company_rules), ("job", policy.rules)):
        for r in rules:
            res = _JUDGES[r.kind](r, cv)
            checks.append({"id": r.id, "kind": r.kind, "label": label(r), "must": r.must, "weight": r.weight, "source": source, **res})
    # What a resume leaves out lowers nothing: the score is over the rules it answers.
    known = [c for c in checks if c["state"] != "unknown"]
    total = sum(c["weight"] for c in known)
    score = round(100 * sum(c["weight"] * c["points"] for c in known) / total) if total else 0
    failed = [c for c in checks if c["must"] and c["state"] in ("missed", "partial")]
    open_musts = [c for c in checks if c["must"] and c["state"] == "unknown"]

    if not checks:
        outcome, why = "review", "No rules are set, so everyone needs a manual look."
    elif failed:
        outcome, why = "reject", "Misses a must-have: " + "; ".join(c["label"] for c in failed) + "."
    elif not known:
        outcome, why = "review", "The resume doesn't answer any of the rules."
    elif open_musts:
        outcome, why = "review", "The resume doesn't say: " + "; ".join(c["label"] for c in open_musts) + "."
    elif score >= policy.shortlist_at:
        outcome, why = "shortlist", f"Scores {score}, and shortlisting starts at {policy.shortlist_at}."
    elif score >= policy.review_at:
        outcome, why = "review", f"Scores {score}, between {policy.review_at} and {policy.shortlist_at}."
    else:
        outcome, why = "reject", f"Scores {score}, below {policy.review_at}."
    return {"outcome": outcome, "score": score, "why": why, "checks": checks}
