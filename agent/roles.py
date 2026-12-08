"""Guess which job titles a CV fits, so nobody has to type them.

Two signals:
1. titles the CV itself names in its headline ("Data Analyst | Business Analyst");
2. job families whose key skills the CV has (e.g. Photoshop + Illustrator + Canva
   -> graphic designer).
"""
import math
import re

from .skills import SOFT

# job title -> the skills that mark it (names from skills.SKILLS)
ROLES = {
    "data analyst": {"Python", "SQL", "Excel", "Power BI", "Tableau", "Pandas", "EDA", "Data Cleaning",
                     "Data Visualization", "Dashboards", "Statistics", "Reporting"},
    "business analyst": {"Business Analysis", "Excel", "SQL", "Power BI", "Reporting", "Market Research",
                         "Dashboards", "Project Management"},
    "data scientist": {"Python", "Machine Learning", "Statistics", "Pandas", "NumPy", "SQL", "Deep Learning", "NLP"},
    "machine learning": {"Machine Learning", "Deep Learning", "Python", "NLP", "LLM / GenAI", "Cloud"},
    "business intelligence": {"Power BI", "Tableau", "Looker", "SQL", "Dashboards", "ETL / Pipelines", "Excel"},
    "data engineer": {"SQL", "ETL / Pipelines", "Spark / Big Data", "Cloud", "Python", "DevOps"},
    "nlp": {"NLP", "LLM / GenAI", "Machine Learning", "Python"},
    "ai trainer": {"AI Tools", "LLM / GenAI", "Copywriting / Writing", "English"},
    "marketing analyst": {"Digital Marketing", "Market Research", "Excel", "Dashboards", "SEO", "Paid Ads"},
    "digital marketing": {"Digital Marketing", "SEO", "Paid Ads", "Email Marketing", "Branding / Content",
                          "Copywriting / Writing"},
    "content writer": {"Copywriting / Writing", "Branding / Content", "SEO"},
    "graphic designer": {"Graphic Design", "Photoshop", "Illustrator", "Canva", "Figma"},
    "ui ux designer": {"UI/UX Design", "Figma"},
    "video editor": {"Video Editing", "Motion Graphics"},
    "software engineer": {"JavaScript", "Java", "C/C++", "Python", "Git", "APIs", "Django", "Web Development",
                          "DevOps", "Testing / QA"},
    "web developer": {"Web Development", "JavaScript", "Django", "APIs", "Git"},
    "mobile developer": {"Mobile Development", "Android", "Java"},
    "qa tester": {"Testing / QA"},
    "accountant": {"Accounting", "Finance", "Excel"},
    "financial analyst": {"Finance", "Excel", "Accounting", "Power BI"},
    "customer support": {"Customer Support", "CRM", "Communication", "English"},
    "sales": {"Sales", "CRM"},
    "project manager": {"Project Management", "Leadership"},
    "recruiter": {"HR / Recruiting"},
    "virtual assistant": {"Admin / Virtual Assistant", "Microsoft Office", "Excel"},
    "teacher": {"Teaching / Training"},
}

# words that make a headline part a job title
TITLE_WORDS = re.compile(r"\b(analyst|scientist|engineer|developer|designer|editor|writer|manager|marketer|"
                         r"accountant|teacher|tutor|assistant|specialist|consultant|officer|executive|"
                         r"administrator|architect|programmer|researcher|trainer|recruiter|representative)\b", re.I)


def from_headline(profile) -> list[str]:
    parts = re.split(r"[|/,•·;]| - | – ", profile.headline or "")
    out = []
    for p in parts:
        p = re.sub(r"\b(senior|junior|sr\.?|jr\.?|aspiring|freelance)\b", "", p, flags=re.I).strip().lower()
        if p and len(p.split()) <= 4 and TITLE_WORDS.search(p):
            out.append(p)
    return out


def suggest(profile, k: int = 6) -> list[str]:
    """Best-fitting job titles for this CV, most likely first."""
    have = profile.skills | profile.learning
    scored = []
    for role, keys in ROLES.items():
        core = keys - SOFT
        if not core & have:  # soft skills alone (communication, English) don't make a role
            continue
        hit = len(core & profile.skills) + 0.5 * len(core & profile.learning) + 0.3 * len(keys & SOFT & have)
        if hit >= 2 or (hit >= 1 and len(core) <= 2):
            scored.append((hit / math.sqrt(len(keys)), role))
    picks = from_headline(profile)
    for _, role in sorted(scored, reverse=True):
        if len(picks) >= k:
            break
        if not any(role in p or p in role for p in picks):
            picks.append(role)
    return picks[:k] or ["analyst", "assistant", "support"]  # nothing recognised: broad entry-level search
