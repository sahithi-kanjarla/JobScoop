"""How well does matching rank the labelled jobs? `python -m pipeline.tools.match_quality`

Reads pipeline/tests/fixtures/match_labels.json (what the labels mean is written there).
nDCG compares the order with a perfect one: 1.0 is perfect, and the top counts most."""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime
from pathlib import Path

from pipeline.match import Match, match
from pipeline.profile import Profile

LABELS = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "match_labels.json"


def load() -> dict:
    return json.loads(LABELS.read_text(encoding="utf-8"))


def judge(data: dict) -> list[Match]:
    profile = Profile.model_validate(data["profile"])
    now = datetime.fromisoformat(data["now"])
    return [match(r["job"], r["company"], profile, now) for r in data["rows"]]


def expected(m: Match) -> list:
    """What both matchers must agree on. A job that is left out has no score in the browser."""
    return [m.score, m.fit] if m.ok else [None, None]


def ndcg(labels: list[int], top: int = 20) -> float:
    def gain(xs: list[int]) -> float:
        return sum((2**x - 1) / math.log2(i + 2) for i, x in enumerate(xs[:top]))

    return gain(labels) / gain(sorted(labels, reverse=True))


def ranked_labels(data: dict, matches: list[Match]) -> list[int]:
    order = sorted(range(len(matches)), key=lambda i: (not matches[i].ok, -matches[i].score, i))
    return [data["rows"][i]["label"] for i in order]


def main() -> None:
    data = load()
    found = judge(data)
    labels = ranked_labels(data, found)
    top = labels[:20]
    print(f"top 20: {top.count(2)} good, {top.count(1)} a stretch, {top.count(0)} poor")
    print(f"nDCG@20: {ndcg(labels):.2f}")
    for fit in ("strong", "possible", "stretch"):
        mine = [r["label"] for r, m in zip(data["rows"], found, strict=True) if m.fit == fit]
        print(f"{fit:>8}: {mine.count(2)} good, {mine.count(1)} a stretch, {mine.count(0)} poor")
    if "--write" in sys.argv:
        for row, m in zip(data["rows"], found, strict=True):
            row["score"], row["fit"] = expected(m)
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        LABELS.write_text(text.replace('{"label"', '\n{"label"') + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
