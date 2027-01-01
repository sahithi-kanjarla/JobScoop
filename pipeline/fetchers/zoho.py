"""Zoho Recruit careers sites. Field notes: docs/ats-notes.md#zoho-recruit.

A company's careers site is `https://{host}/jobs/Careers`, where the host is
`{name}.zohorecruit.com`, `.in` or `.eu`; the slug is that whole host. The page carries
every job as JSON in `<input type="hidden" value="[...]" id="jobs">` (verified live
2026-12-22 with cheq and drinkprime). The JSON API the page's script also calls
(`/recruit/v2/public/Job_Openings`) is not used: robots.txt allows only `/jobs`,
`/careers` and a few form paths, then says `Disallow: /`. Pages are big (about 1.7 MB,
mostly script), with no ETag. An unknown name answers 200 with an error page. Half of the
sites leave the text out of that list: it is read from the job's own page (`detail`).
"""

from __future__ import annotations

import html
import json
import re
from datetime import datetime

from pipeline import region
from pipeline.fetchers.base import BoardResult, build_job, day_time
from pipeline.fetchers.eightfold import TECH
from pipeline.http import PoliteClient, RobotsBlocked
from pipeline.match import title_keys
from pipeline.models import Company, Job
from pipeline.rules import load_rules
from pipeline.text import html_to_text

PAGE = "https://{host}/jobs/Careers"
HOSTS = ("zohorecruit.com", "zohorecruit.in", "zohorecruit.eu")
INPUT = re.compile(r'<input type="hidden" value="([^"]*)" id="(jobs|meta)">')


def hidden(page: str) -> dict[str, object]:
    """The page's `jobs` and `meta` JSON inputs."""
    return {name: json.loads(html.unescape(value)) for value, name in INPUT.findall(page)}


def _title_slug(title: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-") or "job"


# The roles worth one more page (about 1.7 MB) for their text.
WANTED = TECH | {"founders_office", "generalist", "product_manager", "product_analyst"}
WANTED |= {"data_analyst"}
# The job's own page: `var jobs = JSON.parse('[{\\x22Posting_Title\\x22:...}]');`
DETAIL = re.compile(r"var jobs = JSON\.parse\('((?:[^'\\]|\\.)*)'\)")
ESCAPE = re.compile(r"\\(x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|.)", re.S)
LETTERS = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}


def _unescape(m: re.Match[str]) -> str:
    code = m[1]
    return chr(int(code[1:], 16)) if len(code) > 1 else LETTERS.get(code, code)


def detail(page: str) -> dict:
    """The one job on a job's own page, with the same field names as the list."""
    m = DETAIL.search(page)
    rows = json.loads(ESCAPE.sub(_unescape, m[1])) if m else []
    return rows[0] if rows else {}


def _with_text(client: PoliteClient, raw: dict, job: Job, known: set[str]) -> dict:
    """Many sites leave the description and the date out of the list; the job's own page has
    them. Asked once, for a new job open to India in a role we look for."""
    if raw.get("Job_Description") or job.id in known or not region.open_to_india(job):
        return raw
    if not WANTED & set(title_keys(job.title, load_rules())):
        return raw
    resp = client.get(str(job.apply_url), cache=False)
    found = detail(resp.text) if resp.status == 200 else {}
    return raw | {k: v for k, v in found.items() if v is not None and k != "id"}


def parse_job(raw: dict, company: Company, host: str, now: datetime) -> Job:
    title = str(raw.get("Posting_Title") or raw.get("Job_Opening_Name") or "")
    place = ", ".join(
        str(raw[k]).strip() for k in ("City", "State", "Country") if str(raw.get(k) or "").strip()
    )
    opened = str(raw.get("Date_Opened") or "")
    remote = raw.get("Remote_Job") in (True, "true", "Yes")
    return build_job(
        company=company,
        ats="zoho_recruit",
        slug=host,
        raw_id=raw["id"],
        title=title,
        apply_url=f"https://{host}/jobs/Careers/{raw['id']}/{_title_slug(title)}?source=CareerSite",
        now=now,
        locations=[place],
        posted_at=day_time(opened, now) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", opened) else None,
        workplace="remote" if remote else None,
        type_hint=str(raw.get("Job_Type") or "") or None,
        experience=raw.get("Work_Experience"),
        description=html_to_text(str(raw.get("Job_Description") or "")) or None,
    )


def fetch(client: PoliteClient, company: Company, now: datetime, known: set[str]) -> BoardResult:
    host = (company.ats_slug or "").lower()
    try:
        if not host.endswith(HOSTS):
            return BoardResult("zoho_recruit", host, "not_found")  # not a Zoho Recruit host
        resp = client.get(PAGE.format(host=host))
        if resp.status in (404, 410):
            return BoardResult("zoho_recruit", host, "not_found")
        if resp.status != 200:
            return BoardResult("zoho_recruit", host, "error", error=f"HTTP {resp.status}")
        data = hidden(resp.text)
        if "jobs" not in data:
            return BoardResult("zoho_recruit", host, "not_found")  # error page: no such company
        rows = [r for r in data["jobs"] if r.get("Publish", True)]  # type: ignore[union-attr]
        if not rows:
            return BoardResult("zoho_recruit", host, "empty")
        org = (data.get("meta") or {}).get("org_info") or {}  # type: ignore[union-attr]
        jobs = []
        for r in rows:
            job = parse_job(r, company, host, now)
            full = _with_text(client, r, job, known)
            jobs.append(job if full is r else parse_job(full, company, host, now))
        return BoardResult("zoho_recruit", host, "ok", jobs, company_name=org.get("company_name"))
    except RobotsBlocked as exc:
        return BoardResult("zoho_recruit", host, "blocked", error=str(exc))
    except Exception as exc:  # one bad board must not stop the run
        return BoardResult("zoho_recruit", host, "error", error=f"{type(exc).__name__}: {exc}")
