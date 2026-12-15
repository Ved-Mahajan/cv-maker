"""Zero-token httpx job-board scanner, URL liveness gate, JD distiller, and LinkedIn/funding parsers."""

from __future__ import annotations

import html as _html
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date
from urllib.parse import urlparse

import httpx

from .models import InboxItem, ParsedAd, PortalSource

_TAG_RE = re.compile(r"<(script|style|noscript|svg)[^>]*>.*?</\1>", re.S | re.I)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"[ \t\r\f\v]+")
_BLANK_LINES_RE = re.compile(r"\n{3,}")
_IFRAME_ATS_RE = re.compile(
    r"""<iframe[^>]+src=["'](https?://[^"']*(?:ashbyhq\.com|greenhouse\.io|lever\.co|workable\.com)[^"']*)["']""",
    re.I,
)
_CLOSED_PHRASES = (
    "no longer accepting applications",
    "this job is no longer available",
    "this position has been filled",
    "position is closed",
    "job has expired",
    "posting has closed",
    "application window has closed",
    "stelle ist nicht mehr verfügbar",
    "diese stelle ist bereits besetzt",
    "bewerbungsfrist abgelaufen",
)
_GENERIC_CAREERS_PATHS = {"", "/", "/careers", "/careers/", "/jobs", "/jobs/", "/open-positions"}


@dataclass
class LivenessResult:
    url: str
    final_url: str
    status: str  # "active" | "closed" | "inconclusive"
    reason: str
    title: str = ""
    jd_text: str = ""
    posted_at: str = ""
    meta: dict = field(default_factory=dict)


_JSONLD_RE = re.compile(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I)


def _walk_jobposting(node) -> dict | None:
    if isinstance(node, list):
        for item in node:
            found = _walk_jobposting(item)
            if found:
                return found
    elif isinstance(node, dict):
        t = node.get("@type")
        types = t if isinstance(t, list) else [t]
        if any(str(x).lower() == "jobposting" for x in types if x):
            return node
        if "@graph" in node:
            return _walk_jobposting(node["@graph"])
    return None


def extract_jobposting_jsonld(raw_html: str) -> dict:
    """Extract schema.org JobPosting metadata from <script type='application/ld+json'> blocks."""
    for m in _JSONLD_RE.finditer(raw_html or ""):
        try:
            data = json.loads(_html.unescape(m.group(1).strip()))
        except Exception:
            continue
        jp = _walk_jobposting(data)
        if not jp:
            continue
        org = jp.get("hiringOrganization")
        company = org.get("name", "") if isinstance(org, dict) else (str(org) if org else "")
        loc_obj = jp.get("jobLocation")
        if isinstance(loc_obj, list) and loc_obj:
            loc_obj = loc_obj[0]
        loc = ""
        if isinstance(loc_obj, dict):
            addr = loc_obj.get("address")
            if isinstance(addr, dict):
                loc = ", ".join(str(x) for x in (addr.get("addressLocality"), addr.get("addressCountry")) if x)
            elif isinstance(addr, str):
                loc = addr
        loc_type = str(jp.get("jobLocationType") or "")
        work_mode = "Remote" if "telecommute" in loc_type.lower() else ""
        sal = ""
        base_sal = jp.get("baseSalary")
        if isinstance(base_sal, dict):
            val = base_sal.get("value")
            cur = base_sal.get("currency") or ""
            if isinstance(val, dict):
                lo, hi = val.get("minValue"), val.get("maxValue")
                if lo or hi:
                    sal = f"{lo or ''}–{hi or ''} {cur}".strip("– ")
            elif val:
                sal = f"{val} {cur}".strip()
        return {
            "role": str(jp.get("title") or "").strip(),
            "company": str(company).strip(),
            "location": loc.strip(),
            "work_mode": work_mode,
            "posted_at": str(jp.get("datePosted") or "")[:10],
            "salary_hint": sal,
            "description": html_to_text(str(jp.get("description") or "")),
        }
    return {}


def html_to_text(raw_html: str) -> str:
    cleaned = _TAG_RE.sub(" ", raw_html or "")
    cleaned = re.sub(r"</?(?:p|div|li|br|h[1-6]|tr|section|article)[^>]*>", "\n", cleaned, flags=re.I)
    cleaned = _HTML_TAG_RE.sub(" ", cleaned)
    cleaned = _html.unescape(cleaned)
    lines = [_WS_RE.sub(" ", ln).strip() for ln in cleaned.splitlines()]
    return _BLANK_LINES_RE.sub("\n\n", "\n".join(ln for ln in lines if ln)).strip()


def _extract_title(raw_html: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", raw_html or "", re.S | re.I)
    return _html.unescape(_WS_RE.sub(" ", m.group(1)).strip()) if m else ""


def classify_liveness(
    url: str,
    final_url: str,
    status_code: int,
    raw_html: str,
    extracted_text: str | None = None,
) -> LivenessResult:
    """Deterministic liveness gate matching career-ops check-liveness rules."""
    title = _extract_title(raw_html)
    meta = extract_jobposting_jsonld(raw_html) if extracted_text is None else {}
    jsonld_desc = meta.get("description", "")
    text = extracted_text if extracted_text is not None else (jsonld_desc if len(jsonld_desc) >= 200 else html_to_text(raw_html))
    posted_at = meta.get("posted_at", "")
    low = text.lower()

    if status_code in (404, 410):
        return LivenessResult(url, final_url, "closed", f"HTTP {status_code}", title, text, posted_at, meta)

    for phrase in _CLOSED_PHRASES:
        if phrase in low:
            return LivenessResult(url, final_url, "closed", f"Matched closed notice: '{phrase}'", title, text, posted_at, meta)

    # Hard redirect to generic careers landing page
    orig_path = urlparse(url).path.rstrip("/")
    fin_path = urlparse(final_url).path.rstrip("/")
    if orig_path and orig_path not in _GENERIC_CAREERS_PATHS and fin_path in _GENERIC_CAREERS_PATHS:
        return LivenessResult(url, final_url, "closed", "Redirected to generic careers root", title, text, posted_at, meta)

    if len(text) < 220:
        if _IFRAME_ATS_RE.search(raw_html or ""):
            return LivenessResult(url, final_url, "inconclusive", "Embedded ATS iframe detected; content minimal",
                                  title, text, posted_at, meta)
        return LivenessResult(url, final_url, "inconclusive", "Insufficient JD text extracted", title, text, posted_at, meta)

    return LivenessResult(url, final_url, "active", "Posting text extracted", title, text, posted_at, meta)


_COMMON_SKILLS = (
    "Python", "SQL", "TypeScript", "JavaScript", "Java", "Go", "Rust", "C++", "Docker", "Kubernetes",
    "AWS", "GCP", "Azure", "PyTorch", "TensorFlow", "Spark", "Airflow", "dbt", "Kafka", "PostgreSQL",
    "React", "FastAPI", "GraphQL", "Terraform", "Linux", "Git", "CI/CD", "LLM", "RAG", "MLOps",
)
_SAL_HINT_RE = re.compile(r"(?:€|\$|£|EUR|USD|CHF)\s*\d[\d.,kK\s\-–to]*|\d[\d.,]+\s*(?:€|\$|£|EUR|USD|CHF)", re.I)


def summarize_job_heuristic(jd_text: str, title: str = "", meta: dict | None = None) -> ParsedAd:
    """Instant, zero-LLM structured summary from JSON-LD metadata and deterministic JD heuristics."""
    m = meta or {}
    text = (jd_text or "").strip()
    low = text.lower()
    lang = "de" if sum(low.count(w) for w in (" und ", " wir ", " für ", " mit ", " erfahrung ")) >= 3 else "en"

    work_mode = m.get("work_mode", "")
    if not work_mode:
        if re.search(r"\b(?:fully\s+remote|100%\s+remote|remote\b)", low):
            work_mode = "Remote"
        elif "hybrid" in low:
            work_mode = "Hybrid"
        elif re.search(r"\b(?:on-?site|in-office|vor ort)\b", low):
            work_mode = "Onsite"

    role = m.get("role", "") or (title.split("|")[0].split(" - ")[0].strip() if title else "")
    company = m.get("company", "")
    location = m.get("location", "")
    salary_hint = m.get("salary_hint", "")
    if not salary_hint:
        sm = _SAL_HINT_RE.search(text)
        if sm:
            salary_hint = sm.group(0).strip()

    lines = [ln.strip(" •-*–\t") for ln in text.splitlines() if len(ln.strip()) > 25]
    summary = " ".join(lines[:2])[:340]
    if len(" ".join(lines[:2])) > 340:
        summary = summary.rsplit(" ", 1)[0] + "…"

    reqs = [
        ln.strip(" •-*–\t")
        for ln in text.splitlines()
        if ln.lstrip().startswith(("•", "-", "*", "–")) and 15 <= len(ln.strip()) <= 180
    ][:6]

    keywords = [kw for kw in _COMMON_SKILLS if re.search(rf"(?<!\w){re.escape(kw.lower())}(?!\w)", low)][:12]

    return ParsedAd(
        company=company,
        role=role,
        language=lang,
        work_mode=work_mode,
        summary=summary,
        location=location,
        salary_hint=salary_hint,
        requirements=reqs,
        keywords=keywords,
    )


def fetch_and_check_url(url: str, timeout: float = 15.0) -> LivenessResult:
    """Fetch a job posting URL, follow embedded ATS iframes if needed, and classify liveness."""
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) CV-Maker/1.0"}
    with httpx.Client(follow_redirects=True, timeout=timeout, headers=headers) as client:
        resp = client.get(url)
        res = classify_liveness(url, str(resp.url), resp.status_code, resp.text)
        if res.status == "inconclusive":
            m = _IFRAME_ATS_RE.search(resp.text)
            if m:
                try:
                    sub = client.get(m.group(1))
                    sub_res = classify_liveness(url, str(sub.url), sub.status_code, sub.text)
                    if sub_res.status == "active" or sub_res.status == "closed":
                        return sub_res
                except httpx.HTTPError:
                    pass
        return res


# ------------------------------------------------------- public ATS adapters


def parse_greenhouse_jobs(company: str, payload: dict) -> list[InboxItem]:
    items: list[InboxItem] = []
    for job in payload.get("jobs", []) or []:
        loc = (job.get("location") or {}).get("name", "")
        content = html_to_text(job.get("content") or "")
        items.append(InboxItem(
            company=company,
            role=str(job.get("title") or "").strip(),
            location=str(loc).strip(),
            url=str(job.get("absolute_url") or "").strip(),
            source="greenhouse",
            posted_at=str(job.get("updated_at") or "")[:10],
            jd_text=content,
            liveness="active",
        ))
    return items


def parse_lever_jobs(company: str, payload: list) -> list[InboxItem]:
    items: list[InboxItem] = []
    for job in payload or []:
        cats = job.get("categories") or {}
        desc = html_to_text(job.get("description") or "") or str(job.get("descriptionPlain") or "")
        items.append(InboxItem(
            company=company,
            role=str(job.get("text") or "").strip(),
            location=str(cats.get("location") or "").strip(),
            url=str(job.get("hostedUrl") or "").strip(),
            source="lever",
            jd_text=desc,
            liveness="active",
        ))
    return items


def parse_ashby_jobs(company: str, payload: dict) -> list[InboxItem]:
    items: list[InboxItem] = []
    for job in payload.get("jobs", []) or []:
        items.append(InboxItem(
            company=company,
            role=str(job.get("title") or "").strip(),
            location=str(job.get("location") or "").strip(),
            url=str(job.get("jobUrl") or "").strip(),
            source="ashby",
            posted_at=str(job.get("publishedAt") or "")[:10],
            jd_text=html_to_text(job.get("descriptionHtml") or "") or str(job.get("descriptionPlain") or ""),
            liveness="active",
        ))
    return items


def parse_rss_jobs(company: str, xml_text: str) -> list[InboxItem]:
    items: list[InboxItem] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return items
    for node in root.findall(".//item") + root.findall(".//{http://www.w3.org/2005/Atom}entry"):
        title = (node.findtext("title") or node.findtext("{http://www.w3.org/2005/Atom}title") or "").strip()
        link = (node.findtext("link") or "").strip()
        if not link:
            link_el = node.find("{http://www.w3.org/2005/Atom}link")
            if link_el is not None:
                link = link_el.attrib.get("href", "").strip()
        desc = (
            node.findtext("description")
            or node.findtext("{http://www.w3.org/2005/Atom}summary")
            or node.findtext("{http://www.w3.org/2005/Atom}content")
            or ""
        )
        pub = (node.findtext("pubDate") or node.findtext("{http://www.w3.org/2005/Atom}updated") or "").strip()
        if title:
            items.append(InboxItem(
                company=company,
                role=title,
                url=link,
                source="rss",
                posted_at=pub[:16],
                jd_text=html_to_text(desc),
                liveness="active" if link else "unknown",
            ))
    return items


def scan_portal(portal: PortalSource, timeout: float = 12.0) -> list[InboxItem]:
    """Scan a single configured PortalSource using public zero-auth ATS endpoints."""
    tok = portal.board_token.strip()
    with httpx.Client(follow_redirects=True, timeout=timeout) as client:
        if portal.ats == "greenhouse":
            url = f"https://boards-api.greenhouse.io/v1/boards/{tok}/jobs?content=true"
            r = client.get(url)
            r.raise_for_status()
            return parse_greenhouse_jobs(portal.company, r.json())
        if portal.ats == "lever":
            url = f"https://api.lever.co/v0/postings/{tok}?mode=json"
            r = client.get(url)
            r.raise_for_status()
            return parse_lever_jobs(portal.company, r.json())
        if portal.ats == "ashby":
            url = f"https://api.ashbyhq.com/posting-api/job-board/{tok}"
            r = client.get(url)
            r.raise_for_status()
            return parse_ashby_jobs(portal.company, r.json())
        if portal.ats == "workable":
            url = f"https://apply.workable.com/api/v1/widget/accounts/{tok}"
            r = client.get(url)
            r.raise_for_status()
            jobs = r.json().get("jobs", []) or []
            return [
                InboxItem(company=portal.company, role=str(j.get("title") or ""),
                          location=str(j.get("city") or j.get("country") or ""),
                          url=str(j.get("url") or ""), source="workable", liveness="active")
                for j in jobs
            ]
        if portal.ats == "recruitee":
            url = f"https://{tok}.recruitee.com/api/offers/"
            r = client.get(url)
            r.raise_for_status()
            offers = r.json().get("offers", []) or []
            return [
                InboxItem(company=portal.company, role=str(o.get("title") or ""),
                          location=str(o.get("location") or ""),
                          url=str(o.get("careers_url") or ""), source="recruitee",
                          jd_text=html_to_text(o.get("description") or ""), liveness="active")
                for o in offers
            ]
        if portal.ats == "personio":
            url = f"https://{tok}.jobs.personio.de/xml"
            r = client.get(url)
            r.raise_for_status()
            root = ET.fromstring(r.text)
            out: list[InboxItem] = []
            for pos in root.findall(".//position"):
                pid = (pos.findtext("id") or "").strip()
                name = (pos.findtext("name") or "").strip()
                office = (pos.findtext("office") or "").strip()
                desc = "\n".join(html_to_text(d.findtext("value") or "") for d in pos.findall(".//jobDescription"))
                out.append(InboxItem(
                    company=portal.company, role=name, location=office,
                    url=f"https://{tok}.jobs.personio.de/job/{pid}" if pid else "",
                    source="personio", jd_text=desc, liveness="active",
                ))
            return out
        if portal.ats == "rss" and portal.url:
            r = client.get(portal.url)
            r.raise_for_status()
            return parse_rss_jobs(portal.company, r.text)
    return []


def discover_company_board(company_name: str, timeout: float = 6.0) -> PortalSource | None:
    """Probe public ATS endpoints (Greenhouse, Lever, Ashby) for a company name."""
    slug = re.sub(r"[^a-z0-9]", "", company_name.lower())
    hyphen = re.sub(r"[^a-z0-9]+", "-", company_name.lower()).strip("-")
    candidates = list(dict.fromkeys([slug, hyphen]))
    probes = [
        ("greenhouse", lambda t: f"https://boards-api.greenhouse.io/v1/boards/{t}/jobs"),
        ("ashby", lambda t: f"https://api.ashbyhq.com/posting-api/job-board/{t}"),
        ("lever", lambda t: f"https://api.lever.co/v0/postings/{t}?mode=json"),
    ]
    with httpx.Client(timeout=timeout) as client:
        for tok in candidates:
            if not tok:
                continue
            for ats_kind, mk_url in probes:
                try:
                    r = client.get(mk_url(tok))
                    if r.status_code == 200:
                        return PortalSource(company=company_name.strip(), ats=ats_kind, board_token=tok)
                except httpx.HTTPError:
                    continue
    return None


# ------------------------------------------ LinkedIn alert & funded startups


_LI_URL_RE = re.compile(r"https?://(?:www\.)?linkedin\.com/comm/jobs/view/\d+[^\s)>\"']*|https?://(?:www\.)?linkedin\.com/jobs/view/\d+[^\s)>\"']*", re.I)


def parse_linkedin_alert(email_text: str) -> list[InboxItem]:
    """Parse pasted LinkedIn job alert emails into InboxItems without requiring OAuth."""
    items: list[InboxItem] = []
    seen: set[str] = set()
    lines = [ln.strip() for ln in (email_text or "").splitlines() if ln.strip()]
    for i, ln in enumerate(lines):
        for m in _LI_URL_RE.finditer(ln):
            url = m.group(0).split("?")[0]
            if url in seen:
                continue
            seen.add(url)
            role = lines[i - 2] if i >= 2 and not lines[i - 2].startswith("http") else ""
            company = lines[i - 1] if i >= 1 and not lines[i - 1].startswith("http") else ""
            if "·" in company:
                company, loc = [x.strip() for x in company.split("·", 1)]
            else:
                loc = ""
            items.append(InboxItem(
                company=company or "LinkedIn Job",
                role=role or "Role from LinkedIn Alert",
                location=loc,
                url=url,
                source="linkedin_alert",
                added_at=date.today().isoformat(),
            ))
    return items


def fetch_funded_companies_rss(feed_url: str = "https://techcrunch.com/category/fundraising/feed/",
                               timeout: float = 10.0) -> list[dict]:
    """Read public funding announcements RSS (review-first; never edits user portals automatically)."""
    with httpx.Client(follow_redirects=True, timeout=timeout) as client:
        r = client.get(feed_url)
        r.raise_for_status()
    root = ET.fromstring(r.text)
    out: list[dict] = []
    for item in root.findall(".//item")[:20]:
        out.append({
            "title": (item.findtext("title") or "").strip(),
            "link": (item.findtext("link") or "").strip(),
            "published": (item.findtext("pubDate") or "").strip()[:16],
        })
    return out
