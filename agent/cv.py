"""Read a CV (PDF, DOCX or TXT) and turn it into a small profile.

The profile keeps only what is written in the CV, so the cover letter can
never claim something the CV does not say.
"""
import io
import re
from dataclasses import dataclass, field

from .skills import find_skills

HEADINGS = {
    "summary": r"(professional )?summary|profile|about me|objective",
    "skills": r"(technical )?skills|core competencies",
    "experience": r"(work |professional )?experience|employment( history)?",
    "projects": r"projects?|portfolio",
    "education": r"education|academic background",
    "other": r"volunteer.*|achievements?|certifications?|awards?|languages|references|activities",
}


DATE = re.compile(r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\.? \d{4}\s*[–-]", re.I)
ACTION = {"built", "found", "showed", "led", "ran", "made", "won", "wrote", "drew", "taught", "set", "grew", "cut"}


@dataclass
class Profile:
    name: str
    headline: str
    text: str
    skills: set[str]
    learning: set[str] = field(default_factory=set)  # skills marked "(learning)" in the CV
    sections: dict[str, list[str]] = field(default_factory=dict)
    evidence: list[str] = field(default_factory=list)  # bullet-style facts from experience/projects
    links: list[str] = field(default_factory=list)
    context: dict[str, str] = field(default_factory=dict)  # evidence sentence -> project it belongs to


def read_text(data: bytes, filename: str) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
    if name.endswith(".docx"):
        import docx
        d = docx.Document(io.BytesIO(data))
        lines = [p.text for p in d.paragraphs]
        for t in d.tables:
            for r in t.rows:
                lines.append(" | ".join(c.text for c in r.cells))
        return "\n".join(lines)
    return data.decode("utf-8", errors="ignore")


def _heading(line: str) -> str | None:
    s = line.strip().rstrip(":").strip()
    if not s or len(s) > 40:
        return None
    for key, rx in HEADINGS.items():
        if re.fullmatch(rx, s, re.I) and (s.isupper() or s.istitle() or line.strip().endswith(":")):
            return key
    return None


def parse(text: str) -> Profile:
    lines = [l.rstrip() for l in text.splitlines()]
    nonempty = [l.strip() for l in lines if l.strip()]
    name = nonempty[0].title() if nonempty else "Applicant"
    headline = nonempty[1] if len(nonempty) > 1 and "@" not in nonempty[1] else ""

    sections: dict[str, list[str]] = {"header": []}
    cur = "header"
    for l in nonempty:
        h = _heading(l)
        if h:
            cur = h
            sections.setdefault(cur, [])
            continue
        sections.setdefault(cur, []).append(l)

    # Evidence = sentences from experience + projects that say what was done.
    evidence, context = [], {}
    for key in ("experience", "projects"):
        project = ""
        for l in sections.get(key, []):
            s = re.sub(r"^[\-•●▪*]\s*", "", l).strip()
            if key == "projects" and len(s.split()) <= 8 and "|" not in s and not s.endswith("."):
                project = re.sub(r"\s*\(.*?\)\s*$", "", s).strip()  # a project title line
                continue
            if "\t" in s or DATE.search(s) or re.search(r"github\.com|\|\s*\S+\.com", s):
                continue
            first = s.split()[0].lower() if s.split() else ""
            if len(s.split()) >= 7 and (first.endswith("ed") or first in ACTION or "):" in s):
                evidence.append(s.rstrip(".") + ".")
                if project and "):" not in s and not project.lower().startswith("academic"):
                    context[evidence[-1]] = project
    links = re.findall(r"(?:https?://)?(?:www\.)?(?:github\.com|linkedin\.com)/[\w\-/]+", text)

    learning = set()
    for m in re.finditer(r"([^,;:\n]+?)\s*\((?:learning|beginner|basic)\)", text, re.I):
        learning |= find_skills(m.group(1))
    return Profile(name=name, headline=headline, text=text, skills=find_skills(text) - learning,
                   learning=learning,
                   sections=sections, evidence=evidence, links=list(dict.fromkeys(links)),
                   context=context)
