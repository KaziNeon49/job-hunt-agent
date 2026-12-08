"""Daily run without the app: fetch jobs, score them, save a report + cover letters.

    python run_agent.py                 # uses my_cv.docx / my_cv.pdf in this folder
    python run_agent.py --cv path\\to\\cv.pdf --top 10 --min-score 55

Writes reports/<date>/jobs.md, jobs.csv and one cover letter (.docx) per top job.
New jobs since the last run are marked NEW.
"""
import argparse
import csv
import json
import re
from datetime import date
from pathlib import Path

from agent import cv, letter, match, sources

ROOT = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cv", help="CV file (PDF/DOCX/TXT). Default: my_cv.* in this folder")
    ap.add_argument("--country", default="Bangladesh")
    ap.add_argument("--roles", help='comma-separated job titles, e.g. "graphic designer, video editor"')
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--min-score", type=int, default=50)
    ap.add_argument("--include-senior", action="store_true")
    ap.add_argument("--fresh", action="store_true", help="ignore the 6-hour cache")
    a = ap.parse_args()

    cv_path = Path(a.cv) if a.cv else next(ROOT.glob("my_cv.*"), None)
    if not cv_path or not cv_path.exists():
        raise SystemExit("No CV found. Put it here as my_cv.docx / my_cv.pdf, or pass --cv.")
    profile = cv.parse(cv.read_text(cv_path.read_bytes(), cv_path.name))
    print(f"CV: {profile.name} · {len(profile.skills)} skills found")

    jobs, _ = sources.fetch_all([r.strip() for r in a.roles.split(",") if r.strip()] if a.roles else None,
                                force=a.fresh, country=a.country)
    scored = [r for r in match.score_jobs(profile, jobs, a.country)
              if r["eligible"] and r["score"] >= a.min_score and (a.include_senior or r["level_fit"] > 0.25)]

    seen_file = ROOT / "reports" / "seen.json"
    seen = set(json.loads(seen_file.read_text())) if seen_file.exists() else set()

    out = ROOT / "reports" / str(date.today())
    out.mkdir(parents=True, exist_ok=True)
    top = scored[:a.top]
    lines = [f"# Job matches for {profile.name} – {date.today()}", "",
             f"{len(jobs)} matching jobs scanned · {len(scored)} open to {a.country} and scoring ≥ {a.min_score}", ""]
    gaps = match.skill_gaps(scored)
    if gaps:
        lines += ["**Learn next:** " + ", ".join(f"{s} ({n})" for s, n in gaps[:6]), ""]
    for i, r in enumerate(top, 1):
        new = " **NEW**" if r["url"] not in seen else ""
        fn = f"{i:02d}_{re.sub(r'[^A-Za-z0-9]+', '_', r['company'])[:30]}.docx"
        (out / fn).write_bytes(letter.to_docx(letter.draft(profile, r)))
        lines += [f"## {i}. {r['title']} — {r['company']} ({r['score']}/100){new}",
                  f"- Level: {r['level_reason']} · Source: {r['source']} · Posted: {r['date']} {('· ' + r['salary']) if r['salary'] else ''}",
                  f"- You have: {', '.join(r['matched']) or '–'}",
                  f"- Missing: {', '.join(r['missing']) or '–'}",
                  f"- Apply: {r['url']}", f"- Cover letter: `{fn}`", ""]

    (out / "jobs.md").write_text("\n".join(lines), encoding="utf-8")
    with open(out / "jobs.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["score", "title", "company", "level", "missing", "source", "posted", "url"])
        for r in scored:
            w.writerow([r["score"], r["title"], r["company"], r["level_reason"], ", ".join(r["missing"]),
                        r["source"], r["date"], r["url"]])
    seen_file.write_text(json.dumps(sorted(seen | {r["url"] for r in scored})))
    print(f"Saved {len(top)} top jobs + cover letters to {out}")
    for r in top[:5]:
        print(f"  {r['score']:>3}  {r['title'][:60]} — {r['company']}")


if __name__ == "__main__":
    main()
