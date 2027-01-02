import json
from datetime import datetime
from pathlib import Path

import pytest

from pipeline.match import match, rank, role_keys, title_keys, title_matches
from pipeline.profile import Profile
from pipeline.rules import load_rules

CASES = json.loads((Path(__file__).parent / "fixtures" / "match_cases.json").read_text())
PROFILE = Profile.model_validate(CASES["profile"])
NOW = datetime.fromisoformat(CASES["now"])


@pytest.mark.parametrize("case", CASES["cases"], ids=lambda c: c["name"])
def test_shared_cases(case):
    m = match(case["job"], case["company"], PROFILE, NOW)
    assert m.ok is case["ok"], m
    if "why_not_starts" in case:
        assert (m.why_not or "").startswith(case["why_not_starts"]), m.why_not
    for r in case.get("reasons_include", []):
        assert r in m.reasons, m.reasons
    for g in case.get("gaps_include", []):
        assert g in m.gaps, m.gaps
    assert m.score >= case.get("min_score", 0), m
    assert m.score <= case.get("max_score", 100), m


def test_title_keys_exclusive_roles():
    rules = load_rules()
    assert title_keys("Product Manager, AI", rules) == ["product_manager"]
    assert "backend" in title_keys("Software Engineer, Backend (Growth team)", rules)
    assert "gtm" not in title_keys("Software Engineer, Growth", rules)
    assert title_keys("Growth Marketing Manager", rules) == ["marketing"]
    assert title_keys("Manager, Platform Software Engineering", rules) == ["people_manager"]


def test_an_agent_or_a_programmer_is_not_always_a_tech_job():
    rules = load_rules()
    for title in ("Agent-Purchasing", "Travel Agent", "Music Programmer"):
        assert title_keys(title, rules) == [], title
    for title in ("AI Agent Engineer", "VoIP & Voice Agents Expert", "Agent Systems Developer"):
        assert "ai" in title_keys(title, rules), title


def test_founders_office_however_it_is_written():
    rules = load_rules()
    for role in ("Founder's Office", "Founder\u2019s Office", "Founders Office", "CEO's Office"):
        assert role_keys(role, rules) == ["founders_office"], role
        assert title_keys(f"{role} Associate", rules) == ["founders_office"], role
    assert "founders_office" not in title_keys("Founding Engineer", rules)


def test_rank_puts_kept_jobs_first():
    feed = {
        "companies": {c["job"]["company_id"]: c["company"] for c in CASES["cases"]},
        "jobs": [c["job"] for c in CASES["cases"]],
    }
    ranked = rank(feed, PROFILE, NOW)
    oks = [m.ok for _, m in ranked]
    assert oks == sorted(oks, reverse=True)
    kept = [m.score for _, m in ranked if m.ok]
    assert kept == sorted(kept, reverse=True)


def test_startup_facts_fill_only_what_is_missing():
    from pipeline.match import add_startup_facts

    companies = {"a.com": {"name": "A"}, "b.com": {"name": "B", "stage": "Growth"}}
    startups = [
        {"id": "a.com", "stage": "seed", "team_size": 9},
        {"id": "b.com", "stage": "seed"},
        {"id": "c.com", "stage": "seed"},
    ]
    add_startup_facts(companies, startups)
    assert companies == {
        "a.com": {"name": "A", "stage": "seed", "team_size": 9},
        "b.com": {"name": "B", "stage": "Growth"},
    }


# (profile role, titles it means, titles it does not)
OTHER_ROLES = CASES["roles"]


@pytest.mark.parametrize("row", OTHER_ROLES, ids=lambda r: r["role"])
def test_roles_beyond_software(row):
    rules = load_rules()
    for title in row["yes"]:
        assert title_matches(title, row["role"], rules), title
    for title in row["no"]:
        assert not title_matches(title, row["role"], rules), title


@pytest.mark.parametrize("row", CASES["people"], ids=lambda r: r["name"])
def test_other_people(row):
    m = match(row["job"], {}, Profile.model_validate(row["profile"]), NOW)
    assert m.ok is row["ok"], m
    assert (m.why_not or "").startswith(row.get("why_not_starts", ""))
    assert set(row.get("reasons_include", [])) <= set(m.reasons), m.reasons
    assert set(row.get("gaps_include", [])) <= set(m.gaps), m.gaps


def test_labelled_jobs_rank_well_and_match_the_browser():
    """100 real postings read by hand. The older rules reached 0.55."""
    from pipeline.tools.match_quality import expected, judge, load, ndcg, ranked_labels

    data = load()
    found = judge(data)
    # The browser runs the same rows (web/src/lib/match.test.ts). After changing a rule on
    # purpose: python -m pipeline.tools.match_quality --write
    assert [expected(m) for m in found] == [[r["score"], r["fit"]] for r in data["rows"]]
    labels = ranked_labels(data, found)
    assert ndcg(labels) >= 0.75 and labels[:20].count(0) <= 1


def test_fit_is_for_students_or_another_year():
    job = {"id": "a:b:1", "title": "Software Engineer Intern", "type": "internship"}
    job |= {"locations": ["Pune"], "remote": "onsite", "first_seen_at": CASES["now"]}
    later = datetime.fromisoformat("2027-01-01T00:00:00+00:00")
    for extra, gap in (
        ({"batch": [2028]}, "for another graduation year (2028)"),
        ({"students": True}, "for people still studying"),
    ):
        m = match(job | extra, {}, PROFILE, later)
        assert gap in m.gaps and m.fit == "stretch"
    ours = match(job | {"batch": [2026], "students": True}, {}, PROFILE, later)
    assert "for the 2026 batch" in ours.reasons and ours.fit != "stretch"
