"""Score how well a CV fits each job (0-100) and say why.

score = 40% skills covered + 35% wording similarity + 25% level fit
  - skills: skills the job names that the CV also names (core skills count 1,
    soft skills 0.5, skills the CV marks "(learning)" count half)
  - similarity: TF-IDF cosine between CV and job text, scaled to the best job
  - level: entry/junior roles fit a fresh graduate best; senior/lead roles and
    "5+ years" requirements score low
"""
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .skills import SOFT, find_skills

SENIOR = re.compile(r"\b(senior|sr\.?|lead|staff|principal|head|director|manager|vp|chief|architect|executive)\b", re.I)
JUNIOR = re.compile(r"\b(junior|jr\.?|entry|graduate|intern(ship)?|trainee|associate|assistant)\b", re.I)
PRIOR = 3  # pseudo-skills: a job must name several skills before the skill score can get high
YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:(?:-|–|to)\s*(\d{1,2})\s*)?years?(?:'|’)?\s+(?:of\s+)?(?:\w+\s+){0,3}experience", re.I)


def eligible(job, country="Bangladesh"):
    locs = job.get("locations") or []
    return not locs or any(country.lower() in l.lower() for l in locs)


def level_fit(job):
    """Return (0..1, reason)."""
    text = f"{job['title']} {job.get('seniority', '')}"
    found = [(int(a), int(b) if b else None) for a, b in YEARS.findall(job["description"][:6000]) if int(a) <= 20]
    need, upto = min(found, key=lambda t: t[0]) if found else (None, None)
    asks = f"{need}–{upto}" if upto else f"{need}+"
    if SENIOR.search(job["title"]) or re.search(r"senior|executive|director", job.get("seniority", ""), re.I):
        fit, why = 0.25, "senior-level role"
    elif JUNIOR.search(text) or re.search(r"entry", job.get("seniority", ""), re.I):
        fit, why = 1.0, "entry/junior level"
    else:
        fit, why = 0.7, "mid-level role"
    if need is not None:
        if need >= 5:
            fit, why = min(fit, 0.25), f"asks {asks} years experience"
        elif need >= 3:
            fit, why = min(fit, 0.55), f"asks {asks} years experience"
        elif need <= 1:
            fit, why = max(fit, 0.9), (f"asks {asks} years experience" if upto else f"asks only {asks} year(s) experience")
    return fit, why, need


def score_jobs(profile, jobs, country="Bangladesh"):
    if not jobs:
        return []
    docs = [f"{j['title']} {j['title']} {j['description']}" for j in jobs]
    vec = TfidfVectorizer(stop_words="english", sublinear_tf=True, max_df=0.8 if len(jobs) > 5 else 1.0, min_df=1, ngram_range=(1, 2))
    m = vec.fit_transform(docs + [profile.text])
    sims = cosine_similarity(m[-1], m[:-1]).ravel()
    best = sims.max() or 1.0

    out = []
    for j, sim in zip(jobs, sims):
        need = find_skills(f"{j['title']}\n{j['description']}")
        have = need & profile.skills
        half = need & profile.learning
        missing = sorted(s for s in need - profile.skills - profile.learning if s not in SOFT)
        w = {s: (0.5 if s in SOFT else 1.0) for s in need}
        total = sum(w.values())
        # shrink toward 0.3 when the job names few skills: 1 matched skill out of 1 is weak evidence
        got = sum(w[s] for s in have) + 0.5 * sum(w[s] for s in half)
        skill = (got + 0.3 * PRIOR) / (total + PRIOR)
        lvl, lvl_why, years = level_fit(j)
        sim_n = float(sim / best)
        score = round(100 * (0.4 * skill + 0.35 * sim_n + 0.25 * lvl))
        out.append({**j, "score": score, "skill_pct": round(100 * skill), "similarity": round(100 * sim_n),
                    "level_fit": lvl, "level_reason": lvl_why, "years_needed": years,
                    "matched": sorted(have), "learning": sorted(half), "missing": missing,
                    "eligible": eligible(j, country)})
    return sorted(out, key=lambda r: r["score"], reverse=True)


def skill_gaps(scored, top=30):
    """Most-asked skills the CV lacks, across the best `top` jobs: what to learn next."""
    from collections import Counter
    c = Counter()
    for r in scored[:top]:
        c.update(r["missing"] + r["learning"])
    return c.most_common(10)
