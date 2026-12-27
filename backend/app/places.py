"""Cities the parser knows, with other spellings. A rule may still name any other place."""

import re
from functools import lru_cache

_CITIES = """
Mumbai: Bombay, Navi Mumbai, Thane
Bengaluru: Bangalore
Delhi: New Delhi, Delhi NCR
Gurugram: Gurgaon
Noida: Greater Noida
Hyderabad: Secunderabad
Chennai: Madras
Pune
Kolkata: Calcutta
Ahmedabad
Jaipur
Lucknow
Indore
Nagpur
Bhopal
Surat
Vadodara: Baroda
Kochi: Cochin, Ernakulam
Thiruvananthapuram: Trivandrum
Coimbatore
Chandigarh: Mohali
Bhubaneswar
Visakhapatnam: Vizag
Mysuru: Mysore
Nashik: Nasik
Patna
Goa
Mangaluru: Mangalore
London
Manchester
Dublin
Berlin
Munich
Paris
Amsterdam
Madrid
Barcelona
Zurich
Warsaw
Lisbon
Dubai
Abu Dhabi
Riyadh
Doha
Singapore
Kuala Lumpur
Jakarta
Manila
Bangkok
Hong Kong
Tokyo
Sydney
Melbourne
Auckland
Toronto
Vancouver
New York: New York City, NYC, Brooklyn
San Francisco: Bay Area
San Jose
Los Angeles
Seattle
Austin
Boston
Chicago
Atlanta
Dallas
Houston
Denver
Miami
Washington DC: Washington D.C, Washington
Cairo
Nairobi
Lagos
Johannesburg
Cape Town
"""

_ALIAS: dict[str, str] = {}
for _row in _CITIES.strip().splitlines():
    _name, _, _others = _row.partition(":")
    for _a in (_name, *_others.split(",")):
        if _a.strip():
            _ALIAS[_a.strip().lower()] = _name.strip()

CITIES = sorted(set(_ALIAS.values()))
_ANY = re.compile(r"\b(?:" + "|".join(re.escape(a) for a in sorted(_ALIAS, key=len, reverse=True)) + r")\b", re.I)


def canonical(place: str) -> str:
    place = " ".join(place.split())
    return _ALIAS.get(place.lower(), place)


def find_city(line: str) -> str | None:
    m = _ANY.search(line)
    return _ALIAS[m[0].lower()] if m else None


@lru_cache(maxsize=512)
def place_pattern(place: str) -> re.Pattern[str]:
    return re.compile(rf"\b{re.escape(place)}\b", re.I)
