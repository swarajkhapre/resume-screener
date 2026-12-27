"""Draft a set of rules from a pasted job description. The company edits the draft; nothing is applied by itself."""

import math
import re

from . import places, skills
from .parse import _DEGREES
from .rules import EducationRule, ExperienceRule, LocationRule, NoticeRule, SkillsRule

_NICE = re.compile(
    r"\b(?:nice[ -]to[ -]have|good[ -]to[ -]have|preferred|preferably|bonus|a plus|is a plus|desirable|advantage|optional)\b", re.I
)
_NEED = re.compile(r"\b(?:must[ -]have|required|requirements?|essential|mandatory|what you.ll need|qualifications)\b", re.I)
_YEARS = re.compile(r"(\d{1,2})(?:\.\d)?\s*(?:\+|(?:-|–|to)\s*\d{1,2}\+?)?\s*(?:years?|yrs?)\b", re.I)
_NOTICE = re.compile(r"\bnotice\b[^.\n]{0,40}?(\d{1,3})\s*days|\b(\d{1,3})\s*days[^.\n]{0,20}\bnotice\b|\b(immediate) joiners?\b", re.I)
_PLACE = re.compile(r"\b(?:location|based (?:in|out of)|office|on-?site|hybrid|work from)\b", re.I)
_FIELDS = [
    "Computer Science",
    "Information Technology",
    "Engineering",
    "Statistics",
    "Mathematics",
    "Economics",
    "Commerce",
    "Finance",
    "Marketing",
    "Business",
]
# Too vague in a job description to screen anyone on.
_SOFT = {"Communication", "Problem Solving", "Leadership", "Negotiation"}


def draft(description: str) -> list:
    need, nice, cities = [], [], []
    years = level = notice = None
    fields: list[str] = []
    block_is_nice = False
    lines = [ln.strip()[:1000] for ln in description.splitlines() if ln.strip()]
    for n, line in enumerate(lines):
        is_title = n == 0 and len(lines) > 1 and len(line.split()) <= 8  # "Data Analyst" is the job, not a skill to have
        if len(line) < 60 and not line.startswith(("•", "-", "*")) and (line.endswith(":") or len(line.split()) <= 5):
            block_is_nice = bool(_NICE.search(line)) and not _NEED.search(line)
        for sentence in re.split(r"(?<=[.;])\s+", line):
            optional = block_is_nice or bool(_NICE.search(sentence))
            degrees = [lv for lv, p in _DEGREES if p.search(sentence)]
            for s in [] if is_title or degrees else skills.find_all(sentence):
                if s not in _SOFT:
                    (nice if optional else need).append(s)
            if not optional and years is None and (m := _YEARS.search(sentence)) and re.search(r"experience|exp\b|working", sentence, re.I):
                years = int(m[1])
            if not optional:
                if degrees:
                    level = min([*degrees, level or 9])  # "Bachelor's or Master's" asks for a Bachelor's
                    fields += [f for f in _FIELDS if re.search(rf"\b{f}\b", sentence, re.I)]
            if notice is None and (m := _NOTICE.search(sentence)):
                notice = 15 if m[3] else int(m[1] or m[2])
            if _PLACE.search(sentence):
                cities += [places.canonical(m[0]) for m in places._ANY.finditer(sentence)]

    need = list(dict.fromkeys(need))[:12]
    nice = [s for s in dict.fromkeys(nice) if s not in need][:12]
    out: list = []
    if need:
        out.append(SkillsRule(skills=need, at_least=math.ceil(len(need) * 0.6), must=True, weight=3))
    if years:
        out.append(ExperienceRule(years=years, must=True, weight=2))
    if level:
        out.append(EducationRule(level=level, terms=list(dict.fromkeys(fields)), weight=1))
    if cities:
        out.append(LocationRule(cities=list(dict.fromkeys(cities)), weight=1))
    if notice is not None:
        out.append(NoticeRule(days=notice, weight=1))
    if nice:
        out.append(SkillsRule(skills=nice, at_least=math.ceil(len(nice) / 2), weight=1))
    return out
