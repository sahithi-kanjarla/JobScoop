"""What a posting asks for, beyond a list of every tool it names: its must-have skills, and
whether it is only for people still studying or for one graduation year. Rules only, no AI.

A must-have is a skill named in the requirements part, not under "nice to have". Skills the post
offers as a choice ("Python, Java or Go") are one must-have, written "Python|Java|Go": having
one of them is enough.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from itertools import pairwise

from pipeline.rules import Rules, load_rules

MOST = 8  # must-haves kept per job: longer lists are wish lists
HEAD_CHARS = 70
MUST = re.compile(
    r"requirement|qualification|must[- ]haves?|what you(?:['’]ll| will)? (?:need|bring)|"
    r"what we(?:['’]re| are)? (?:look|expect|need)|who (?:you are|we(?:['’]re| are) looking)|"
    r"you(?:['’]ll| will)? have\b|\bskills?\b|eligib|perfect fit|right fit|essential|"
    r"(?:required|your|relevant) experience|ideal candidate|tech(?:nical)? stack",
    re.I,
)
NICE = re.compile(
    r"nice[- ]to[- ]haves?|good[- ]to[- ]haves?|bonus|preferred|desir(?:ed|able)|"
    r"\b(?:is |are |as |would be |will be )?(?:a |an )?(?:big |strong |added |huge )?"
    r"(?:plus|advantage)\b",
    re.I,
)
OTHER = re.compile(
    r"responsibilit|what you(?:['’]ll| will)? (?:do|be doing|work|own|build)|\babout\b|benefits|"
    r"perks|why join|what we offer|we offer|overview|duties|the role|our (?:team|culture)|"
    r"how to apply|selection process|equal opportunity",
    re.I,
)
# Between two skills that are a choice: "Python / Java", "Python, Java or Go".
CHOICE = re.compile(r"\bor\b|/|\|", re.I)
BREAK = re.compile(r"\band\b(?!\s*/)|&|;|\.\s|\bwith\b|\bplus\b", re.I)
EXAMPLES = re.compile(
    r"(?:one (?:or more )?of|any(?: of)?|such as|like|e\.g\.?,?|including|for example|similar to)"
    r"[^.;]{0,30}$",
    re.I,
)
# After the last skill we know: "Python, Java or Haskell", "AWS etc".
SIMILAR = re.compile(r"^\W{0,3}(?:or|etc)\b", re.I)

STUDYING = re.compile(
    r"\b(?:currently|presently) (?:pursuing|enrolled|studying)|"
    r"\b(?:are|be|is) enrolled (?:in|at)\b|"
    r"(?:^|\n)\W{0,4}pursuing (?:an?|your|their) (?:degree|b\.?|bachelor|master|m\.?)|"
    r"\b(?:final|pre-?final|penultimate)[- ]year students?\b",
    re.I,
)
GRADUATES_TOO = re.compile(
    r"recent(?:ly)? (?:graduate|completed|passed)|fresh(?:er|ers| graduates?)\b|new grad|"
    r"\b(?:or|and|/) (?:have )?(?:recently )?(?:graduat|completed)",
    re.I,
)
_YEAR = r"20[2-3]\d"
_YEARS = rf"{_YEAR}(?:\s*(?:/|,|&|-|–|\bor\b|\band\b|\bto\b)\s*{_YEAR})*"
BATCH = re.compile(
    rf"\b({_YEARS})\s*(?:batch|pass(?:ing|ed)?[- ]?outs?|graduates?\b|graduating)|"
    rf"\b(?:batch(?:es)?|class|year|graduating)(?:\s+(?:of|in))?(?:\s+(?:graduation|passing))?"
    rf"\s*[:\-–]?\s*({_YEARS})(?:\s+(?:batch|pass))?",
    re.I,
)


@dataclass
class Asks:
    must: list[str] = field(default_factory=list)
    students: bool = False  # only for people still at college
    batch: list[int] = field(default_factory=list)  # graduation years it is for

    def as_row(self) -> dict:
        """Only what was found, so that the feed stays small."""
        found = {"must": self.must, "students": self.students, "batch": self.batch}
        return {k: v for k, v in found.items() if v}


def must_lines(text: str) -> list[str]:
    """The lines of the requirements part. A heading may carry its content: "Skills: SQL"."""
    out, mode = [], "other"
    for raw in text.splitlines():
        line = raw.strip(" \t*•●■▪-–—#✔")
        if not line:
            continue
        head, colon, rest = line.partition(":")
        is_head = len(head) <= HEAD_CHARS and (bool(colon) or len(line) <= HEAD_CHARS)
        bullet = raw.lstrip()[:1] in "•●■▪-–✔"
        if is_head and not (bullet and not colon):
            kind = _kind(head)
            if kind:
                mode = kind
                line = rest.strip()
                if not line:
                    continue
        if mode == "must" and not NICE.search(line):
            out.append(line)
    return out


def _kind(head: str) -> str | None:
    if NICE.search(head):
        return "nice"
    if MUST.search(head):
        return "must"
    return "other" if OTHER.search(head) else None


def choices(line: str, skills: dict[str, re.Pattern[str]]) -> list[list[str]]:
    """The skills of one line, in order; skills offered as a choice are together."""
    hits = []
    for name, pat in skills.items():
        if m := pat.search(line):
            hits.append((m.start(), m.end(), name))
    hits.sort()
    hits = [h for i, h in enumerate(hits) if i == 0 or h[0] >= hits[i - 1][1]]
    chains: list[list[tuple[int, int, str]]] = []
    for prev, hit in pairwise([None, *hits]):
        between = line[prev[1] : hit[0]] if prev else ""
        near = prev and len(between) <= 30
        if near and (not BREAK.search(between) or re.search(r"and\s*/\s*or", between, re.I)):
            chains[-1].append(hit)
        else:
            chains.append([hit])
    out = []
    for chain in chains:
        names = [h[2] for h in chain]
        gaps = [line[a[1] : b[0]] for a, b in pairwise(chain)]
        open_list = EXAMPLES.search(line[: chain[0][0]]) or SIMILAR.search(line[chain[-1][1] :])
        if len(names) > 1 and (any(CHOICE.search(g) for g in gaps) or open_list):
            out.append(names)
        else:
            out += [[n] for n in names]
    return out


def musts(text: str, rules: Rules | None = None) -> list[str]:
    rules = rules or load_rules()
    found: list[list[str]] = []
    lines = must_lines(text)
    whole = "\n".join(lines)
    here = {name: pat for name, pat in rules.skills.items() if pat.search(whole)}
    for line in lines if here else ():
        for group in choices(line, here):
            # "Python" asked for alone says more than "Python or Java" elsewhere.
            if any(set(old) <= set(group) for old in found):
                continue
            found = [old for old in found if not set(group) < set(old)]
            found.append(group)
    return ["|".join(g) for g in found[:MOST]]


def _batch(text: str) -> list[int]:
    years: set[int] = set()
    for m in BATCH.finditer(text):
        said = m[1] or m[2]
        named = [int(y) for y in re.findall(_YEAR, said)]
        if re.search(r"-|–|\bto\b", said) and len(named) == 2 and 0 < named[1] - named[0] <= 5:
            named = list(range(named[0], named[1] + 1))
        years |= set(named)
    return sorted(years)


def read_asks(text: str, early: bool) -> Asks:
    """`early`: an internship or a job for graduates. Only those are for a year or for students;
    elsewhere "class of 2024" is somebody's story."""
    asks = Asks(must=musts(text))
    if early:
        asks.batch = _batch(text)
        asks.students = bool(STUDYING.search(text)) and not GRADUATES_TOO.search(text)
    return asks
