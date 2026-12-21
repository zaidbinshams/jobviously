"""Finding known skills in text, and sorting a job description's skills into required and preferred.

Everything here is plain code: the same input always gives the same answer, and it costs nothing.
"""

import re
from dataclasses import dataclass
from typing import Literal

from app.services.skills_vocab import CASE_SENSITIVE, LIST_ONLY, SKILLS

Importance = Literal["required", "preferred"]

# A skill is only found as a whole word: "Java" is not in "JavaScript", "SQL" is not in
# "PostgreSQL", and "C" is not the start of "C++". "+", "#" and "&" count as part of a word
# so that "C" is not found in "C++" or "R" in "R&D".
_BEFORE = r"(?<![A-Za-z0-9+#&])"
_AFTER = r"(?![A-Za-z0-9+#&])"


def _term_regex(terms: list[str], flags: int) -> re.Pattern[str] | None:
    if not terms:
        return None
    # Longest first, so "Node.js" is tried before "Node". Spaces match spaces or hyphens.
    ordered = sorted(terms, key=len, reverse=True)
    alternatives = [r"[\s\-]+".join(re.escape(word) for word in term.split()) for term in ordered]
    return re.compile(_BEFORE + "(?:" + "|".join(alternatives) + ")" + _AFTER, flags)


def _list_regex(terms: list[str]) -> re.Pattern[str] | None:
    """Terms that are also plain words: found only as an item of a list ("Python, Go, SQL")."""
    if not terms:
        return None
    ordered = sorted(terms, key=len, reverse=True)
    names = "|".join(re.escape(term) for term in ordered)
    return re.compile(rf"(?:^|[,;/:(•\-–]\s*)({names})(?=\s*(?:[,;/)]|$))", re.MULTILINE)


def _normalise(name: str) -> str:
    # "Node.js", "node js" and "NodeJS" are the same name; "C#" and "C++" keep their symbols.
    return re.sub(r"[\s\-.]+", "", name.strip().casefold())


def _build() -> tuple[dict[str, list[re.Pattern[str] | None]], dict[str, str]]:
    patterns: dict[str, list[re.Pattern[str] | None]] = {}
    names: dict[str, str] = {}
    for skill, aliases in SKILLS.items():
        terms = [skill, *aliases]
        for term in terms:
            names[_normalise(term)] = skill
        free = [term for term in terms if term not in LIST_ONLY]
        patterns[skill] = [
            _term_regex([t for t in free if t not in CASE_SENSITIVE], re.IGNORECASE),
            _term_regex([t for t in free if t in CASE_SENSITIVE], 0),
            _list_regex([t for t in terms if t in LIST_ONLY]),
        ]
    return patterns, names


_PATTERNS, _NAMES = _build()


def lookup_skill(name: str) -> str | None:
    """The known skill a whole list item such as "node js" or "Golang" stands for, if any.

    Used for items in a skills list, where "Go" or "Excel" really do mean the skill.
    """
    return _NAMES.get(_normalise(name))


def find_skills(text: str) -> dict[str, int]:
    """Every known skill in the text, with how many times it is mentioned."""
    counts: dict[str, int] = {}
    for skill, _start, _end in _matches(text):
        counts[skill] = counts.get(skill, 0) + 1
    return counts


def _matches(text: str) -> list[tuple[str, int, int]]:
    found: list[tuple[str, int, int]] = []
    for skill, patterns in _PATTERNS.items():
        for pattern in patterns:
            if pattern is not None:
                group = 1 if pattern.groups else 0
                found.extend((skill, m.start(group), m.end(group)) for m in pattern.finditer(text))
    # "React Native" also contains "React": keep only the longer, more specific match.
    return [
        match
        for match in found
        if not any(
            other is not match
            and other[1] <= match[1]
            and match[2] <= other[2]
            and other[2] - other[1] > match[2] - match[1]
            for other in found
        )
    ]


# --- required or preferred --------------------------------------------------

_PREFERRED_WORDS = (
    r"nice[\s-]*to[\s-]*haves?|preferred|bonus|good[\s-]*to[\s-]*have|desirable|"
    r"a plus|is a plus|optional"
)
_PREFERRED_HEADING = re.compile(_PREFERRED_WORDS, re.IGNORECASE)
_PREFERRED_INLINE = re.compile(
    r"nice[\s-]*to[\s-]*have|\bpreferred\b|\bbonus\b|a plus|good[\s-]*to[\s-]*have|\bdesirable\b",
    re.IGNORECASE,
)
_REQUIRED_HEADING = re.compile(
    r"requirements?|qualifications?|must[\s-]*have|required|what you(?:'|’)?ll (?:need|bring)|"
    r"what we(?:'|’)re looking for|about you|responsibilit|you have|skills|tech stack|you will",
    re.IGNORECASE,
)
_BULLET = re.compile(r"^\s*(?:[-*•–·]|\d+[.)])\s")


def _heading_kind(line: str) -> Importance | None:
    """If this line is a section heading, which kind of section it starts."""
    stripped = line.strip(" \t:#*_")
    if not stripped or _BULLET.match(line) or len(stripped) > 70 or stripped.endswith("."):
        return None
    if not (line.rstrip().endswith(":") or len(stripped.split()) <= 6):
        return None
    if _PREFERRED_HEADING.search(stripped):
        return "preferred"
    if _REQUIRED_HEADING.search(stripped):
        return "required"
    return None


@dataclass(frozen=True)
class JobKeyword:
    name: str
    importance: Importance
    mentions: int


def extract_job_keywords(job_text: str) -> list[JobKeyword]:
    """The skills a job description asks for, most important first.

    A skill is "preferred" only if every mention sits in a nice-to-have section or next to
    words like "preferred" or "a plus". Otherwise it is "required".
    """
    section: Importance = "required"
    mentions: dict[str, int] = {}
    required: set[str] = set()

    for line in job_text.splitlines():
        heading = _heading_kind(line)
        if heading is not None:
            section = heading
            continue
        preferred_line = section == "preferred" or bool(_PREFERRED_INLINE.search(line))
        for skill, count in find_skills(line).items():
            mentions[skill] = mentions.get(skill, 0) + count
            if not preferred_line:
                required.add(skill)

    keywords = [
        JobKeyword(skill, "required" if skill in required else "preferred", count)
        for skill, count in mentions.items()
    ]
    keywords.sort(key=lambda k: (k.importance != "required", -k.mentions, k.name.casefold()))
    return keywords