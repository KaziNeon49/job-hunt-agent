"""Fetch remote jobs from free public job APIs (no key needed).

Each source asks to be credited and linked, and not to be hit too often:
- every job keeps its source name and its original URL, and the app links there;
- results are cached on disk and refreshed at most every CACHE_HOURS.
"""
import html
import json
import re
import sys
import time
from pathlib import Path

import requests

UA = {"User-Agent": "job-hunt-agent/1.0 (personal job search)"}

# In the web version the app runs inside the browser (Pyodide). Browsers block
# sites that don't allow cross-site requests, so calls go through the hosting
# site's own proxy paths (see web/netlify.toml) instead.
IN_BROWSER = sys.platform == "emscripten"
PROXY = {"https://himalayas.app/": "/proxy/himalayas/", "https://jobicy.com/": "/proxy/jobicy/",
         "https://remoteok.com/": "/proxy/remoteok/", "https://remotive.com/": "/proxy/remotive/"}


def _get(url, params=None, headers=None, timeout=30):
    if IN_BROWSER:
        from js import location  # the page's own address, e.g. https://xyz.netlify.app
        for real, local in PROXY.items():
            if url.startswith(real):
                url = location.origin + local + url[len(real):]
        return requests.get(url, params=params)  # browsers set their own User-Agent
    return requests.get(url, params=params, headers=headers, timeout=timeout)
CACHE = Path(__file__).resolve().parent.parent / "data" / "jobs_cache.json"
CACHE_HOURS = 6

DEFAULT_QUERIES = ["data analyst", "business analyst", "data scientist", "machine learning",
                   "business intelligence", "reporting analyst", "junior data", "nlp"]

# Words that don't say what the job is, so they can't make a title "match" on their own.
FILLER = {"junior", "senior", "remote", "and", "the", "for", "with", "entry", "level", "lead", "head",
          "specialist", "associate", "assistant", "officer", "executive", "intern", "trainee", "jr", "sr"}
# A few common short forms, so "machine learning" also keeps "ML Engineer".
SYNONYMS = {"machine learning": ["ml", "ai"], "artificial intelligence": ["ai"],
            "business intelligence": ["bi"], "nlp": ["nlp", "language"], "developer": ["engineer", "programmer"],
            "software engineer": ["developer"], "designer": ["design"], "marketing": ["marketer", "seo", "growth"],
            "video editor": ["video", "editor"], "customer support": ["customer", "support", "service"],
            "accountant": ["accounting", "bookkeeper", "finance"], "writer": ["writing", "copywriter", "content"]}


def title_filter(queries):
    """Regex that a job title must match: any meaningful word of any search title."""
    words = set()
    for q in queries:
        q = q.lower().strip()
        words |= {w for w in re.findall(r"[a-z+#]+", q) if len(w) > 1 and w not in FILLER}
        for key, extra in SYNONYMS.items():
            if key in q:
                words |= set(extra)
    if not words:
        return re.compile(r".")
    # short words (ml, ai, bi, seo) must be whole words; longer ones may be a word start ("design" -> "designer")
    parts = [re.escape(w) + (r"\b" if len(w) <= 3 else "") for w in sorted(words, key=len, reverse=True)]
    return re.compile(r"\b(?:" + "|".join(parts) + r")", re.I)


def clean_html(s: str) -> str:
    s = re.sub(r"<(br|p|li|h\d|div)[^>]*>", "\n", s or "", flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\xa0]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n", s).strip()


def _job(source, title, company, url, desc, locations, seniority="", date="", salary=""):
    return {"source": source, "title": (title or "").strip(), "company": (company or "").strip(),
            "url": url, "description": clean_html(desc), "locations": locations,
            "seniority": seniority, "date": str(date)[:10], "salary": salary}


def himalayas(queries, pages=2, country=None):
    out = []
    for q in queries:
        for page in range(1, pages + 1):
            r = _get("https://himalayas.app/jobs/api/search", params={"q": q, "page": page, **({"country": country} if country else {})},
                             headers=UA, timeout=30)
            r.raise_for_status()
            jobs = r.json().get("jobs", [])
            for j in jobs:
                sal = ""
                if j.get("minSalary"):
                    sal = f"{j.get('currency') or ''} {j['minSalary']:,}–{j.get('maxSalary') or j['minSalary']:,}".strip()
                out.append(_job("Himalayas", j.get("title"), j.get("companyName"), j.get("applicationLink"),
                                j.get("description") or j.get("excerpt"), j.get("locationRestrictions") or [],
                                ", ".join(j.get("seniority") or []),
                                time.strftime("%Y-%m-%d", time.gmtime(j["pubDate"])) if j.get("pubDate") else "",
                                sal))
            if len(jobs) < 20:
                break
            if not IN_BROWSER:
                time.sleep(0.5)
    return out


def jobicy():
    r = _get("https://jobicy.com/api/v2/remote-jobs",
                     params={"count": 50}, headers=UA, timeout=30)
    r.raise_for_status()
    out = []
    for j in r.json().get("jobs", []):
        geo = j.get("jobGeo") or ""
        locs = [] if geo.lower() in ("anywhere", "worldwide", "") else [g.strip() for g in geo.split(",")]
        out.append(_job("Jobicy", j.get("jobTitle"), j.get("companyName"), j.get("url"),
                        j.get("jobDescription") or j.get("jobExcerpt"), locs, j.get("jobLevel", ""),
                        j.get("pubDate", "")))
    return out


def remoteok():
    r = _get("https://remoteok.com/api", headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    out = []
    for j in r.json()[1:]:
        loc = (j.get("location") or "").strip()
        locs = [] if loc.lower() in ("", "worldwide", "remote", "anywhere") else [loc]
        sal = f"USD {j['salary_min']:,}–{j['salary_max']:,}" if j.get("salary_min") else ""
        out.append(_job("Remote OK", j.get("position"), j.get("company"), j.get("url"),
                        j.get("description"), locs, "", j.get("date", ""), sal))
    return out


def remotive():
    r = _get("https://remotive.com/api/remote-jobs", headers=UA, timeout=30)
    r.raise_for_status()
    out = []
    for j in r.json().get("jobs", []):
        loc = (j.get("candidate_required_location") or "").strip()
        locs = [] if loc.lower() in ("", "worldwide", "anywhere") else [l.strip() for l in loc.split(",")]
        out.append(_job("Remotive", j.get("title"), j.get("company_name"), j.get("url"),
                        j.get("description"), locs, "", j.get("publication_date", ""), j.get("salary", "")))
    return out


def fetch_all(queries=None, force=False, log=print, country="Bangladesh"):
    """Return (jobs, fetched_at). Uses the disk cache unless it is older than CACHE_HOURS."""
    queries = queries or DEFAULT_QUERIES
    key = "|".join(sorted(queries)) + f"@{country}"
    if CACHE.exists() and not force:
        c = json.loads(CACHE.read_text(encoding="utf-8"))
        if c.get("key") == key and time.time() - c["ts"] < CACHE_HOURS * 3600:
            return c["jobs"], c["ts"]

    jobs, errors = [], []
    for name, fn in [("Himalayas", lambda: himalayas(queries, country=country)), ("Jobicy", jobicy),
                     ("Remote OK", remoteok), ("Remotive", remotive)]:
        try:
            got = fn()
            log(f"{name}: {len(got)} jobs")
            jobs += got
        except Exception as e:  # one source down should not stop the others
            errors.append(f"{name}: {e}")
            log(f"{name}: failed ({e})")

    # keep jobs whose title fits what was searched, and drop duplicates (same title + company)
    want = title_filter(queries)
    seen, kept = set(), []
    for j in jobs:
        if not j["url"] or not want.search(j["title"]):
            continue
        k = (j["title"].lower(), j["company"].lower())
        if k in seen:
            continue
        seen.add(k)
        kept.append(j)

    ts = time.time()
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps({"key": key, "ts": ts, "jobs": kept, "errors": errors},
                                ensure_ascii=False), encoding="utf-8")
    return kept, ts
