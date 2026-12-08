"""Draft a cover letter for one job, using only facts written in the CV.

No paid AI: the letter is assembled from the CV's own sentences, picked by
how close each one is to the job description. Missing skills are stated
honestly instead of being claimed.
"""
import io
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .skills import _COMPILED as SKILL_RX
from .skills import SOFT, find_skills

PROJECT = re.compile(r"^(?P<name>[^():]+?)\s*\((?P<tech>[^)]*)\):\s*(?P<desc>.+)$")


def _first_person(sentence: str, project: str = "") -> str:
    s = sentence.strip()
    m = PROJECT.match(s)
    if m:
        desc = m["desc"].rstrip(".")
        return f"I also built {m['name'].strip()} ({m['tech']}), a {desc[0].lower() + desc[1:]}."
    body = "I " + s[0].lower() + s[1:]
    if project:
        return f"In my {re.split(r' [–-] ', project)[0]} project, {body}"
    return body


def _pick_evidence(profile, job, k=3):
    ev = profile.evidence
    if not ev:
        return []
    vec = TfidfVectorizer(stop_words="english", sublinear_tf=True)
    m = vec.fit_transform(ev + [f"{job['title']} {job['description']}"])
    sims = cosine_similarity(m[-1], m[:-1]).ravel()
    need = set(job.get("matched", [])) | set(job.get("missing", []))
    scored = []
    for i, (s, sim) in enumerate(zip(ev, sims)):
        overlap = len(find_skills(s) & need)
        has_number = 0.1 if re.search(r"\d", s) else 0
        scored.append((sim + 0.15 * overlap + has_number, i))
    best = sorted(scored, reverse=True)[:k]
    return [ev[i] for _, i in sorted(best, key=lambda t: t[1])]  # keep CV order


def _join(items):
    items = list(items)
    return ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else (items[0] if items else "")


def _plain(skill: str) -> str:
    """'Machine Learning' -> 'machine learning', but keep 'SQL', 'Power BI', 'R'."""
    return skill.lower() if all(w[1:].islower() for w in skill.split() if len(w) > 1) and len(skill) > 2 else skill


def _intro(profile):
    summary = " ".join(profile.sections.get("summary", []))
    first = re.split(r"(?<=[.!?])\s", summary.strip())[0] if summary else ""
    if first:
        first = re.sub(r"^(I am |I'm )", "", first)
        if first.lower().startswith(("a ", "an ")):
            return "I am " + first[0].lower() + first[1:]
        return "I am a " + first
    return f"I am a {profile.headline or 'motivated graduate'}."


def _contact(profile):
    header = " | ".join(profile.sections.get("header", []))
    phone = re.search(r"\+?\d[\d\s\-]{8,}\d", header)
    email = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", header)
    return [x.group(0) for x in (phone, email) if x]


def draft(profile, job):
    company = job.get("company") or "your company"
    title = job.get("title") or "this role"
    desc = job.get("description", "")
    matched = [s for s in job.get("matched", []) if s not in SOFT]
    matched = sorted(matched, key=lambda s: -len(SKILL_RX[s].findall(desc)))[:4]
    learning = [_plain(x) for x in job.get("learning", [])]
    missing = [_plain(x) for x in job.get("missing", [])[:3]]

    paras = [f"Dear Hiring Team at {company},",
             f"I would like to apply for the {title} position. {_intro(profile)}"]

    if matched:
        lead = f"Your posting asks for {_join(matched)}, and my experience so far covers these:"
    else:
        lead = "Here is some of the work that I believe fits this role:"
    ev = _pick_evidence(profile, job)
    if ev:
        paras.append(lead + "\n" + "\n".join(f"- {_first_person(e, profile.context.get(e, ''))}" for e in ev))

    honest = []
    if learning:
        honest.append(f"I am currently learning {_join(learning)}")
    if missing:
        honest.append(f"I have not yet used {_join(missing)} professionally, but I pick up new tools quickly "
                      f"and would be glad to start on them from day one")
    if honest:
        paras.append(". ".join(honest) + ".")

    links = [l if l.startswith("http") else "https://" + l for l in profile.links[:2]]
    close = "Thank you for your time. I would welcome the chance to discuss how I can help your team."
    if links:
        close = f"You can see my projects here: {' and '.join(links)}. " + close
    paras.append(close)
    paras.append("Sincerely,\n" + "\n".join([profile.name] + _contact(profile)))
    return "\n\n".join(paras)


def to_docx(text: str) -> bytes:
    import docx
    d = docx.Document()
    for block in text.split("\n\n"):
        lines = block.split("\n")
        if all(l.startswith("- ") for l in lines[1:]) and len(lines) > 1:
            d.add_paragraph(lines[0])
            for l in lines[1:]:
                d.add_paragraph(l[2:], style="List Bullet")
        else:
            p = d.add_paragraph()
            for i, l in enumerate(lines):
                if i:
                    p.add_run().add_break()
                p.add_run(l)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()
